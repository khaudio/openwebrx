#!/bin/bash
#
# Builds this fork into a Debian package and installs it.
#
# Run it after every pull, on the machine the receiver runs on:
#
#     git pull && deploy/deploy.sh
#
# What it does, in this order: makes sure the package repository of OpenWebRX+ is known to apt
# (that is where the DSP libraries and the connectors come from, which this fork does not build),
# installs what is needed to build a package, builds one out of the commit that is checked out,
# installs it, and keeps apt from replacing it with the one from that repository.
#
# The first run on a machine that has never had a receiver on it sets everything up: the service,
# its user, its data directory, and a question for the password of the web admin. Later runs
# replace the code and restart the service. Nothing of the receiver's own (its settings, its
# bookmarks, its zones, under /var/lib/openwebrx) is touched.
#
# It needs a Debian or Ubuntu the package repository has: bullseye, bookworm, trixie, jammy or
# noble, on amd64, arm64 or armhf. A Raspberry Pi running Raspberry Pi OS is one of those.
#
set -euo pipefail

BUILD_ONLY=0
NO_DEPS=0
NO_TEST=0
WITH_EXTERNAL=0
TAKE_OVER=
DIRTY=0
KEEP=0

usage() {
    cat <<'EOF'
Usage: deploy/deploy.sh [options]

  --build-only   build the package and stop; say where it is
  --no-deps      do not touch apt: no repository, no build tools
  --no-test      build without running the receiver's tests
  --with-external  build and install the decoders that nobody packages (external/), which
                 takes compilers, a few hundred megabytes and a while
  --dirty        build what is in the working tree, not what is committed
  --take-over    remove a drop-in that runs the fork from a checkout, without asking
  --keep-drop-in leave such a drop-in alone, without asking
  --keep         leave the directory the package was built in
  -h, --help     this
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --build-only) BUILD_ONLY=1 ;;
        --no-deps) NO_DEPS=1 ;;
        --no-test) NO_TEST=1 ;;
        --with-external) WITH_EXTERNAL=1 ;;
        --dirty) DIRTY=1 ;;
        --take-over) TAKE_OVER=yes ;;
        --keep-drop-in) TAKE_OVER=no ;;
        --keep) KEEP=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

say() { printf '\n==> %s\n' "$1"; }
die() { printf '\n%s\n' "$1" >&2; exit 1; }

command -v git >/dev/null || die "git is not installed."
REPO="$(git rev-parse --show-toplevel 2>/dev/null)" || die "deploy.sh has to be run inside the checkout."
cd "$REPO"
[ -f debian/control ] || die "no debian/control in $REPO: this is not the receiver's repository."

if [ "$(id -u)" = 0 ]; then
    SUDO=""
else
    command -v sudo >/dev/null || die "this needs root, and sudo is not installed."
    SUDO="sudo"
fi

# ---------------------------------------------------------------- what this machine is

. /etc/os-release
CODENAME="${VERSION_CODENAME:-${UBUNTU_CODENAME:-}}"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo unknown)"
case "$CODENAME" in
    bullseye|bookworm|trixie|jammy|noble) ;;
    "") die "cannot tell what this system is: /etc/os-release says no codename." ;;
    *) die "the package repository of OpenWebRX+ has nothing for ${PRETTY_NAME:-$CODENAME}.
It has bullseye, bookworm, trixie, jammy and noble. Its dependencies (python3-csdr,
owrx-connector) would have to be built by hand on anything else." ;;
esac
say "$PRETTY_NAME ($CODENAME, $ARCH)"

# ---------------------------------------------------------------- the version this build gets
#
# The name in debian/changelog says which OpenWebRX+ this fork follows and that it is a fork; what
# is added here says which commit it was built from. So every commit makes a package that apt sees
# as newer than the one before it, and what is installed can be told from what is in the repository
# (dpkg -l openwebrx, or the line the receiver logs as it starts).

BASE="$(dpkg-parsechangelog -S Version)"
# how many commits this fork is past the OpenWebRX+ it was taken from (CLAUDE.md names it); all of
# the history where that commit is not there, which a shallow clone is
FORKED_AT=9bfc9212
COUNT="$(git rev-list --count "$FORKED_AT..HEAD" 2>/dev/null || git rev-list --count HEAD)"
SHA="$(git rev-parse --short=9 HEAD)"
VERSION="${BASE}${COUNT}.g${SHA}"
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    if [ "$DIRTY" = 1 ]; then
        VERSION="${VERSION}.dirty$(date -u +%Y%m%d%H%M%S)"
    else
        die "there are changes that are not committed. Commit them, or build what is in the
