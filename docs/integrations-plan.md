# Bringing in what is normally installed separately: where it stands

This is the account of the work on decoders that are installed separately, and on trunked systems: what
has been built, what was found when it was tried on the air, and what comes next. What is measured says so. Dates are 2026-12-04.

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
- **Shown since: decoded calls.** The mode P25 Phase 2 (below) decodes the voice channels of the local
  P25 system through the running receiver: talkgroups and radio numbers on both time slots, and voice.
- **Not shown: a followed call**, on any system. See the next section for why.

## What was found on the air

With `devtools/band_survey.py` and the scripts in `devtools/lab/`, on the receiver this fork runs on.
Frequencies and system numbers are left out here on purpose; they say where the receiver is.

**The local P25 system is phase 2 (TDMA, 6000 symbols per second), and its control channel is not in
the band its voice channels are in.** A scanner database lists control channels in two bands 85 MHz
apart; the one in use was in the other band, out of reach of an SDR that receives 8 to 20 MHz at once.
So there is nothing to follow calls from. What can be done is to listen to a voice channel, and for
that a decoder has to be told the three numbers the voice is scrambled with (WACN, system ID, NAC),
which it would otherwise learn from the control channel.

- That is the mode **P25 Phase 2** (`dsdp25p2`): DSD-FME with `-f2 -X <numbers>`, the numbers taken
  from a new setting of the profile ("P25 system").
- **The change of phase per symbol, not an FM discriminator.** These signals are modulated in phase.
  Fed what an FM discriminator gives, DSD-FME misread about half of all bursts. Fed by how much the
  phase changed over the last symbol (`PhaseStep` in `owrx/dsdfme.py`), about a tenth, and with the
  gain of the SDR raised, 2 of 525. It costs under 2 % of a processor core, in Python.
- **Gain mattered.** At the gain the profile had, the signal was below one step of the HackRF's 8 bit
  converter. Raising the last amplifier by 12 dB is what took the misread bursts from a tenth to
  almost none. (Two recordings on two channels, so not a clean comparison.)
- One channel of the system transmits all the time and every burst on it comes out as a type DSD-FME
  does not know ("DUID ERR 10"). What it is, is open.

**The local DMR tier III system** has its control channel in the business band profile. DSD-FME locks
onto it at once but reports errors in most blocks. So does the receiver's own DMR decoder: it finds the
channel and loses it again several times a second. Gain makes no difference to that between a level of
0.003 and 0.04 of full scale, and too much of it (all three amplifiers high) overloads the SDR and
loses the signal altogether. That channel is received badly, whatever the cause; other DMR channels
decode on this receiver in its DMR mode. Following calls on DMR tier III would need a list of the
system's channels (`-C`), which is not wired up.

## Scanning, where calls cannot be followed

With the control channel out of reach, a listener had to pick a voice channel and wait for a call to
come to it. Now the profile can list the channels of the system ("Channels to scan"), and in the mode
P25 Phase 2 the receiver takes the listener to whichever of them has a call (`owrx/scanner.py`).

It does not step through the channels the way a scanner with one narrow receiver has to. All of them
are in what the SDR receives, so it looks at the spectrum ten times a second (`SpectrumWatch`), sees
where somebody transmits, and goes there at once. The rules are in `ChannelScanner`: stay with a call
that can be listened to; give a channel with a carrier four seconds for the decoder to find a call;
leave a channel alone, for longer every time, that has a carrier and nothing to listen to; look again
when a carrier appears anew; leave a listener alone who tunes to a frequency that is not listed.

- Shown by: 28 tests of the rules; and on the local system through the running receiver. It went to
  the channel that transmits all the time first, left it after four seconds without a call, was on
  another channel 0.2 s before that channel's call was decoded, and moved on when the call ended. On
  an active channel the spectrum shows 25 dB over the noise, on a free one 0, so there is no doubt
  about which is which. In a browser the tuning marker and the panel go along. The receiver's
  processor load stayed at 17 %.
