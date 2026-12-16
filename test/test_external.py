import importlib.util
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# What is tested here is the checkout: how the decoders under external/ are built and installed.
# A build of the package copies the receiver's own code and nothing else, so there is nothing to
# test then, and this says so instead of failing.
if not (REPO / "external" / "manage.py").exists():
    raise unittest.SkipTest("external/ is not here: this is not a checkout")

spec = importlib.util.spec_from_file_location("external_manage", str(REPO / "external" / "manage.py"))
manage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manage)
# what it would tell somebody at a terminal
manage.say = lambda text="": None


def git(*args):
    return subprocess.run(
        ["git", "-C", str(REPO)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        universal_newlines=True)


def receiverFeatures():
    """The features the receiver knows, read from its source: importing it needs a whole receiver."""
    source = (REPO / "owrx" / "feature.py").read_text(encoding="utf-8")
    block = source[source.index("    features = {"):]
    block = block[:block.index("\n    }")]
    return set(re.findall(r'^\s+"([^"]+)": \[', block, re.MULTILINE))


@unittest.skipIf(manage.tomllib is None, "needs Python 3.11")
class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.programs, self.repositories = manage.load_manifest()

    def testEveryFeatureIsOneOfTheReceiver(self):
        known = receiverFeatures()
        self.assertIn("digital_voice_digiham", known)
        for program in self.programs.values():
            for feature in program.features:
                self.assertIn(feature, known, "{} names a feature the receiver does not have".format(program.name))

    def testEverySourceIsASubmodule(self):
        listed = git("config", "-f", ".gitmodules", "--get-regexp", r"submodule\..*\.path")
        if listed.returncode != 0:
            self.skipTest("not a git checkout")
        submodules = {line.split()[1] for line in listed.stdout.splitlines()}
        sources = {"external/" + p.source for p in self.programs.values() if p.built}
        self.assertEqual(sources, {s for s in submodules if s.startswith("external/")})

    def testVersionsComeFromTheSubmodules(self):
        if git("rev-parse", "--git-dir").returncode != 0:
            self.skipTest("not a git checkout")
        versions = manage.pins(self.programs)
        self.assertEqual(set(versions), {p.name for p in self.programs.values() if p.built})
        for url, commit in versions.values():
            self.assertTrue(url.startswith("https://"))
            self.assertRegex(commit, "^[0-9a-f]{40}$")

    def testWhatIsRequiredComesFirst(self):
        names = [p.name for p in manage.in_order(self.programs, ["codecserver-softmbe"])]
        self.assertEqual(names, ["mbelib", "codecserver-softmbe"])

    def testUnknownProgramIsRefused(self):
        with self.assertRaises(manage.Fail):
            manage.in_order(self.programs, ["no-such-thing"])

    def testShellInTheManifestHasUnixLineEnds(self):
        for program in self.programs.values():
            for text in (program.build, program.after_install, program.after_remove, program.check):
                self.assertNotIn("\r", text)

    def testBuildsInstallIntoTheStagingDirectory(self):
        # a build that ignores DESTDIR would install into the machine it is built on
        for program in self.programs.values():
            if program.built:
                self.assertTrue(
                    "cmake --install" in program.build or "DESTDIR" in program.build,
                    "{} does not say where it installs to".format(program.name))


class ProgramTest(unittest.TestCase):
    def testUnknownEntryIsRefused(self):
        with self.assertRaises(manage.Fail):
            manage.Program("x", {"packages": ["x"], "check": "true", "colour": "blue"})

    def testSourceNeedsBuild(self):
        with self.assertRaises(manage.Fail):
            manage.Program("x", {"source": "x", "check": "true"})

    def testNeedsACheck(self):
        with self.assertRaises(manage.Fail):
            manage.Program("x", {"packages": ["x"]})

    def testPackageOnly(self):
        program = manage.Program("x", {"packages": ["x"], "check": "true"})
        self.assertFalse(program.built)


class AptRoomTest(unittest.TestCase):
    def testOlderWording(self):
        text = "Need to get 32.7 MB of archives.\nAfter this operation, 93.9 MB of additional disk space will be used.\n"
        self.assertAlmostEqual(manage.apt_room_needed(text), 126.6, places=1)

    def testPartlyDownloaded(self):
        text = "Need to get 1,024 kB/32.7 MB of archives.\nAfter this operation, 2,048 kB of additional disk space will be used.\n"
        self.assertAlmostEqual(manage.apt_room_needed(text), 3.072, places=3)

    def testNewerWording(self):
        text = "Summary:\n  Upgrading: 0, Installing: 3\n  Download size: 1,234 kB\n  Space needed: 4,567 kB / 146 MB available\n"
        self.assertAlmostEqual(manage.apt_room_needed(text), 5.801, places=3)

    def testNothingSaid(self):
        self.assertIsNone(manage.apt_room_needed("E: Unable to correct problems, you have held broken packages.\n"))


class RoomTest(unittest.TestCase):
    def testRefusesWhatWouldFillTheDisk(self):
        free = manage.free_mb()
        with self.assertRaises(manage.Fail):
            manage.ensure_room(free, "something big")
        manage.ensure_room(free, "something big", force=True)

    def testAllowsWhatFits(self):
        if manage.free_mb() < manage.MIN_FREE_MB + 2:
            self.skipTest("this disk is too full to test with")
        manage.ensure_room(1, "something small")


@unittest.skipIf(os.name == "nt", "links and modes as on the machines this installs to")
class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.program = manage.Program("thing", {"source": "thing", "build": "true", "check": "true"})
        stage = self.dir / "stage"
        (stage / "usr/local/lib").mkdir(parents=True)
        (stage / "usr/local/bin").mkdir(parents=True)
        (stage / "usr/local/lib/libthing.so.1.0").write_text("library")
        os.symlink("libthing.so.1.0", str(stage / "usr/local/lib/libthing.so.1"))
        (stage / "usr/local/bin/thing").write_text("program")
        os.chmod(str(stage / "usr/local/bin/thing"), 0o755)
        self.archive = self.dir / "thing.tar.gz"
        self.names = manage.write_archive(stage, self.archive)
        self.root = self.dir / "root"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def testHoldsFilesAndLinksOnly(self):
        self.assertEqual(
            self.names, ["usr/local/bin/thing", "usr/local/lib/libthing.so.1", "usr/local/lib/libthing.so.1.0"])
        with tarfile.open(str(self.archive)) as archive:
            for member in archive.getmembers():
                self.assertFalse(member.isdir())
                self.assertEqual((member.uid, member.uname), (0, "root"))

    def testInstallsAndRemembers(self):
        manage.install_archive(self.program, self.archive, "c" * 40, ["libfoo1"], root=str(self.root))
        self.assertEqual((self.root / "usr/local/lib/libthing.so.1").read_text(), "library")
        self.assertTrue(os.access(str(self.root / "usr/local/bin/thing"), os.X_OK))
        record = manage.read_record(self.program, str(self.root))
        self.assertEqual(record["commit"], "c" * 40)
        self.assertEqual(record["files"], self.names)
        self.assertEqual(record["packages"], ["libfoo1"])

    def testRemovesWhatItInstalledAndNothingElse(self):
        manage.install_archive(self.program, self.archive, "c" * 40, root=str(self.root))
        other = self.root / "usr/local/lib/libother.so"
        other.write_text("not ours")
        manage.remove(self.program, root=str(self.root))
        for name in self.names:
            self.assertFalse(os.path.lexists(str(self.root / name)))
        self.assertTrue(other.exists())
        self.assertIsNone(manage.read_record(self.program, str(self.root)))

    def testDoesNotRemoveWhatItDidNotInstall(self):
        with self.assertRaises(manage.Fail):
            manage.remove(self.program, root=str(self.root))

    def testRefusesAnArchiveThatReachesOutside(self):
        bad = self.dir / "bad.tar.gz"
        with tarfile.open(str(bad), "w:gz") as archive:
            info = tarfile.TarInfo("../outside")
            info.size = 1
            archive.addfile(info, io.BytesIO(b"x"))
        with self.assertRaises(manage.Fail):
            manage.archive_members(bad)

    def testRefusesAnArchiveWithDirectories(self):
        bad = self.dir / "bad.tar.gz"
        with tarfile.open(str(bad), "w:gz") as archive:
            info = tarfile.TarInfo("usr")
            info.type = tarfile.DIRTYPE
            info.mode = 0o700
            archive.addfile(info)
        with self.assertRaises(manage.Fail):
            manage.archive_members(bad)

    def testEmptyBuildIsAnError(self):
        (self.dir / "empty").mkdir()
        with self.assertRaises(manage.Fail):
            manage.write_archive(self.dir / "empty", self.dir / "empty.tar.gz")


class LockTest(unittest.TestCase):
    def testVersionsFromAFile(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "lock.json"
            lock.write_text(json.dumps({"thing": ["https://example.org/thing.git", "a" * 40]}))
            self.assertEqual(manage.pins({}, str(lock)), {"thing": ("https://example.org/thing.git", "a" * 40)})
