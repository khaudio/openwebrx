# Bringing in what is normally installed separately: where it stands

This is the working document of the `integrations` branch: what has been built, what was found when it
was tried on the air, and what comes next. What is measured says so. Dates are 2026-12-04.

## Built, and shown to work

**A way to get programs the receiver does not ship** (`external/`, see its `README.md`). A manifest with
one entry per program, a git submodule for each that is built, pinned to the commit to build, and
`external/manage.py`, which installs packages, builds, installs, checks with the receiver's own check,
and removes again. It can build in a container and pack the result, for a receiver without room.

- Shown by: building the two things that had been built by hand on the receiver (mbelib,
  codecserver-softmbe) in a Debian 13 container. The codec server driver came out the same file, byte
  for byte. mbelib did not: the one on the receiver was built without optimisation. It was left alone.
- DSD-FME was built that way, installed on the receiver with `install --from`, upgraded once, and is
  listed by the receiver as available.

**DSD-FME as a demodulator that follows calls** (`owrx/dsdfme.py`, `csdr/module/dsdfme.py`,
`csdr/chain/dsdfme.py`). Five modes: P25 Trunk, P25 Trunk QPSK, DMR Trunk, NXDN48 Trunk, NXDN96 Trunk.

- DSD-FME follows a call by telling the receiver that feeds it to retune, over a network connection in
  the protocol of hamlib's rigctld. The receiver is the other end of that connection
  (`RigControlEndpoint`), and "retune" moves the listener's demodulator within what the SDR receives
  (`DspManager.tune`). The page is told (`tuned`) and moves its marker.
- Who is talking comes from one line DSD-FME is patched to print (`external/patches/dsd-fme`), which
  has the same form for every kind of system. A panel on the page shows it.
- Shown by: 220 tests on the receiver's machine; and on the air, through the running receiver, with
  `devtools/ws_trunk_probe.py`: on a DMR control channel the mode reports "DMR" within a fraction of a
  second and holds it, and the decoder is gone when the listener leaves.
- Seen once: when a page vanished without closing its connection, the decoder's process had ended but
  stayed in the process list, using nothing, until the receiver started its next child process.
- **Not shown: a decoded call, on any system, and a followed call.** See the next section.

## What was found on the air

With `devtools/band_survey.py` and the scripts in `devtools/lab/`, on the receiver this fork runs on:

**700 MHz profile.** Three signals in twenty seconds, each as wide as a P25 channel. Nothing on the
frequency the profile starts on.
All three are P25 phase 2 (TDMA, 6000 symbols per second): DSD-FME finds their frames when told to
expect phase 2 (`-f2`) and does not when left to look for a phase 1 control channel (`-ft`, which is
what the P25 Trunk modes use).

- One of them carried voice. Fed with what an FM discriminator gives, DSD-FME misread about half of the
  bursts. Fed with the change of phase over one symbol instead (`devtools/lab/phase_demod.py`), it found
  three times as many bursts and misread about a tenth. This is the difference between an FM receiver
  and one made for this modulation, and it is large.
- Even then there is no voice: phase 2 voice is scrambled with three numbers of the system (WACN,
  system ID, NAC), which a decoder learns from the control channel, or is given (`-X`).
- Another transmits all the time, which is what a control channel does, but every burst on it comes
  out as a type DSD-FME does not know ("DUID ERR 10"). Whether that is a control channel in TDMA, which
  DSD-FME only partly supports, or something else, is open.

**Business band profile.** Eighty signals. One is the control channel of a DMR tier III system.
Another sends a DMR burst every two seconds.

- DSD-FME locks onto the control channel at once, and reads its system messages now and then, but
  reports errors in most blocks. The signal as received is not clean: measured with
  `devtools/lab/fsk_eye.py`, the spread around the four levels of the modulation is a third of the
  distance between them, where errors begin at half. Filter width, level and DSD-FME's own filter
  options changed little.
- Following calls on DMR tier III needs a list of the system's channels (`-C`), which is not wired up.

**So the limit right now is reception more than software**, and it has not been separated into its
parts: the signal at the antenna, the gain settings of the HackRF (which has 8 bits, and receives 8 to
20 MHz at once with the gain of the profile), and how the channel is prepared for the decoder.

## Next

1. **Find out what limits reception.** Compare gain settings by the measured cleanliness of a known
   signal (the DMR control channel is always there). This needs gain to be changeable while listening,
   which is its own piece of work (the "gain control" plan). The connector's control port is not a way
   to do it: it serves the receiver and nobody else.
2. **Feed DSD-FME the change of phase per symbol** for the QPSK mode, in place of the FM discriminator.
   There is no block for it in the DSP library the receiver uses; it is a few lines of C as a filter
   between the two, or a change in DSD-FME. The symbol rate differs between phase 1 (4800) and phase 2
   (6000).
3. **P25 phase 2 without a phase 1 control channel:** a mode that expects phase 2 (`-f2`), with the
   system's numbers given in the profile, and a look at what the channel that transmits all the time is.
4. **Channel lists and talkgroup names** per profile (`-C`, `-G`), which DMR tier III, NXDN and EDACS
   need to follow calls, and which give names to talkgroups everywhere.
5. Then what was planned before: one decoder that stays on the control channel for everybody, with a
   panel of who is talking, and listeners that pick what to follow.

## The other programs

| Feature | Needs | How | State |
|---|---|---|---|
| TETRA | `tetrarx` | package `dxlaprs-tetra`, from the OpenWebRX+ repository | not done |
| Weather satellites | `satdump` | package from Debian, 94 MB installed | not done: the receiver has 145 MB free |
| DRM broadcasts | `dream` | package from the OpenWebRX+ repository | cannot be installed on Debian 13 as it is: it depends on `libfdk-aac2t64`, which is in Debian's non-free section |
| M17 voice | `m17-demod` | build: `github.com/mobilinkd/m17-cxx-demod` | not done |
| MSK144 | `msk144decoder` | build: `github.com/alexander-sholohov/msk144decoder` | not done |
| FreeDV | `freedv_rx` | build, from the `codec2` sources | not done |
| FreeDV RADE | `webrx_rade_decode` | build: `github.com/peterbmarks/radae_decoder` | not done |
| Speech to text | a Whisper server | build and run as a service: `github.com/ggml-org/whisper.cpp` | not done |

Each is an entry in `external/manifest.toml` away; the ones that are built also a submodule.

## What limits the choices

- The receiver's disk is 3 GB, all of it in use but 145 MB, and cannot be grown from inside. Nothing is
  built there. GNU Radio, which OP25 and trunk-recorder need, would be 493 packages.
- 2 cores, 3.9 GB of memory.
- The HackRF covers 8 to 20 MHz at once. For trunking that is the advantage this receiver has: the
  channels of a site are usually all inside what it already receives.

## Open, for the owner

1. What are the control channels and the system numbers (WACN, system ID, NAC) of the P25 system? A
   scanner database has them. With those, phase 2 voice can be tried on a voice channel directly.
2. Does DMR voice decode on this receiver today, in the existing DMR mode? If it does, on a channel
   where DSD-FME reports errors, the way the signal is prepared for DSD-FME is at fault. If it does not,
   reception is.
3. Should the page plugins (`github.com/0xAF/openwebrxplus-plugins`) be part of this, or their own work?
