#!/bin/bash
# Copies the page files (htdocs) of the working tree into the checkout the receiver runs from, for a
# look at work in progress. The server reads these files from disk for every request, so this takes
# effect without a restart. Changes to the python code are not copied; they need a proper deployment.
#
# The checkout on the receiver has uncommitted changes after this. Deploying a commit puts it right:
#   git checkout -f <branch>
#
# Usage: OWRX_VM=user@host OWRX_VM_PATH=/where/the/receiver/runs/from [OWRX_VM_KEY=~/.ssh/key] devtools/vm-push-wip.sh
: "${OWRX_VM:?set OWRX_VM to user@host of the machine the receiver runs on}"
: "${OWRX_VM_PATH:?set OWRX_VM_PATH to the checkout the receiver runs from, on that machine}"
DEST="$OWRX_VM_PATH"

cd "$(dirname "$0")/.." || exit 1
FILES=$(git status --short htdocs | awk '{print $2}')
if [ -z "$FILES" ]; then
    echo "no page files have changed"
    exit 0
fi
tar -cf - $FILES | ssh ${OWRX_VM_KEY:+-i $OWRX_VM_KEY -o IdentitiesOnly=yes} -o BatchMode=yes -o ConnectTimeout=8 "$OWRX_VM" \
    "tar -xf - -C '$DEST' && echo 'copied:' && echo '$FILES'"
