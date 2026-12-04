# Programs the receiver can use but does not ship

The receiver knows how to use a number of decoders that are not part of it. It checks whether each is
there and offers the modes that go with it (`owrx/feature.py`, and the "Features" page of a running
receiver). Some of them come as packages. Some have to be built, because nobody packages them for the
system at hand, or because of the patents on what they decode.

This directory is how they get there, written down so that it can be done again:

- **`manifest.toml`** has one entry per program: what it is for, where it comes from, what it needs,
  how it is built, and how to tell that it works.
- **The submodules** here are the sources of those that are built. Which commit a submodule is at is
  the version that gets built. They do not need to be checked out to build.
- **`manage.py`** reads the manifest and does the work.

None of this is needed to run the receiver. A receiver without it does what it did before.

## Using it

    external/manage.py list

shows each program, whether it is there, and whether the receiver offers the features it is for.

On a machine with room to build (a few hundred megabytes for compilers and headers):

    external/manage.py install m17-demod

installs the packages it needs, builds it, installs it, and checks it.

On a machine without that room, build somewhere else and bring the result over. With Docker, on any
machine, for the system the receiver runs:

    external/manage.py package --docker -o dist m17-demod        # Debian 13, or: --docker IMAGE
    scp dist/*.tar.gz receiver:/tmp/dist/
    external/manage.py install --from /tmp/dist m17-demod        # on the receiver

An archive is named for the program, the commit it was built from, the system and the processor, and
`install --from` only takes the one that fits. The container has to be of the same system and processor
as the receiver.

    external/manage.py remove m17-demod

removes what `install` put there, and nothing else.

A running receiver looks for programs when it starts, and keeps what it found for two hours. Restart
it after installing.

## What it will and will not do

- It uses `sudo` for what needs it: packages, unpacking, and the commands under `after_install`.
- It never installs over something it did not install itself, unless told to with `--replace`.
- It keeps 60 MB of the disk free and refuses what would take more, unless told to with `--force`.
  A receiver whose disk is full stops working.
- It builds from a clean copy of the commit the submodule is pinned to, not from the files in the
  submodule's directory. Changes made there are not built. To build another version, check that
  commit out in the submodule and `git add` it.
- What it has installed is written down in `/var/lib/openwebrx-external/`, one file per program.

## Adding a program

1. `git submodule add <url> external/<name>`, and check out the commit to build.
2. Add an entry to `manifest.toml`. The comment at its top says what each line means. `check` should
   be the command the receiver itself uses to decide whether the feature is available.
3. `external/manage.py package --docker -o /tmp/dist <name>` until it builds, then install it on a
   receiver and see that `list` reports the feature.
4. `python3 -m unittest test.test_external` holds the manifest to its rules.

A program that comes as a package only needs an entry with `packages` and `check`.

## Changing a source

A change this repository makes to a program goes into `patches/<name>/` as a patch file, made with
`git diff` in a checkout of the pinned commit. Patches are applied in order of their names, before
the build, and a build with patches is named for them as well as for the commit. Keep them few and
small: each one has to be looked at again when the submodule moves to a newer commit.
