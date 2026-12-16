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

`make install` does the same, for hands that type that first; `make` on its own says what else
there is. Nothing in the receiver is compiled, so there is no build step of its own: the server is
Python and the page is plain JavaScript and CSS.

## The decoders

Most of what the receiver can decode is other programs. They come in three kinds, and a deployment
treats them differently:

- **Part of the receiver.** FAX, SSTV, AIS, FLEX, POCSAG, ISM, RDS, CW, RTTY, SAM and the rest are
  in the DSP library, which is a dependency: they are there as soon as the receiver is.
- **Packages.** `digiham` (DMR, YSF, D-Star, NXDN, P25 phase 1), `direwolf` (APRS), `dumpvdl2`,
  `acarsdec`, `dumphfdl`, `rtl-433`, `multimon-ng`, `dablin`, `dump1090-fa-minimal`, `redsea` and
  more are `Recommends` of this package, and apt installs those by default. So they arrive with the
  receiver and nothing has to be done about them. `apt install --no-install-recommends` is how to
  say no.
- **Built from source** (`external/`): the decoders that nobody packages, because of the patents on
  what they decode. That is `dsd-fme`, which is what the modes starting with "DSD" are, and
  `mbelib` and `codecserver-softmbe` under it. These are **not** installed by a plain deployment:

      deploy/deploy.sh --with-external     # with the deployment
      external/manage.py install --all     # or at any time afterwards
      external/manage.py list              # what is there and what is not

  It wants compilers and a few hundred megabytes of room, and takes a while on a small machine.
  `external/README.md` says how it works, including building them on one machine for another.
  Cloning with `--recurse-submodules` is not needed for it: what is built is the commit this
  repository pins, which `external/manage.py` fetches itself when the submodule is not checked out.

A receiver without any of the third kind does everything else it did before; the modes it cannot do
are not offered. The "Features" page of a running receiver says what it found.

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

## The SDR

A deployment installs no drivers: a receiver is whatever hardware somebody has, and drivers for
devices that are not there are noise. One command per device, once:

    deploy/drivers.sh --list      what it knows about
    deploy/drivers.sh --check     what is installed, and what is plugged in
    deploy/drivers.sh hackrf      a HackRF, including the HackRF Pro
    deploy/drivers.sh bladerf     a bladeRF 1 or 2.0 micro

It installs the SoapySDR module for the device and the library under it, which is what the
receiver's connectors talk to, and the device's own tools, which are what one reaches for when
something does not work. Then it sees to the part that is easy to miss: that the user the service
runs as may open the device.

- **The HackRF Pro needs nothing of its own.** It says it is a HackRF One on the bus
  (`1d50:6089`), so the ordinary libhackrf and its udev rule are all of it.
- **A bladeRF needs a rule the packaged one does not give it.** What comes with the bladeRF hands
  the device to whoever is logged in at the machine (`TAG+="uaccess"`), and a receiver runs as a
  system user with no session: on a machine nobody is logged into, which is what a receiver
  usually is, that is nothing at all. `drivers.sh` adds a rule that puts the device in `plugdev`,
  which the receiver's user is in. It also says what to do about the FPGA image, which a bladeRF
  loads at every power-up and Debian keeps in `non-free-firmware`.
- **An RTL-SDR dongle** gets the kernel's television driver kept off it.
- **An SDRplay** needs its maker's own driver, which nobody may package; the OpenWebRX+ package
  repository has the way to it.

A device that was plugged in before its rule was installed keeps the permissions it had: unplug it
and plug it in again. `deploy/drivers.sh --check` says what is there, and asks the device nothing,
so it can be run while the receiver is using it.

## Moving a receiver to another machine

What a receiver has been set up as lives in `/var/lib/openwebrx`: `settings.json` (everything the
settings pages set, the SDR and its profiles), `bookmarks.json`, `zones.json`, and `users.json`
(the users of the settings pages, with their passwords hashed). Nothing of it is in this
repository, and none of it should ever be: it says where the receiver is and what is listened to
around it.

    deploy/settings.sh save              # on the machine that has them
    scp local/openwebrx-*.tar.gz pi:     # or however it gets there
    deploy/settings.sh load openwebrx-....tar.gz    # on the other one

`save` without a name writes into `local/`, which `.gitignore` keeps out of the repository, and
makes the file readable by you alone. `show FILE` says what is in one without unpacking it: the
receiver's name, its SDRs and how many profiles, zones and bookmarks there are. `load` keeps what
is on the machine already (`/var/lib/openwebrx/before-load-<when>.tar.gz`), stops the receiver,
puts the files in place with the right owner, and starts it again.

What is not carried: what the receiver has downloaded for itself (the shortwave schedule, the
repeaters, the other receivers on the map), which comes back by itself, and `/etc/openwebrx`, which
belongs to the package. The users come with it, so the admin password on the new machine becomes
the one from the old.

The SDR has to be there, with its driver, or the receiver starts and finds nothing:
`deploy/drivers.sh --check`.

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
them already. That machine needs `python3-csdr` among them: the build imports it, whether or not
the tests run, and says `Unmet build dependencies` without it. `--no-test` builds without running
the tests.

**Through make.** `make deb`, `make install`, `make external`, `make test`, `make clean`. They are
one line each and call what is above; the options are on `deploy/deploy.sh`.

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
