#!/bin/bash
#
# What one receiver has been set up as, taken off it and put on another.
#
#     deploy/settings.sh save            write an archive (into local/, which git keeps out)
#     deploy/settings.sh save FILE       or where you say
#     deploy/settings.sh show FILE       what is in one
#     deploy/settings.sh load FILE       put it on this machine
#
# What it carries is the receiver's own: its settings and SDR profiles, its bookmarks, its zones,
# and the users of its settings pages. **None of that belongs in the repository.** It says where
# the receiver is, which channels are listened to around it, and it holds the hashed passwords of
# its users. An archive written without a name goes into local/, which .gitignore keeps out; keep
# it that way, or keep it off the machine altogether.
#
# What it does not carry: what the receiver has downloaded for itself (the shortwave schedule, the
# list of repeaters, the other receivers on the map), which comes back by itself, and anything
# under /etc/openwebrx, which belongs to the package and is the same on both machines.
#
set -euo pipefail

DATA="${OWRX_DATA:-/var/lib/openwebrx}"
# what is the receiver's own, in the order it is read in
FILES="settings.json bookmarks.json zones.json users.json"

say() { printf '\n==> %s\n' "$1"; }
die() { printf '\n%s\n' "$1" >&2; exit 1; }

if [ "$(id -u)" = 0 ]; then SUDO=""; else
    command -v sudo >/dev/null || die "this needs root, and sudo is not installed."
    SUDO="sudo"
fi

REPO="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
ACTION="${1:-}"
shift || true

case "$ACTION" in

save)
    OUT="${1:-}"
    if [ -z "$OUT" ]; then
        mkdir -p "$REPO/local"
        OUT="$REPO/local/openwebrx-$(hostname -s)-$(date -u +%Y%m%d-%H%M%S).tar.gz"
    fi
    [ -d "$DATA" ] || die "$DATA is not there: is a receiver installed on this machine?"
    have=""
    for f in $FILES; do
        [ -e "$DATA/$f" ] && have="$have $f"
    done
    [ -n "$have" ] || die "nothing of a receiver's own in $DATA."
    say "taking$have out of $DATA"
    $SUDO tar -C "$DATA" -czf "$OUT" $have
    $SUDO chown "$(id -u):$(id -g)" "$OUT"
    chmod 600 "$OUT"
    ls -l "$OUT" | awk '{printf "    %s  %s bytes\n", $NF, $5}'
    echo
    echo "    It holds where this receiver is, what it listens to and the passwords of its users."
    echo "    It is readable by you alone. Do not put it in the repository."
    echo "    On the other machine:  deploy/settings.sh load $(basename "$OUT")"
    ;;

show)
    FILE="${1:-}"
    [ -f "$FILE" ] || die "say which archive: deploy/settings.sh show FILE"
    say "what is in $(basename "$FILE")"
    tar -tzvf "$FILE" | awk '{printf "    %-20s %8s bytes\n", $NF, $3}'
    echo
    for f in settings.json zones.json bookmarks.json; do
        tar -xzOf "$FILE" "$f" 2>/dev/null | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit()
name = '$f'
if name == 'settings.json':
    sdrs = d.get('sdrs', {})
    print('    the receiver: %s' % d.get('receiver_name', '(no name)'))
    for s in sdrs.values():
        print('    an SDR:       %s (%s), %d profiles' % (s.get('name', '?'), s.get('type', '?'), len(s.get('profiles', {}))))
elif name == 'zones.json':
    zones = d if isinstance(d, list) else d.get('zones', [])
    print('    zones:        %d' % len(zones))
elif name == 'bookmarks.json':
    print('    bookmarks:    %d' % len(d))
" || true
    done
    ;;

load)
    FILE="${1:-}"
    [ -f "$FILE" ] || die "say which archive: deploy/settings.sh load FILE"
    [ -d "$DATA" ] || die "$DATA is not there: install the receiver first (deploy/deploy.sh)."
    for f in $(tar -tzf "$FILE"); do
        case " $FILES " in
            *" $f "*) ;;
            *) die "$FILE has $f in it, which is not one of the receiver's own files. Not touching anything." ;;
        esac
    done

    # What is there now, kept whole, before anything is written over.
    KEEP="$DATA/before-load-$(date -u +%Y%m%d-%H%M%S).tar.gz"
    have=""
    for f in $FILES; do
        [ -e "$DATA/$f" ] && have="$have $f"
    done
    if [ -n "$have" ]; then
        say "keeping what is on this machine now"
        $SUDO tar -C "$DATA" -czf "$KEEP" $have
        echo "    $KEEP"
    fi

    RUNNING=0
    if systemctl is-active --quiet openwebrx 2>/dev/null; then
        RUNNING=1
        say "stopping the receiver"
        $SUDO systemctl stop openwebrx
    fi

    say "putting the settings in place"
    $SUDO tar -C "$DATA" -xzf "$FILE"
    for f in $FILES; do
        [ -e "$DATA/$f" ] || continue
        $SUDO chown openwebrx: "$DATA/$f" 2>/dev/null || true
        case "$f" in users.json) $SUDO chmod 600 "$DATA/$f" ;; esac
    done

    if [ "$RUNNING" = 1 ]; then
        say "starting it again"
        $SUDO systemctl start openwebrx
        sleep 2
        systemctl is-active --quiet openwebrx && echo "    it runs" || echo "    it did not start: journalctl -u openwebrx -n 40"
    fi
    echo
    echo "    The SDR this was set up for has to be plugged into this machine and have its"
    echo "    driver here, or the receiver starts and finds nothing: deploy/drivers.sh --check."
    echo "    What was here before: $KEEP"
    ;;

*)
    sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
    ;;
esac
