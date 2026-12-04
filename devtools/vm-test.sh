#!/bin/bash
# Runs the tests on the machine the receiver runs on, where the csdr bindings are installed, against
# the working tree of this checkout. It does not touch the deployed checkout or the running service.
#
# Usage: OWRX_VM=user@host [OWRX_VM_KEY=~/.ssh/key] devtools/vm-test.sh [unittest arguments]
#
# Without arguments, all tests are run.
: "${OWRX_VM:?set OWRX_VM to user@host of the machine the receiver runs on}"
SSH="ssh ${OWRX_VM_KEY:+-i $OWRX_VM_KEY -o IdentitiesOnly=yes} -o BatchMode=yes -o ConnectTimeout=8 $OWRX_VM"

cd "$(dirname "$0")/.." || exit 1
tar --exclude='__pycache__' --exclude='*.pyc' --exclude='htdocs/gfx' --exclude='htdocs/fonts' -cf - \
        owrx csdr test htdocs openwebrx.py \
        .gitmodules external/manage.py external/manifest.toml external/Dockerfile external/patches \
    | $SSH 'rm -rf /tmp/owrx_wip && mkdir -p /tmp/owrx_wip && tar -xf - -C /tmp/owrx_wip' || exit 1

if [ $# -eq 0 ]; then
    $SSH 'cd /tmp/owrx_wip && python3 -m unittest discover -s test -t . 2>&1 | tail -25; rm -rf /tmp/owrx_wip'
else
    $SSH "cd /tmp/owrx_wip && python3 -m unittest $* 2>&1 | tail -40; rm -rf /tmp/owrx_wip"
fi