working tree with --dirty. A package built from the commit would not have them in it."
    fi
fi
say "building openwebrx $VERSION"

# ---------------------------------------------------------------- what it takes to build and run

if [ "$NO_DEPS" = 0 ]; then
    LIST=/etc/apt/sources.list.d/openwebrx-plus.list
    KEY=/etc/apt/trusted.gpg.d/openwebrx-plus.gpg
    if [ ! -f "$LIST" ] || [ ! -f "$KEY" ]; then
        say "adding the package repository of OpenWebRX+, which has what this fork needs to run"
        $SUDO apt-get update -qq
        $SUDO apt-get install -y -qq curl gnupg ca-certificates
        curl -fsS https://luarvique.github.io/ppa/openwebrx-plus.gpg | $SUDO gpg --yes --dearmor -o "$KEY"
        echo "deb [signed-by=$KEY] https://luarvique.github.io/ppa/$CODENAME ./" | $SUDO tee "$LIST" >/dev/null
        $SUDO apt-get update -qq
    fi
    say "installing what it takes to build a package"
    $SUDO apt-get install -y -qq build-essential fakeroot debhelper dh-python python3-all python3-setuptools
    # The DSP bindings and the connectors are what the receiver runs on, and the build needs them
    # too (see the tests below). They are dependencies of the package in any case, so installing
    # them here only brings them a few minutes forward.
    say "installing the DSP library and the connectors, which the receiver runs on"
    $SUDO apt-get install -y -qq python3-csdr owrx-connector
fi

# ---------------------------------------------------------------- build it

WORK="$(mktemp -d /tmp/openwebrx-build.XXXXXX)"
if [ "$KEEP" = 0 ]; then
    trap 'rm -rf "$WORK"' EXIT
fi
SRC="$WORK/openwebrx"
mkdir -p "$SRC"

# Only what is committed goes into the package, or, with --dirty, what is in the working tree with
# everything .gitignore keeps out left out: a receiver's own zones and whatever lies in local/ are
# nobody else's business and have no place in a package.
if [ "$DIRTY" = 1 ]; then
    git ls-files -z --cached --others --exclude-standard | tar --null -T - -cf - | tar -x -C "$SRC"
else
    git archive HEAD | tar -x -C "$SRC"
fi

# What the receiver says it is, in its log and to "openwebrx --version". A checkout that is run
# without being packaged has no such file and says nothing.
cat > "$SRC/owrx/build.py" <<EOF
# Written by deploy/deploy.sh when this was packaged. Not part of the repository.
fork_version = "$VERSION"
built = "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
EOF

# The version of this build, in the changelog the package is built from. The one in the repository
# keeps the name without a build on the end of it.
CHANGELOG="$SRC/debian/changelog"
{
    printf '%s (%s) %s; urgency=low\n\n  * Built from %s.\n\n -- %s  %s\n\n' \
        "$(dpkg-parsechangelog -S Source)" "$VERSION" "$CODENAME" "$SHA" \
        "$(dpkg-parsechangelog -S Maintainer)" "$(date -R)"
    cat "$CHANGELOG"
} > "$CHANGELOG.new"
mv "$CHANGELOG.new" "$CHANGELOG"

# The tests run as part of the build, so a commit that does not pass them does not reach a
# receiver. The tests that need the DSP library skip themselves where it is missing, but the build
# needs it all the same: what discovers them imports every package it walks through, and csdr/
# imports pycsdr at its top. So it is installed above, with the build tools. Without it the build
# fails in its own tests on a machine that has never had a receiver on it, which is the one machine
# where a first deployment is most likely to be run.
if [ "$NO_TEST" = 1 ]; then
    say "building the package, without running the tests"
    ( cd "$SRC" && DEB_BUILD_OPTIONS="${DEB_BUILD_OPTIONS:-} nocheck" dpkg-buildpackage -b -uc -us )
else
    say "building the package (it runs the receiver's tests on the way)"
    ( cd "$SRC" && dpkg-buildpackage -b -uc -us )
fi

DEB="$(ls "$WORK"/openwebrx_*_all.deb 2>/dev/null | head -1)"
[ -n "$DEB" ] || die "the build made no package."

