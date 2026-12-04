#!/usr/bin/env python3
"""
Gets the programs this receiver can use but does not ship.

What they are, where they come from and how they are built is in manifest.toml.
The versions are those of the git submodules in this directory.

    external/manage.py list                         what is there, what is not
    external/manage.py install m17-demod            build here, install, check
    external/manage.py package --docker -o dist m17-demod
                                                    build in a container instead
    external/manage.py install --from dist m17-demod
                                                    install what was built elsewhere
    external/manage.py remove m17-demod             take it out again

See README.md in this directory.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

try:
    import tomllib
except ImportError:  # before Python 3.11
    tomllib = None

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
MANIFEST = HERE / "manifest.toml"
DOCKERFILE = HERE / "Dockerfile"
# what this script has installed, one file per program
STATE_DIR = "var/lib/openwebrx-external"
# never fill the disk of a receiver: megabytes that have to stay free on it
MIN_FREE_MB = 60
DEFAULT_IMAGE = "debian:trixie"

PROGRAM_KEYS = {
    "about": str,
    "features": list,
    "source": str,
    "submodules": bool,
    "requires": list,
    "repository": str,
    "build_packages": list,
    "packages": list,
    "build": str,
    "after_install": str,
    "after_remove": str,
    "check": str,
    "note": str,
}


class Fail(Exception):
    pass


def say(text=""):
    print(text, flush=True)


class Program:
    def __init__(self, name, values):
        self.name = name
        for key, kind in PROGRAM_KEYS.items():
            value = values.get(key, kind())
            if not isinstance(value, kind):
                raise Fail("manifest: {}.{} has to be a {}".format(name, key, kind.__name__))
            setattr(self, key, value)
        unknown = sorted(set(values) - set(PROGRAM_KEYS))
        if unknown:
            raise Fail("manifest: {} has entries this script does not know: {}".format(name, ", ".join(unknown)))
        if not self.check:
            raise Fail("manifest: {} has no check".format(name))
        if bool(self.source) != bool(self.build):
            raise Fail("manifest: {} needs both a source and how to build it, or neither".format(name))
        if not self.source and not self.packages:
            raise Fail("manifest: {} is neither built nor a package".format(name))

    @property
    def built(self):
        return bool(self.source)


def load_manifest(path=MANIFEST):
    if tomllib is None:
        raise Fail("this needs Python 3.11 or newer")
    # a checkout on Windows has CRLF line ends, which a shell does not take
    text = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")
    data = tomllib.loads(text)
    programs = {name: Program(name, values) for name, values in data.get("program", {}).items()}
    for program in programs.values():
        for other in program.requires:
            if other not in programs:
                raise Fail("manifest: {} requires {}, which is not in the manifest".format(program.name, other))
        if program.repository and program.repository not in data.get("repository", {}):
            raise Fail("manifest: {} names the repository {}, which is not in the manifest".format(
                program.name, program.repository))
    return programs, data.get("repository", {})


def in_order(programs, names):
    """The named programs and all they require, each after what it requires."""
    result = []

    def visit(name, path):
        if name not in programs:
            raise Fail("there is no \"{}\" in the manifest. There are: {}".format(name, ", ".join(sorted(programs))))
        if name in path:
            raise Fail("manifest: {} requires itself, by way of {}".format(name, " and ".join(path)))
        for other in programs[name].requires:
            visit(other, path + [name])
        if programs[name] not in result:
            result.append(programs[name])

    for name in names:
        visit(name, [])
    return result


# --- running things


def run(command, check=True, quiet=False, **kwargs):
    if quiet:
        kwargs.setdefault("stdout", subprocess.DEVNULL)
        kwargs.setdefault("stderr", subprocess.DEVNULL)
    result = subprocess.run(command, **kwargs)
    if check and result.returncode != 0:
        raise Fail("this failed ({}): {}".format(result.returncode, " ".join(str(c) for c in command)))
    return result


def output(command, **kwargs):
    return run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True, **kwargs).stdout


def as_root(command):
    if os.name == "nt" or os.geteuid() == 0:
        return list(command)
    if not shutil.which("sudo"):
        raise Fail("this needs to be root, and there is no sudo: " + " ".join(command))
    return ["sudo"] + list(command)


def shell(script, root=False, **kwargs):
    command = ["sh", "-e", "-c", script]
    return run(as_root(command) if root else command, **kwargs)


def passes(program):
    """The same question the receiver asks before it offers a feature: is it there, does it run?"""
    try:
        result = subprocess.run(
            ["sh", "-c", program.check],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


# --- what machine this is


def os_release(path="/etc/os-release"):
    values = {}
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key] = value.strip().strip('"')
    except OSError:
        pass
    return values


def platform_tag():
    release = os_release()
    arch = output(["dpkg", "--print-architecture"]).strip()
    return "{}{}_{}".format(release.get("ID", "linux"), release.get("VERSION_ID", ""), arch)


def free_mb(path="/"):
    usage = shutil.disk_usage(path)
    return usage.free / 1e6


def ensure_room(needed_mb, what, force=False):
    """Refuses what would leave a small disk without room. A receiver with a full disk stops working."""
    free = free_mb()
    if needed_mb is None:
        if free < 500 and not force:
            raise Fail(
                "cannot tell how much room {} takes, and there are only {:.0f} MB free. "
                "Say --force to go ahead anyway.".format(what, free))
        return
    if free - needed_mb < MIN_FREE_MB and not force:
        raise Fail(
            "{} takes {:.0f} MB, and there are {:.0f} MB free. That would leave less than the {} MB "
            "this script keeps free. Make room, or say --force.".format(what, needed_mb, free, MIN_FREE_MB))


# --- packages


def package_installed(name):
    result = subprocess.run(
        ["dpkg-query", "-W", "-f", "${Status}", name], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        universal_newlines=True)
    return result.returncode == 0 and "install ok installed" in result.stdout


APT_SIZE = re.compile(r"([\d.,]+) ?([kMG])i?B")


def megabytes(text):
    match = APT_SIZE.search(text)
    if not match:
        return None
    number = float(match.group(1).replace(",", ""))
    return number * {"k": 0.001, "M": 1, "G": 1000}[match.group(2)]


def apt_room_needed(text):
    """
    What apt says an installation takes, download included, in megabytes. None if it does not say.
    apt has said this in two ways over time.
    """
    download = installed = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("Need to get") or line.startswith("Download size:"):
            # "Need to get 1,024 kB/32.7 MB of archives": the first is what is still to fetch
            download = megabytes(line)
        elif line.startswith("After this operation") and "additional disk space" in line:
            installed = megabytes(line)
        elif line.startswith("Space needed:"):
            installed = megabytes(line.split("/")[0])
    if installed is None:
        return None
    return installed + (download or 0)


APT_ENV = {"DEBIAN_FRONTEND": "noninteractive", "LC_ALL": "C"}


def apt_install(packages, force=False):
    """Installs what is missing of the given packages. Returns what it installed."""
    missing = [p for p in packages if not package_installed(p)]
    if not missing:
        return []
    env = dict(os.environ, **APT_ENV)
    command = ["apt-get", "install", "--no-install-recommends"]
    asked = subprocess.run(
        as_root(["env", "LC_ALL=C"] + command + ["--assume-no"] + missing),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=env)
    if "E: " in asked.stdout and "Abort" not in asked.stdout:
        raise Fail("apt cannot install {}:\n{}".format(" ".join(missing), asked.stdout.strip()))
    ensure_room(apt_room_needed(asked.stdout), "installing the packages " + " ".join(missing), force)
    say("installing packages: " + " ".join(missing))
    run(as_root(["env", "DEBIAN_FRONTEND=noninteractive"] + command + ["-y", "-q"] + missing), env=env)
    return missing


def ensure_repository(name, repository):
    """Makes the package repository a program names known to apt, if it is not."""
    release = os_release()
    listing = Path("/etc/apt/sources.list.d/{}.list".format(name))
    if listing.exists():
        return
    say("adding the package repository " + name)
    key_path = "/etc/apt/keyrings/{}.asc".format(name)
    with urllib.request.urlopen(repository["key"], timeout=60) as response:
        key = response.read()
    # apt takes a key as it is if its name says which of the two forms it has
    if not key.lstrip().startswith(b"-----BEGIN"):
        key_path = key_path[:-4] + ".gpg"
    line = repository["line"].format(key=key_path, codename=release.get("VERSION_CODENAME", ""))
    run(as_root(["mkdir", "-p", "/etc/apt/keyrings"]))
    run(as_root(["tee", key_path]), input=key, stdout=subprocess.DEVNULL)
    run(as_root(["tee", str(listing)]), input=(line + "\n").encode(), stdout=subprocess.DEVNULL)
    run(as_root(["apt-get", "update", "-q"]), env=dict(os.environ, **APT_ENV))


# --- which version of what


def pins(programs, lock=None):
    """
    Address and commit of the source of every program that is built. They are those of the submodules,
    as this repository records them; a build that has no repository around it is given them in a file.
    """
    if lock:
        return {name: tuple(pin) for name, pin in json.loads(Path(lock).read_text(encoding="utf-8")).items()}
    result = {}
    for program in programs.values():
        if not program.built:
            continue
        path = "external/" + program.source
        try:
            url = output(["git", "-C", str(REPO), "config", "-f", ".gitmodules", "submodule.{}.url".format(path)])
            entry = output(["git", "-C", str(REPO), "ls-files", "-s", "--", path]).split()
        except (Fail, OSError):
            raise Fail("cannot find out which version of {} to build: this needs the git repository".format(path))
        if len(entry) < 2 or entry[0] != "160000" or not url.strip():
            raise Fail("{} is in the manifest, but is not a submodule of this repository".format(path))
        result[program.name] = (url.strip(), entry[1])
    return result


def patches(program):
    """Changes this repository makes to a source: external/patches/<program>/*.patch, in order of name."""
    # line ends as a patch needs them, whatever the checkout has
    return [(path.name, path.read_bytes().replace(b"\r\n", b"\n"))
            for path in sorted((HERE / "patches" / program.name).glob("*.patch"))]


def version(program, commit):
    """Names what gets built: the commit, and the patches on top of it if there are any."""
    changes = patches(program)
    if not changes:
        return commit[:12]
    digest = hashlib.sha1(b"".join(content for _, content in changes)).hexdigest()
    return "{}+{}".format(commit[:12], digest[:7])


def fetch_source(program, url, commit, destination):
    """
    A clean copy of the pinned commit, with this repository's patches applied. From the submodule if
    that is checked out at it, from where it comes from otherwise; never the working files, which may
    have been changed.
    """
    run(["git", "init", "-q", str(destination)])
    local = HERE / program.source
    sources = ([str(local)] if (local / ".git").exists() else []) + [url]
    for source in sources:
        if run(["git", "-C", str(destination), "fetch", "-q", "--depth", "1", source, commit],
               check=False, quiet=True).returncode == 0:
            break
    else:
        raise Fail("cannot get {} at {} from {}".format(program.name, commit[:12], url))
    run(["git", "-C", str(destination), "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false",
         "checkout", "-q", "FETCH_HEAD"])
    if program.submodules:
        run(["git", "-C", str(destination), "-c", "core.autocrlf=false", "submodule", "update", "-q",
             "--init", "--recursive", "--depth", "1"])
    for name, content in patches(program):
        say("--- {}: applying {}".format(program.name, name))
        run(["git", "-C", str(destination), "apply", "-"], input=content)


# --- building


def archive_name(program, commit):
    return "{}_{}_{}.tar.gz".format(program.name, version(program, commit), platform_tag())


def write_archive(stage, path):
    """
    Packs what a build has installed below `stage`. Files and links only: unpacking must
    never change a directory that is there already, like /usr.
    """
    names = []
    for directory, _, files in os.walk(str(stage)):
        for name in files:
            full = os.path.join(directory, name)
            names.append(os.path.relpath(full, str(stage)).replace(os.sep, "/"))
    names.sort()
    if not names:
        raise Fail("the build of {} has installed nothing".format(path.name))

    def owned_by_root(info):
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        return info

    with tarfile.open(str(path), "w:gz") as archive:
        for name in names:
            archive.add(os.path.join(str(stage), name), arcname=name, recursive=False, filter=owned_by_root)
    return names


def build(program, url, commit, out, work):
    """Builds one program and packs what it installs. Returns the archive."""
    source = Path(work) / program.name / "source"
    stage = Path(work) / program.name / "stage"
    shutil.rmtree(str(source.parent), ignore_errors=True)
    stage.mkdir(parents=True)
    say("--- {}: getting {} at {}".format(program.name, url, commit[:12]))
    fetch_source(program, url, commit, source)
    say("--- {}: building".format(program.name))
    env = dict(
        os.environ,
        DESTDIR=str(stage),
        JOBS=str(os.cpu_count() or 1),
        MULTIARCH=output(["gcc", "-print-multiarch"]).strip(),
    )
    shell(program.build, cwd=str(source), env=env)
    path = Path(out) / archive_name(program, commit)
    Path(out).mkdir(parents=True, exist_ok=True)
    names = write_archive(stage, path)
    say("--- {}: {} files in {}".format(program.name, len(names), path))
    return path


def prepare_to_build(program, repositories, force):
    if program.repository:
        ensure_repository(program.repository, repositories[program.repository])
    apt_install(program.build_packages + program.packages, force)


# --- installing


def record_path(program, root="/"):
    return Path(root) / STATE_DIR / (program.name + ".json")


def read_record(program, root="/"):
    try:
        return json.loads(record_path(program, root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_as_root(path, text, root="/"):
    if root != "/":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return
    run(as_root(["mkdir", "-p", str(path.parent)]))
    run(as_root(["tee", str(path)]), input=text.encode(), stdout=subprocess.DEVNULL)


def archive_members(path):
    with tarfile.open(str(path)) as archive:
        members = archive.getmembers()
    for member in members:
        name = member.name
        if name.startswith("/") or ".." in name.split("/") or not (member.isfile() or member.issym()):
            raise Fail("{} holds something that does not belong in it: {}".format(path, name))
    return members


def install_archive(program, path, commit, packages_added=(), root="/", force=False):
    """Unpacks what was built, and writes down what that was, so that it can be removed."""
    members = archive_members(path)
    if root == "/":
        ensure_room(sum(m.size for m in members) / 1e6, "installing " + program.name, force)
        run(as_root(["tar", "-xzf", str(path), "-C", "/", "--no-same-owner", "--no-overwrite-dir"]))
    else:
        # newer versions of Python want to be told that this is an archive as tar makes them
        how = {"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}
        with tarfile.open(str(path)) as archive:
            for member in members:
                archive.extract(member, str(root), **how)
    record = {
        "commit": commit,
        "version": version(program, commit),
        "archive": Path(path).name,
        "installed": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "files": [m.name for m in members],
        "packages": list(packages_added),
    }
    write_as_root(record_path(program, root), json.dumps(record, indent=1) + "\n", root)
    if program.after_install and root == "/":
        shell(program.after_install, root=True)
    return record


def remove(program, root="/"):
    record = read_record(program, root)
    if record is None:
        raise Fail("{} was not installed by this script, so it does not know what to remove".format(program.name))
    files = [str(Path(root) / name) for name in record["files"]]
    if root == "/":
        if files:
            run(as_root(["rm", "-f", "--"] + files))
        if record.get("packages"):
            say("removing packages: " + " ".join(record["packages"]))
            run(as_root(["apt-get", "remove", "-y", "-q"] + record["packages"]), env=dict(os.environ, **APT_ENV))
            say("(what those had brought along stays; `apt autoremove` removes it)")
        if program.after_remove:
            shell(program.after_remove, root=True)
        run(as_root(["rm", "-f", "--", str(record_path(program, root))]))
    else:
        for name in files:
            if os.path.lexists(name):
                os.remove(name)
        record_path(program, root).unlink()
    say("{}: removed".format(program.name))


def install(program, programs, repositories, versions, args, work):
    """
    Makes sure one program is there: by its packages, and if it is one that is built, by building
    it here or by unpacking what was built elsewhere.
    """
    record = read_record(program)
    there = passes(program)
    commit = versions[program.name][1] if program.built else None
    wanted_version = version(program, commit) if program.built else None
    wanted = program.name in args.names or args.all
    if there and record is None and not (wanted and args.replace):
        say("{}: is there already, and was not put there by this script. Nothing done."
            "{}".format(program.name, " (--replace installs over it)" if wanted else ""))
        return
    if there and record is not None and record.get("version") == wanted_version and not (wanted and args.replace):
        say("{}: is there already{}".format(program.name, ", at " + wanted_version if wanted_version else ""))
        return

    if program.repository:
        ensure_repository(program.repository, repositories[program.repository])
    added = apt_install(program.packages, args.force)
    if record:
        added = sorted(set(added) | set(record.get("packages", [])))

    if program.built:
        if args.source:
            path = Path(args.source) / archive_name(program, commit)
            if not path.exists():
                found = sorted(p.name for p in Path(args.source).glob(program.name + "_*.tar.gz"))
                raise Fail("{} is not there. For this version and this machine it has to be {}. There {}.".format(
                    program.name, path.name, "is " + ", ".join(found) if found else "is nothing for it"))
        else:
            apt_install(program.build_packages, args.force)
            path = build(program, versions[program.name][0], commit, Path(work) / "out", work)
        if record:
            # what an older version had and this one does not have must not stay behind
            new = {m.name for m in archive_members(path)}
            stale = [str(Path("/") / name) for name in record["files"] if name not in new]
            if stale:
                run(as_root(["rm", "-f", "--"] + stale))
        install_archive(program, path, commit, added, force=args.force)
    else:
        write_as_root(record_path(program), json.dumps({"version": None, "files": [], "packages": added}, indent=1) + "\n")
        if program.after_install:
            shell(program.after_install, root=True)

    if passes(program):
        say("{}: installed, and it works".format(program.name))
    else:
        raise Fail("{}: installed, but its check fails: {}".format(program.name, program.check.strip()))
    if program.note:
        say("    note: " + " ".join(program.note.split()))


# --- commands


def receiver_features(url):
    """What a running receiver says about its features. It keeps its answers for two hours."""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/features", timeout=3) as response:
            data = json.loads(response.read().decode())
        return {name: bool(value.get("available")) for name, value in data.items()}
    except (OSError, ValueError, AttributeError):
        return None


def command_list(programs, repositories, args):
    features = receiver_features(args.receiver)
    rows = []
    for program in programs.values():
        record = read_record(program)
        if passes(program):
            state = "there" if record else "there (not by this script)"
        else:
            state = "missing"
        offered = []
        for feature in program.features:
            if features is None:
                offered.append(feature)
            else:
                offered.append("{}: {}".format(feature, "yes" if features.get(feature) else "no"))
        rows.append((program.name, "built" if program.built else "package", state, ", ".join(offered)))
    widths = [max(len(row[i]) for row in rows) for i in range(3)]
    for row in rows:
        say("  ".join(cell.ljust(width) for cell, width in zip(row, widths)) + "  " + row[3])
    if features is None:
        say("\n(no receiver answers at {}; the features are those each program is for)".format(args.receiver))
    else:
        say("\n(features as the receiver at {} reports them; it checks again when restarted)".format(args.receiver))
    return 0


def command_check(programs, repositories, args):
    names = args.names or sorted(programs)
    failed = [name for name in names if not passes(in_order(programs, [name])[-1])]
    for name in names:
        say("{}: {}".format(name, "missing" if name in failed else "there"))
    return 1 if failed else 0


def chosen(programs, args, built_only=False):
    names = sorted(programs) if args.all else args.names
    if not names:
        raise Fail("say which programs, or --all")
    selection = in_order(programs, names)
    return [p for p in selection if p.built] if built_only else selection


def command_package(programs, repositories, args):
    selection = chosen(programs, args, built_only=True)
    if not selection:
        raise Fail("none of these is built; there is nothing to package")
    out = Path(args.out).resolve()
    if args.docker:
        return package_in_docker(programs, selection, out, args.docker)
    versions = pins(programs, args.lock)
    work = Path(args.build_dir or tempfile.mkdtemp(prefix="openwebrx-external-"))
    try:
        for program in selection:
            prepare_to_build(program, repositories, args.force)
            url, commit = versions[program.name]
            path = build(program, url, commit, out, work)
            later = selection[selection.index(program) + 1:]
            if any(program.name in other.requires for other in later) and not passes(program):
                say("--- {}: installing here, for what is built against it".format(program.name))
                install_archive(program, path, commit, force=args.force)
    finally:
        if not args.build_dir:
            shutil.rmtree(str(work), ignore_errors=True)
    return 0


def package_in_docker(programs, selection, out, image):
    """
    Builds in a container of the system the receiver runs, for a receiver that has no room to build.
    The container is given this script, the manifest and the pinned versions, and gets the sources itself.
    """
    if not shutil.which("docker"):
        raise Fail("docker is not there")
    versions = pins(programs)
    context = Path(tempfile.mkdtemp(prefix="openwebrx-external-"))
    try:
        for path in (Path(__file__), MANIFEST, DOCKERFILE):
            # line ends as a container expects them, whatever the checkout has
            (context / path.name).write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        for program in selection:
            for name, content in patches(program):
                (context / "patches" / program.name).mkdir(parents=True, exist_ok=True)
                (context / "patches" / program.name / name).write_bytes(content)
        (context / "sources.lock.json").write_text(json.dumps(versions, indent=1), encoding="utf-8")
        out.mkdir(parents=True, exist_ok=True)
        run([
            "docker", "build",
            "--build-arg", "BASE=" + image,
            "--build-arg", "NAMES=" + " ".join(p.name for p in selection),
            "--output", "type=local,dest=" + str(out),
            str(context),
        ])
    finally:
        shutil.rmtree(str(context), ignore_errors=True)
    for program in selection:
        say("built: {}_{}_*.tar.gz in {}".format(program.name, version(program, versions[program.name][1]), out))
    return 0


def command_install(programs, repositories, args):
    selection = chosen(programs, args)
    versions = pins(programs, args.lock)
    work = Path(args.build_dir or tempfile.mkdtemp(prefix="openwebrx-external-"))
    try:
        for program in selection:
            install(program, programs, repositories, versions, args, work)
    finally:
        if not args.build_dir:
            shutil.rmtree(str(work), ignore_errors=True)
    say("\nA running receiver finds out when it is restarted.")
    return 0


def command_remove(programs, repositories, args):
    for name in args.names:
        program = in_order(programs, [name])[-1]
        users = [p.name for p in programs.values() if name in p.requires and read_record(p) is not None]
        if users and not args.force:
            raise Fail("{} is needed by {}, which this script installed. Remove that first, or say --force.".format(
                name, ", ".join(users)))
        remove(program)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")

    sub = commands.add_parser("list", help="what is there and what is not")
    sub.add_argument("--receiver", default="http://localhost:8073", help="a running receiver to ask for its features")

    sub = commands.add_parser("check", help="like list, for scripts: fails if something is missing")
    sub.add_argument("names", nargs="*")

    sub = commands.add_parser("package", help="build, and pack the result for another machine")
    sub.add_argument("names", nargs="*")
    sub.add_argument("--all", action="store_true")
    sub.add_argument("-o", "--out", default="dist", help="where to put the archives (default: dist)")
    sub.add_argument("--docker", nargs="?", const=DEFAULT_IMAGE, metavar="IMAGE",
                     help="build in a container (default image: {})".format(DEFAULT_IMAGE))
    sub.add_argument("--lock", help=argparse.SUPPRESS)
    sub.add_argument("--build-dir", help="where to build (default: a temporary directory)")
    sub.add_argument("--force", action="store_true", help="go ahead when room is short")

    sub = commands.add_parser("install", help="make sure programs are there")
    sub.add_argument("names", nargs="*")
    sub.add_argument("--all", action="store_true")
    sub.add_argument("--from", dest="source", metavar="DIR", help="install what `package` has built, from there")
    sub.add_argument("--replace", action="store_true", help="install over what is there already")
    sub.add_argument("--lock", help=argparse.SUPPRESS)
    sub.add_argument("--build-dir", help="where to build (default: a temporary directory)")
    sub.add_argument("--force", action="store_true", help="go ahead when room is short")

    sub = commands.add_parser("remove", help="take out what this script has installed")
    sub.add_argument("names", nargs="+")
    sub.add_argument("--force", action="store_true", help="even if something else needs it")

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    try:
        programs, repositories = load_manifest()
        return globals()["command_" + args.command](programs, repositories, args)
    except Fail as e:
        say("error: " + str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
