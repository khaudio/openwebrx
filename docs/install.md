# Installing this fork

This fork builds its own Debian package and installs as the receiver. Clone it, run one command,
and the machine has a receiver: the service, its user, its data directory and the web admin. There
is no OpenWebRX+ to install first and nothing to swap afterwards.

What it does not build is the signal processing: the DSP library, the connectors to the SDR devices
and the decoders are the packages of OpenWebRX+, and the deployment adds that package repository and
takes them from it. So the fork stays the size of a fork, and the parts that are the same as
upstream's stay upstream's.

## What it runs on

The package repository of OpenWebRX+ has what is needed for:

| | |
|---|---|
| Debian | 11 bullseye, 12 bookworm, 13 trixie |
| Ubuntu | 22.04 jammy, 24.04 noble |
| Architectures | amd64, arm64, armhf |

A Raspberry Pi 4 or 5 running Raspberry Pi OS (which says it is Debian bookworm or trixie) is one of
those; so is Debian on a Pi. The receiver the fork is developed on is Debian 13 on amd64. Anything
else would have to build `python3-csdr` and `owrx-connector` by hand first, and the deployment stops
and says so rather than pretending.

The package itself is `Architecture: all`: it is Python and a web page. One built on any machine
installs on any other.

## Installing

    git clone https://github.com/khaudio/openwebrx.git
    cd openwebrx
    deploy/deploy.sh

The first run adds the package repository, installs what it takes to build a package, builds one
from the commit that is checked out, installs it with its dependencies, and starts the service. It
asks for a password for the web admin (the user is called `admin`); leaving it empty is allowed, and
`sudo openwebrx admin adduser NAME` makes a user later.

It ends by saying where the receiver page is. There is nothing else to do.

Cloning with `--recurse-submodules` is only for building the decoders under `external/` from source
(see `external/README.md`); a receiver that does not do that does not need them, and they are not
part of the package.

## Updating

    git pull
    deploy/deploy.sh

Every build is its own version, with the commit it was built from on the end of it
(`1.2.133+fork52.g887671a2`), so apt sees each as newer than the last and what is on a machine can
be told from what is in the repository:

    dpkg -l openwebrx                 # the version that is installed
    openwebrx --version               # the same, from the receiver itself
    journalctl -u openwebrx | head    # the line it logs as it starts

Settings, bookmarks, zones and users live in `/var/lib/openwebrx` and are never touched by a
deployment. Neither is anything in `/etc/openwebrx` that has been edited.

## What the deployment does

| | |
|---|---|
| `/etc/apt/sources.list.d/openwebrx-plus.list` | where the DSP packages come from |
| `/etc/apt/preferences.d/openwebrx-fork` | keeps apt from putting the packaged OpenWebRX+ over this one |
| `/usr/lib/python3/dist-packages/owrx`, `csdr`, `htdocs` | the receiver's own code |
| `/usr/bin/openwebrx` | what the service starts |
| `/lib/systemd/system/openwebrx.service` | the service |
| `/etc/openwebrx/` | the band plans, the bookmarks of the installation, `openwebrx.conf` |
| `/var/lib/openwebrx/` | what the receiver is set up as, and what it has collected |

The package repository of OpenWebRX+ has a package named `openwebrx` as well. Without the
preferences file, the next `apt upgrade` would quietly replace this fork with it. That is what the
file is for, and removing it is how one goes back:

    sudo rm /etc/apt/preferences.d/openwebrx-fork
    sudo apt install --allow-downgrades openwebrx

## Other ways to run it

**Build here, install there.** On a machine that is not the receiver:

    deploy/deploy.sh --build-only

which leaves `openwebrx_<version>_all.deb` next to the checkout. On the receiver:

    sudo apt install ./openwebrx_<version>_all.deb

The dependencies still have to be reachable there, so that machine needs the package repository of
OpenWebRX+ (the first lines of `deploy/deploy.sh` say how it is added, or run `deploy/deploy.sh
--build-only` there once).

**Build what is not committed.** `deploy/deploy.sh --dirty` packages the working tree instead of the
commit, and says so in the version. Without it a dirty tree stops the deployment, because a package
built from the commit would not have those changes in it and the mistake is a quiet one.

**Leave apt alone.** `--no-deps` skips the repository and the build tools, for a machine that has
them already.

## From a machine that ran the fork the old way

The fork used to run out of a checkout, with a drop-in that pointed the service at it
(`/etc/systemd/system/openwebrx.service.d/10-fork.conf`). The drop-in is what decides what runs, so
it has to go, or the package that was just installed is not what the receiver is using.
`deploy/deploy.sh` finds such a file, shows it and offers to remove it; `--take-over` answers yes
and `--keep-drop-in` answers no. The checkout it pointed at can be deleted afterwards.

## When something does not work

- The build runs the receiver's own tests, and a failing test stops it before anything is installed.
  That is deliberate: a commit that does not pass them does not get onto a receiver.
- `journalctl -u openwebrx -f` while reloading the page is where errors of the receiver itself show.
- A receiver that starts but finds no SDR is usually a missing connector or a device the user
  `openwebrx` may not open; `dpkg -l | grep connector` and the device's permissions are the places
  to look.
- The version of the DSP packages and this fork have to fit each other. The fork was taken from
  OpenWebRX+ 1.2.133 and is developed against `python3-csdr` 0.18.45, `owrx-connector` 0.6.5,
  `digiham` 0.6.11 and `codecserver` 0.2.0. A much newer set may not fit it.