if [ "$BUILD_ONLY" = 1 ]; then
    OUT="$(cd "$REPO/.." && pwd)/$(basename "$DEB")"
    cp "$DEB" "$OUT"
    say "built: $OUT"
    echo "    install it on a receiver with: sudo apt install $OUT"
    exit 0
fi

# ---------------------------------------------------------------- install it

say "installing $(basename "$DEB")"
# --force-confold: a receiver's own /etc/openwebrx is never written over by a deployment
$SUDO apt-get install -y --reinstall --allow-downgrades -o Dpkg::Options::=--force-confold "$DEB"

# Keep apt from putting the packaged OpenWebRX+ over this one. Its repository is where the
# dependencies come from, and it has a package of the same name; without this, the next
# "apt upgrade" would quietly take the fork off the machine.
PIN=/etc/apt/preferences.d/openwebrx-fork
$SUDO tee "$PIN" >/dev/null <<'EOF'
# The receiver is built from its own repository (deploy/deploy.sh). The package repository of
# OpenWebRX+, which the dependencies come from, has a package of the same name: this says that the
# one named openwebrx is never to be taken from there, whatever its version. Everything else from
# that repository (python3-csdr, owrx-connector, the decoders) is untouched by this.
#
# Remove this file to go back to the packaged OpenWebRX+:
#   sudo rm /etc/apt/preferences.d/openwebrx-fork
#   sudo apt install --allow-downgrades openwebrx
Package: openwebrx
Pin: origin luarvique.github.io
Pin-Priority: -1
EOF

# A machine that ran the fork the old way, out of a checkout, has a drop-in that says so. With the
# package installed it is what still decides what runs, so it has to go, or nothing changes.
DROPIN=/etc/systemd/system/openwebrx.service.d/10-fork.conf
if [ -f "$DROPIN" ]; then
    echo
    echo "This machine still has $DROPIN,"
    echo "which starts the receiver from a checkout instead of what is installed:"
    sed 's/^/    /' "$DROPIN"
    if [ -z "$TAKE_OVER" ]; then
        if [ -t 0 ]; then
            read -r -p "Remove it, so that the package that was just installed is what runs? [Y/n] " answer
            case "$answer" in [Nn]*) TAKE_OVER=no ;; *) TAKE_OVER=yes ;; esac
        else
            TAKE_OVER=no
        fi
    fi
    if [ "$TAKE_OVER" = yes ]; then
        $SUDO rm -f "$DROPIN"
        $SUDO rmdir --ignore-fail-on-non-empty /etc/systemd/system/openwebrx.service.d || true
        $SUDO systemctl daemon-reload
        say "the drop-in is gone; what is installed is what runs"
    else
        say "left alone: the receiver goes on running from the checkout it names, not from this package"
    fi
fi

# The decoders that come as packages are Recommends of this one, so apt has them already. The ones
# that nobody packages, because of the patents on what they decode or because nobody has, are built
# from the sources that external/ pins (external/README.md). They are asked for, not assumed: they
# want compilers and a few hundred megabytes, and a receiver without them does what it did before.
if [ "$WITH_EXTERNAL" = 1 ]; then
    say "building the decoders that are not packaged (external/)"
    "$REPO/external/manage.py" install --all
fi

$SUDO systemctl enable --now openwebrx >/dev/null 2>&1 || true
$SUDO systemctl restart openwebrx
sleep 2

say "what runs now"
systemctl --no-pager --lines=0 status openwebrx | sed -n '1,6p' || true
PORT="$(awk -F= '/^port/ {gsub(/[^0-9]/, "", $2); print $2}' /etc/openwebrx/openwebrx.conf 2>/dev/null | head -1)"
echo
echo "    openwebrx $VERSION"
echo "    the receiver page: http://$(hostname -I 2>/dev/null | awk '{print $1}'):${PORT:-8073}/"
echo
if [ "$WITH_EXTERNAL" = 0 ] && ! "$REPO/external/manage.py" check >/dev/null 2>&1; then
    echo "    some decoders that this receiver knows are not installed. The ones that come as"
    echo "    packages are in now; the ones that have to be built are not:"
    echo "        external/manage.py list          what is there and what is not"
    echo "        deploy/deploy.sh --with-external build and install them"
    echo
fi
echo "    its log:           journalctl -u openwebrx -f"
echo "    what is installed: dpkg -l openwebrx"
echo "    back to the packaged OpenWebRX+:"
echo "                       sudo rm $PIN && sudo apt install --allow-downgrades openwebrx"