- Not there yet: a way to hold a channel or lock one out from the page, picking calls by talkgroup,
  and the same for analog channels, where a carrier is all there is to go by.

## All channels at once

The scanner has one decoder and takes it to where a call is. While it is on one call it misses the
start of the next, and on a channel with a carrier it has to wait and see whether a call shows up. A
profile can now ask for a decoder on every channel it lists instead ("Decode all of these channels at
once"). Then no call is missed and nothing is guessed.

- `DsdFmeBank` (`csdr/chain/dsdfme.py`) runs one decoder per channel, each fed from all that the SDR
  receives. The listener's own chain, which would cut out a channel nobody listens to, is given
  nothing to do (`DspManager._feedChain`).
- `AudioMixer` (`owrx/mixer.py`) makes one stream of audio out of what the decoders put out, at the
  pace it was spoken. Two calls at the same time are both heard, on top of each other.
- The page shows a line per channel with who is talking on each time slot. The server sends the
  whole table whenever something changes and every five seconds, and the page shows what it is sent.
- Shown by: 308 tests; and on the local system through the running receiver, four decoders at once.
  Within a few seconds it had calls on two channels at the same time, three talkgroups and one
  encrypted call, all decoded, the audio mixed. In a browser the list shows them.
- **What it costs**, measured on the machine the receiver runs on (two cores; percent of one core):
  one listener at 10 MS/s 28 %; each further channel that is cut out of the full band 17 % at
  10 MS/s and 34 % at 20 MS/s, plus 3 % for its decoder. Four P25 decoders at 8 MS/s: 73 % for the
  receiver, 7 % for the decoders, the machine 43 % busy.
- Not there yet: muting or holding a channel from the page, a way to hear two calls apart (one stream
  per channel, mixed in the page), and channels that share a slice of the band, which is what makes
  many of them affordable (below).

## Next

1. **Channels that share a slice of the band, and FM channels with squelch.** Cutting each channel
   out of the full band is what costs. Shifting and decimating the band once to a narrow slice, and
   cutting the channels out of that, was measured (`devtools/lab/slice_cost.py`): 22 FM channels in
   two slices cost 63 % of a core, where 22 on their own would cost 374 %. That is all of a band of
   handheld radios at once. The receiver already has such slices for its background decoders
   (`owrx/source/resampler.py`).
2. **One stream of audio per channel to the page**, mixed there: mute, volume, left or right, hold.
3. **The other P25 modes on the change of phase.** P25 Trunk QPSK still feeds DSD-FME an FM
   discriminator. Phase 1 has 4800 symbols per second, phase 2 has 6000, and the step has to follow
   when a call is followed from one to the other.
4. **Channel lists and talkgroup names** per profile (`-C`, `-G`), which DMR tier III, NXDN and EDACS
   need to follow calls, and which give names to talkgroups everywhere.
5. The mode buttons: six more of them is a lot on a phone. Show the ones a profile is for?
6. Scanning from the page: hold, lock out, talkgroups, analog channels.
7. **Doing more in the SDR itself.** Some SDRs can filter and decimate before the samples reach the
   computer; the one this receiver uses has an FPGA in its receive path. Decimating there would mean
   fewer samples to carry and to process, and more resolution for weak signals than eight bits at
   the full rate give, which is what limited reception of the local P25 system. Not examined yet.
   Whatever comes of it belongs behind the SDR source, so that everything above stays the same for
   every device: what is here has to keep working with any SDR.
8. Then what was planned before: one decoder that stays on a control channel for everybody, with a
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
- 2 cores, 3.9 GB of memory. It is a virtual machine and can be given more of both if something
  needs it.
- The HackRF covers 8 to 20 MHz at once. For trunking that is the advantage this receiver has: the
  channels of a site are usually all inside what it already receives.

## Open, for the owner

1. Should the page plugins (`github.com/0xAF/openwebrxplus-plugins`) be part of this, or their own work?
2. `mbelib` on the receiver was built by hand without optimisation. `external/manage.py install
   --replace mbelib` would put the optimised build in its place.
