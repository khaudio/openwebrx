# Installing this fork

This fork does not come as a package. It runs on top of an installed OpenWebRX+: the packages bring
the DSP libraries, the connectors to the SDR devices, the service and its user, and the fork takes
the place of the receiver's own code. Nothing of the installed OpenWebRX+ is changed, and going back
to it is removing one file.

This is how the receiver the fork is developed on is set up: Debian 13, OpenWebRX+ 1.2.133 from its
package repository, with `python3-csdr` 0.18.45, `digiham` 0.6.11, `owrx-connector` 0.6.5 and
`codecserver` 0.2.0. It has not been tried on a machine that was set up from nothing by these steps,
nor on other systems. The fork was taken from OpenWebRX+ 1.2.133; a much newer or older set of
packages may not fit it.

## 1. Install OpenWebRX+

Follow its own instructions: packages for Debian, Ubuntu and Raspberry Pi OS are in the
[package repository](https://luarvique.github.io/ppa/). Get it to the point where the receiver page
opens in a browser and the SDR is received. If something does not work at this point, it is not the
fork.

Make a user for the settings pages, if there is none yet:

    sudo openwebrx admin adduser NAME

## 2. Get the fork

Put it where the user the service runs as (`openwebrx`) can read it. A home directory usually is not
such a place.

    sudo mkdir -p /srv/openwebrx-fork
    sudo chown "$USER" /srv/openwebrx-fork
    git clone --recurse-submodules URL-OF-THIS-REPOSITORY /srv/openwebrx-fork

Any directory will do; the steps below call it `/srv/openwebrx-fork`. The submodules are the sources
of the decoders under `external/`; a receiver that does not build those does not need them, and
`git clone` without `--recurse-submodules` is enough.

## 3. Run the fork in place of the packaged code

The service is started by systemd. A file next to its unit says what to start instead:

    sudo mkdir -p /etc/systemd/system/openwebrx.service.d
    sudo tee /etc/systemd/system/openwebrx.service.d/10-fork.conf > /dev/null <<'EOF'
    # Runs the fork instead of the packaged code. To go back to the package: remove this file, then
    #   systemctl daemon-reload && systemctl restart openwebrx
    [Service]
    ExecStart=
    ExecStart=/usr/bin/python3 /srv/openwebrx-fork/openwebrx.py
    EOF
    sudo systemctl daemon-reload
    sudo systemctl restart openwebrx

The empty `ExecStart=` is needed: it takes away what the unit starts, and the line after it says what
to start. To see that it worked:

    systemctl status openwebrx        # shows the python3 line from above as what runs
    journalctl -u openwebrx -n 30     # ends in "Ready to serve requests."

and on the receiver page the mode buttons end with **Zones**, and the settings have a page of that
name.

The fork uses the settings, bookmarks and users that are there: they are in the data directory of
the installed OpenWebRX+ (`/var/lib/openwebrx`) and in `/etc/openwebrx`, where the packaged code has
them, and it keeps what it adds (`zones.json`) in the same place.

## 4. The decoders that are installed separately

Some modes need a program the receiver does not ship: the software voice codec for DMR, NXDN,
D-Star and YSF, and DSD-FME for P25 and for digital channels in zones. `external/` builds and
installs them, on the receiver or, if its disk is small, on another machine with Docker:

    external/manage.py list                 # what there is, and what is installed
    external/manage.py install dsd-fme      # build and install on this machine

`external/README.md` has the rest. Restart the receiver afterwards. None of this is needed for the
receiver to run; without a program, the modes that need it are not offered.

## Updating

    cd /srv/openwebrx-fork
    git pull
    sudo systemctl restart openwebrx

What is under `htdocs` (the pages) is read from disk for every request, so a change to it is there
with the next reload of the page. A change to the Python code needs the restart, which disconnects
whoever is listening.

## Going back

    sudo rm /etc/systemd/system/openwebrx.service.d/10-fork.conf
    sudo systemctl daemon-reload
    sudo systemctl restart openwebrx

The packaged code runs again, with the same settings. It does not know what the fork has added: set
the "Initial modulation" of a profile that starts in a mode of the fork (Zones, or one of the modes
by DSD-FME) to something else first. `zones.json` is left alone and is there again when the fork is.

## What is one's own

Zones are made on the receiver (settings, "Zones"), by hand or by import, and are kept in its data
directory. None are shipped: the channels around a receiver are that receiver's. `.gitignore` keeps
zone files and a directory `local/` out of this repository, for lists and notes kept next to the code.
