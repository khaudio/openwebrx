#!/bin/bash
#
# What an SDR needs on the machine, so that the receiver can use it.
#
#     deploy/drivers.sh --list          what this knows about
#     deploy/drivers.sh --check         what is installed, and what is plugged in
#     deploy/drivers.sh hackrf          install what a HackRF needs
#     deploy/drivers.sh hackrf bladerf  or several
#
# This is not part of a deployment (deploy/deploy.sh) on purpose: a receiver is whatever hardware
# somebody has, and installing drivers for devices that are not there is noise. Run it once for the
# devices this machine has.
#
# What it installs is the SoapySDR module for the device and the library under it, which is what
# the receiver's connectors talk to, and the device's own tools, which are what one reaches for
# when something does not work. It also sees to the part that is easy to miss: that the user the
# service runs as may open the device.
#
set -euo pipefail

say() { printf '\n==> %s\n' "$1"; }
die() { printf '\n%s\n' "$1" >&2; exit 1; }

if [ "$(id -u)" = 0 ]; then SUDO=""; else
    command -v sudo >/dev/null || die "this needs root, and sudo is not installed."
    SUDO="sudo"
fi

# What each device wants, and how it is known on the USB bus. The names without a version in them
# (soapysdr-module-hackrf) are the ones Debian and Ubuntu keep across releases.
packages_for() {
    case "$1" in
        hackrf)  echo "libhackrf0 soapysdr-module-hackrf hackrf" ;;
        bladerf) echo "libbladerf2 soapysdr-module-bladerf bladerf" ;;
        rtlsdr)  echo "librtlsdr0 soapysdr-module-rtlsdr rtl-sdr" ;;
        airspy)  echo "libairspy0 soapysdr-module-airspy airspy" ;;
        *) return 1 ;;
    esac
}

ids_for() {
    case "$1" in
        # a HackRF One, a HackRF Pro (which says it is one), a Jawbreaker, a rad1o
        hackrf)  echo "1d50:6089 1d50:604b 1d50:cc15" ;;
        # bladeRF 1 (x40, x115) and bladeRF 2.0 micro (xA4, xA9)
        bladerf) echo "2cf0:5246 2cf0:5250" ;;
        rtlsdr)  echo "0bda:2838 0bda:2832" ;;
        airspy)  echo "1d50:60a1" ;;
    esac
}

says_for() {
    case "$1" in
        hackrf)  echo "HackRF One, HackRF Pro, Jawbreaker, rad1o" ;;
        bladerf) echo "bladeRF 1 and bladeRF 2.0 micro" ;;
        rtlsdr)  echo "RTL-SDR dongles" ;;
        airspy)  echo "Airspy R2 and Mini" ;;
    esac
}

KNOWN="hackrf bladerf rtlsdr airspy"

# Debian has every SoapySDR module twice: under its own name and under one with the version of
# SoapySDR in it, where the first is a package that asks for the second. Either is the module, so
# neither is missing when the other is there.
have_package() {
    dpkg -s "$1" >/dev/null 2>&1 && return 0
    case "$1" in
        soapysdr-module-*) dpkg -s "soapysdr0.8-module-${1#soapysdr-module-}" >/dev/null 2>&1 ;;
        *) return 1 ;;
    esac
}

# ---------------------------------------------------------------- what is plugged in

