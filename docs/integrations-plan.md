# Bringing in what is normally installed separately: plan

This is the plan for the `integrations` branch. Nothing in it is built yet. It says where the receiver
stands, what could be added, how to bring it into this repository, and in what order. The parts that are
measured are marked as such; the rest is a proposal, and the questions at the end are for the owner.

## Where the receiver stands

Measured on the receiver this fork runs on (Debian 13, OpenWebRX+ packages 1.2.133, HackRF Pro),
2026-12-04, from its `/api/features`.

**Works today (37 features).** Among them: DMR, YSF, D-Star, NXDN and P25 phase 1 voice
(`digital_voice_digiham`), ADS-B, ACARS, VDL2, HFDL, UAT, DAB, HD Radio, RDS, packet/APRS/AIS, POCSAG and
other pagers, ISM sensors, LoRa, Meshtastic and MeshCore, radiosondes, WSJT-X modes, JS8, CW and RTTY
skimmers, selective calling, EAS.

The digital voice only works because two things were built by hand, from checkouts in the home directory
of that machine:

| What | Source | At | Installed as |
|---|---|---|---|
| mbelib | `github.com/lwvmobile/mbelib` | `34adf9f` | `/usr/local/lib/libmbe.so.1.3` |
| codecserver-softmbe | `github.com/knatterfunker/codecserver-softmbe` | `66397fc` | `libsoftmbe.so` among the codecserver drivers, plus a `[device:softmbe]` section in `/etc/codecserver/codecserver.conf` |

Packages do not ship these, because the voice codecs they implement are covered by patents in some
places. That is the pattern for everything below: the receiver already knows how to use a program, checks
whether it is there (`owrx/feature.py`), and somebody has to get it there.

**Does not work, and what it would take.**

| Feature | Needs | Where that comes from | How |
|---|---|---|---|
| DRM broadcasts | `dream` | OpenWebRX+ package repository (`dream` 2.2) | package, 1 MB |
| TETRA | `tetrarx` | OpenWebRX+ package repository (`dxlaprs-tetra`) | package |
| Weather satellites | `satdump` | Debian (`satdump` 1.2.2) | package, 22 MB plus dependencies |
| M17 voice | `m17-demod` | `github.com/mobilinkd/m17-cxx-demod` | build (not packaged for Debian 13) |
| MSK144 | `msk144decoder` | `github.com/alexander-sholohov/msk144decoder` | build (not packaged for Debian 13) |
| FreeDV | `freedv_rx` | `codec2` sources; the packages leave it out | build |
| FreeDV RADE | `webrx_rade_decode` | `github.com/peterbmarks/radae_decoder`, `tools/` | build |
| Speech to text | a Whisper server and its address in the settings | `github.com/ggml-org/whisper.cpp` | build and run as a service |

The rest of what is missing is support for SDR hardware that is not there.

**What it cannot do at all, with any of the above:**

- P25 phase 2 (TDMA), and P25 on simulcast systems that use LSM. The P25 decoder of digiham is a C4FM
  phase 1 decoder. One of the profiles of this receiver is for a simulcast system.
- Trunking: following a conversation from the control channel to the voice channel it is given.
- DMR tier III, NXDN trunking, EDACS, ProVoice, dPMR.

## What limits the choices

Measured on the same machine:

- **Disk: 2.8 GB, 147 MB free.** Nothing gets built there as it is. GNU Radio alone would be 493 new
  packages. Either the disk grows, or things are built elsewhere and copied over.
- 2 cores, 3.9 GB of memory. Enough for decoders; a speech model would have to be a small one.
- `pkg-config` is missing; `gcc`, `g++`, `cmake`, `make`, `git` are there.
- The HackRF covers 10 to 20 MHz at once. For trunking that is the one big advantage this receiver has:
  the control channel and the voice channels of a site are usually all inside what it already receives,
  so following a call means moving a demodulator, not retuning a radio.

## How to bring things in

The receiver and its checks stay as they are. What gets added is a way to get the programs there that
is written down, repeatable, and says what it did.

**`external/`** holds one git submodule per program that has to be built, pinned to a commit that is
known to work, starting with the two that are on the receiver already, at the commits they were built
from. Submodules, not copies: the code stays where its authors keep it, this repository says which
version, and whoever builds it decides to do so.

**`external/manifest`** has one entry per program, built or packaged:

- name, and the feature of the receiver that it is for
- where it comes from: a submodule, or the name of a package
- what it needs to build (packages), and how (cmake, make, a few commands)
- what gets installed where
- how to tell that it works: the same command the receiver uses in `owrx/feature.py`
- what to be aware of (patents, size, configuration to add, as for the codecserver)

**`scripts/external`** reads the manifest:

    scripts/external list                # each program: there or not, feature available or not
    scripts/external install m17-demod   # packages it needs, build, install, check
    scripts/external install --all
    scripts/external package m17-demod   # build into a tarball instead, to be unpacked on the receiver

`package` is for the small disk: build in a container that matches the receiver (Debian 13), copy the
result. The dev machine has Docker; it was not running when this was written. `install` is for a
receiver that has room.

It never has to be run for the receiver to work. A receiver without it is what it is today.

**Checked by:** `scripts/external list` on the receiver before and after, and the receiver's own
`/features` page. The first thing to do with it is to rebuild what is already there (mbelib and
codecserver-softmbe) and compare with what is installed: no change in function, and proof that the
mechanism works.

## Trunking

What it takes: decode the control channel of a site all the time, and when it gives a voice channel to
a talkgroup that is wanted, have a demodulator on that channel within a fraction of a second.

The programs that can do it:

| Program | Does | Needs | Fits here? |
|---|---|---|---|
| DSD-FME (`github.com/lwvmobile/dsd-fme`) | P25 1 and 2, DMR including tier III, NXDN, EDACS, ProVoice, YSF, D-Star, dPMR, M17. Trunking by itself: it takes FM audio in, and tunes whatever feeds it over a rigctl connection (`-T -U <port>`). | mbelib (there already), a few small libraries | Yes. Small, and made to sit behind another receiver. |
| OP25, boatbod fork | P25 1 and 2 trunking, the best with simulcast | GNU Radio | Not on this disk. |
| trunk-recorder | P25 and SmartNet trunking, records every call at once | GNU Radio | Not on this disk. A recorder more than a receiver. |
| SDRTrunk | nearly everything | Java, its own drivers for the radio | No. It wants the radio to itself. |

**Proposal: DSD-FME, in three steps.**

1. **As a demodulator.** A new chain next to the existing ones (`csdr/chain/`, `csdr/module/`: about
   twenty external programs are run this way already). FM audio in, decoded voice out. That alone adds
   P25 phase 2, the simulcast demodulator (`-mq`), DMR tier III, EDACS and the others as modes to
   listen to on a single channel.
2. **Following.** DSD-FME tunes by rigctl. The chain opens a small rigctl endpoint for it, and turns
   "tune to this frequency" into moving that listener's demodulator within what the SDR receives. The
   page shows where it went. This is trunking for one listener, the way a scanner does it: while it is
   on a voice channel, it does not see the control channel.
3. **A site monitor.** One decoder that stays on the control channel for everybody, a panel on the page
   that shows which talkgroups are talking, and listeners that pick what to follow. This is the part
   that needs real code of our own, and it is where the wide SDR pays off: nobody misses a call because
   somebody else is listening to another one.

**To find out before step 1, by building it:** whether DSD-FME reads audio from standard input and
writes to standard output (I believe so, and could not confirm it from its documentation), or needs to
be fed over TCP or UDP, which it does support; and what it reports about a call (talkgroup, radio id,
encryption) in a form that can be read by a program. Its trunking over rigctl is documented, with SDR++
as the other end.

What it will not do: encrypted calls stay encrypted.

Channel maps and talkgroup names come from files (`-C`, `-G`). P25 mostly announces its own channels;
DMR, NXDN and EDACS need the map.

## Other things worth having

- **Speech to text** for what is received. The receiver has the feature; it needs a Whisper server.
  With trunking, that would turn calls into text one can search. Needs a small model on this machine.
- **Positions on the map** from what digital voice systems carry along (LRRP), which DSD-FME decodes.
- **Page plugins.** The page can load plugins (`htdocs/plugins/`, `htdocs/lib/Plugins.js`), and there is
  a collection of them at `github.com/0xAF/openwebrxplus-plugins`. One of them jumps to frequencies
  outside of the current profile, which is close to another goal of this fork. They could be a
  submodule, too, with a default set switched on.
- **Recording** of what a followed talkgroup says, per call.

## Order

| Step | What | Proves |
|---|---|---|
| 0 | Room to work: grow the disk, or build in a container | |
| 1 | `external/`, manifest and script; rebuild mbelib and codecserver-softmbe with them | the mechanism, without changing what works |
| 2 | Packages: `dream`, `dxlaprs-tetra`, `satdump` if there is room | the script handles packages |
| 3 | Small builds: `m17-demod`, `msk144decoder`, `freedv_rx` | builds from submodules |
| 4 | DSD-FME as a demodulator | new modes, P25 phase 2 and simulcast |
| 5 | Following, over rigctl | trunking for one listener |
| 6 | Site monitor and panel; speech to text | trunking for everybody |

## For the owner to decide

1. Can the disk of the receiver grow? If not, things are built in a container on the dev machine, which
   needs Docker running there.
2. Which systems matter? If it is the county's P25, steps 4 to 6 come before 2 and 3.
3. Should the page plugins be part of this, or their own piece of work?
4. Are submodules for mbelib and codecserver-softmbe acceptable in a repository that is public? They
   are public repositories already; this one would only point at them.