plugged() {
    # the devices on the USB bus, read out of /sys: it asks nothing of the device, so it does not
    # get in the way of a receiver that is using it
    local want found="" dir vendor product name
    for want in $(ids_for "$1"); do
        for dir in /sys/bus/usb/devices/*/; do
            [ -f "$dir/idVendor" ] || continue
            vendor="$(cat "$dir/idVendor")"
            product="$(cat "$dir/idProduct")"
            if [ "$vendor:$product" = "$want" ]; then
                name="$(cat "$dir/product" 2>/dev/null || echo "$want")"
                found="$found$name ($want) "
            fi
        done
    done
    echo "$found"
}

# ---------------------------------------------------------------- saying what there is

if [ "${1:-}" = "--list" ]; then
    echo
    printf '   %-10s %-38s %s\n' "name" "what it is for" "packages"
    for name in $KNOWN; do
        printf '   %-10s %-38s %s\n' "$name" "$(says_for "$name")" "$(packages_for "$name")"
    done
    echo
    echo "   An SDRplay needs its maker's own driver, which is not a package anybody may ship:"
    echo "   the OpenWebRX+ package repository has the way to it on https://luarvique.github.io/ppa/"
    exit 0
fi

if [ "${1:-}" = "--check" ]; then
    echo
    for name in $KNOWN; do
        missing=""
        for p in $(packages_for "$name"); do
            have_package "$p" || missing="$missing $p"
        done
        here="$(plugged "$name")"
        printf '   %-10s %-26s %s\n' "$name" \
            "$([ -z "$missing" ] && echo "installed" || echo "not installed")" \
            "$([ -n "$here" ] && echo "plugged in: $here" || echo "")"
        [ -n "$missing" ] && [ -n "$here" ] && printf '   %-10s %s\n' "" "   missing:$missing"
    done
    echo
    if command -v SoapySDRUtil >/dev/null; then
        echo "   the modules SoapySDR has found:"
        SoapySDRUtil --info 2>/dev/null | sed -n '/Available factories/,+1p' | sed 's/^/   /'
    else
        echo "   soapysdr-tools is not installed, so what SoapySDR sees cannot be shown here."
    fi
    id openwebrx >/dev/null 2>&1 && echo "   the service user: $(id openwebrx)"
    exit 0
fi

[ $# -gt 0 ] || { echo "say which: $KNOWN   (--list, --check)"; exit 2; }

for name in "$@"; do
    packages_for "$name" >/dev/null || die "nothing known about \"$name\". There is: $KNOWN"
done

# ---------------------------------------------------------------- install

$SUDO apt-get update -qq

for name in "$@"; do
    say "$name: $(says_for "$name")"
    wanted=""
    for p in $(packages_for "$name"); do
        if have_package "$p"; then
            continue
        elif [ -n "$(apt-cache policy "$p" 2>/dev/null | awk '/Candidate:/ && $2 != "(none)" {print $2}')" ]; then
            wanted="$wanted $p"
        else
            echo "    no package called $p here; going on without it"
        fi
    done
    # SoapySDRUtil, for saying what SoapySDR can see afterwards
    have_package soapysdr-tools || wanted="$wanted soapysdr-tools"
    if [ -n "$wanted" ]; then
        $SUDO apt-get install -y -qq $wanted
    else
        echo "    everything it needs is installed already"
    fi

    case "$name" in
        bladerf)
            # The rules that come with the bladeRF give the device to whoever is logged in at the
            # machine (TAG+="uaccess"). The receiver runs as a system user with no session, so on a
            # machine nobody is logged into, which is what a receiver usually is, that gives it
            # nothing. This puts the device in the group the receiver's user is in.
            RULES=/etc/udev/rules.d/60-bladerf-openwebrx.rules
            say "giving the bladeRF to the group the receiver runs in"
            $SUDO tee "$RULES" >/dev/null <<'EOF'
# The packaged rules tag the bladeRF for whoever is logged in at the machine (uaccess), which is
# nobody on a receiver. OpenWebRX runs as a system user that is in plugdev.
SUBSYSTEM=="usb", ATTR{idVendor}=="2cf0", ATTR{idProduct}=="5246", MODE="660", GROUP="plugdev"
SUBSYSTEM=="usb", ATTR{idVendor}=="2cf0", ATTR{idProduct}=="5250", MODE="660", GROUP="plugdev"
EOF
            if ! apt-cache policy bladerf-firmware-fx3 2>/dev/null | grep -q 'Candidate: [0-9]'; then
                echo
                echo "    A bladeRF loads an FPGA image every time it is powered up, unless one is"
                echo "    flashed into it. The images are packages (bladerf-fpga-hostedx40,"
                echo "    -hostedx115, -hostedxa4, -hostedxa9) and the FX3 firmware is"
                echo "    bladerf-firmware-fx3, all in the non-free-firmware component, which this"
                echo "    machine does not have switched on. Either switch it on for this release"
                echo "    and install the one for your board, or put the image where libbladeRF"
                echo "    looks (/usr/share/Nuand/bladeRF/) from https://www.nuand.com/fpga_images/."
            fi
            ;;
        rtlsdr)
            # The television driver of the kernel takes these devices as it finds them, and then
            # nothing else can have them.
            BLACKLIST=/etc/modprobe.d/openwebrx-rtlsdr.conf
            say "keeping the kernel's television driver off the dongles"
            $SUDO tee "$BLACKLIST" >/dev/null <<'EOF'
# These dongles are used as receivers here, not as television tuners. Without this the kernel's
# driver takes them first and nothing else can open them.
blacklist dvb_usb_rtl28xxu
EOF
            $SUDO modprobe -r dvb_usb_rtl28xxu 2>/dev/null || true
            ;;
    esac
done

# ---------------------------------------------------------------- may the receiver open it

if id openwebrx >/dev/null 2>&1; then
    if ! id -nG openwebrx | tr ' ' '\n' | grep -qx plugdev; then
        say "putting the receiver's user in plugdev, which is what the rules give the devices to"
        $SUDO usermod -aG plugdev openwebrx
        echo "    the service has to be restarted for that: sudo systemctl restart openwebrx"
    fi
fi

say "telling udev about the rules that were put there"
$SUDO udevadm control --reload-rules
$SUDO udevadm trigger --subsystem-match=usb || true

echo
for name in "$@"; do
    here="$(plugged "$name")"
    if [ -n "$here" ]; then
        echo "    $name: $here is on the bus."
    else
        echo "    $name: nothing of that kind is plugged in at the moment."
    fi
done
echo
echo "    A device that was already plugged in when this ran keeps the permissions it was given"
echo "    then: unplug it and plug it back in, or restart the machine."
echo "    What SoapySDR sees:  SoapySDRUtil --find"
echo "    What the receiver sees is on its Settings page, under SDR devices."
