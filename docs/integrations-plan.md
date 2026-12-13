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
- **Shown since: a followed call.** On a simulcast P25 phase 2 system, in the band where its control
  channel is on the air: the mode P25 Trunk QPSK reads the control channel, the decoder takes the
  listener to the voice channel of a call within a second of it starting, the call is decoded with
  talkgroup and radio numbers on both time slots and heard, and the listener is back on the control
  channel when it ends. Four calls in two minutes, through the running receiver, with
  `devtools/ws_trunk_probe.py`. What this needed was not a change to the code but a band in which
  both kinds of channel lie: see the next section.

## What was found on the air

With `devtools/band_survey.py` and the scripts in `devtools/lab/`, on the receiver this fork runs on.
Frequencies and system numbers are left out here on purpose; they say where the receiver is.

**The local P25 system is phase 2 (TDMA, 6000 symbols per second), and has channels in two bands
85 MHz apart.** A scanner database lists control channels in both. In the upper band, where the work
started, none of the listed control channels was on the air, and an SDR that receives 8 to 20 MHz at
once cannot reach into the other band: there was nothing to follow calls from. In the lower band the
control channel in use is there, and the strongest signal in it, with the voice channels of three
sites of the same system within 10 MHz of it. That is the band to put a profile on, and where calls
are followed. **What the database lists is not what is in use; a survey of the band says which
control channel is.**

Where a control channel cannot be reached, what can be done is to listen to a voice channel, and for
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

Where no control channel can be reached, a listener had to pick a voice channel and wait for a call
to come to it. Now the profile can list the channels of the system ("Channels to scan"), and in the mode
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
profile could ask for a decoder on every channel it lists instead. Then no call is missed and nothing
is guessed. (That switch is gone: the channels of a system go into a zone now, see "Zones" below.
What is said here about the decoders, the mixing and the cost still holds.)

- The bank (`csdr/chain/bank.py`) runs one decoder per channel, each fed from all that the SDR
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
- Not there yet: muting or holding a channel from the page, and a way to hear two calls apart (one
  stream per channel, mixed in the page).

## Channels that share a slice of the band

Cutting a channel out of the band costs the same however narrow the channel is: the whole band is
moved in frequency and filtered at its full rate. So channels that are close to each other are now
cut out of a slice that they share: the band is moved and filtered once, to a slice with a fraction
of the samples per second, and each channel is cut out of that for a fraction of the cost.

- `owrx/slices.py` decides which channels share a slice. It finds the cheapest way to split a list
  of channels into slices, with a filter for each slice that is as cheap as the room around its
  channels allows: a filter with a wide transition is short, and leaves less of the slice usable.
- What the stages cost was measured on the machine the receiver runs on
  (`devtools/lab/stage_cost.py`), at 8 MS/s, in percent of one core: moving in frequency 3.4;
  filtering with a transition of 0.15 of the output rate 11.7, with 0.3 of it 6.7, with 0.5 of it
  4.8. Only the proportions are used.
- The bank (`csdr/chain/bank.py`) plans the
  slices, cuts the channels out of them, mixes what they put out and tells the page.
- Shown by: 14 tests of the planning; the bank's tests, which send a band with a tone on one channel
  through a slice and get the tone out; and the P25 bank on the local system, which decodes as
  before with four channels in two slices. Its receiver went from 73 % of a core to 49 %.

## Zones

What is listened to at once was a line of text in a profile, all of it in one mode. It is now what
two-way radios call zones: lists of channels that the receiver keeps, each channel with the mode
it is listened to in, switched on and off from the receiver page. The mode is called Zones, and it
took the place of FM Channels and of the profile's switch for a decoder on every channel.

- **What a zone is** (`owrx/zones.py`). A name, channels (name, frequency, mode, and a tone and a
  comment that are kept and not used yet), whether it is on for a listener who has not chosen, and
  for P25 phase 2 the numbers of the system. A channel can be in several zones; a zone has a
  frequency once, because how strong a signal is cannot tell two modes on it apart. Zones are kept
  in `zones.json` next to the settings, and belong to no profile: wherever the receiver is, the
  channels that are there are the ones that are heard. That is what makes them survive a receiver
  that is no longer tuned by profile.
- **Modes.** FM and AM by the receiver's own demodulators; P25, P25 QPSK, P25 Phase 2, DMR, NXDN48
  and NXDN96 by a decoder of DSD-FME per channel. The names are of their own, not the receiver's
  modulations: what decodes a mode may change.
- **The bank** (`ZoneBank` in `csdr/chain/bank.py`) is one for all of them. What a channel is cut
  down to, how wide it is, whether it is closed while nobody is on it and what turns it into audio
  are a matter of its mode (`Kind`). Channels that are cut down to the same share their slices;
  where analog and digital channels are mixed, the voice of a decoder is brought from 8000 to 12000
  samples per second. A bank of decoders only runs at 8000 and converts nothing.
- **How much at once.** Counted by what a channel costs, not by channels: an analog channel is one,
  a digital one six, and 48 is the most. What is left out is said on the page. Of the zones that are
  switched on, the first has a frequency that two of them want.
- **Squelch** for the analog channels is found, not set, among the analog channels of the bank
  whatever their mode: see "Picking channels, and a mixer" below for how, and for what a listener
  can do about what they hear.
- **The receiver page** (`htdocs/lib/Zones.js`) shows the zones that have channels where the receiver
  is, with how many; a touch switches one on or off; the choice is kept by the browser and holds on
  every band. Below them a line per channel: filled while somebody is on it, with the level for an
  analog channel and who is calling whom for a digital one, and afterwards when it was last heard.
- **Making zones** (settings, "Zones"; `owrx/controllers/settings/zones.py`,
  `htdocs/lib/settings/ZoneEditor.js`). Zones on the left, the channels of one on the right as a
  table that is written into: every cell a field, an empty line at the end to go on in, in the mode
  of the line before. Import from a file or from what is pasted, read by the names of its columns
  (CHIRP, RadioReference, others) or as a list the way people type one; what was found is shown
  before it is added, with every line that was left out and why. Nothing is stored until Save is
  pressed. Zones can be written out as a table that is read back.
- Shown by: 393 tests; `devtools/zones_check.js`, which goes through the page in a real browser
  (35 checks); and on the air. Weather radio in FM, one station open, the others closed. The handheld
  radio bands, 30 channels of two zones that share 22 of them. A P25 phase 2 site, four decoders that
  find its signals. The airband in AM, 48 channels at 14 MS/s: approach and center controllers
  heard as they spoke.
- Found on the way: with 48 channels on a busy machine, the burst of noise a channel lets through as
  it starts came later than the silence that was to cover it; the silence is counted per channel
  now. And a mode that had never met the page's noise reduction (see `CLAUDE.md`).
- Not there yet: adding a channel to a zone from the receiver page; zones from the bookmarks; a tone
  or code that a channel has to carry to be heard (CTCSS, DCS; they are kept with the channel
  already); the digital modes the receiver decodes without DSD-FME (D-STAR, YSF) as channels of a
  zone; and telling apart what is on a frequency that two zones want in different modes.

## An automatic mode: looked into, not built

The question was what it would take for the receiver to work out by itself what to listen to.
There are three things it could work out, and they build on each other.

1. **Which channels there are.** The receiver ships with 544 bookmarks, each with a name, a frequency
   and a modulation, and loads those of its region: thirty for the handheld radio bands (the same
   thirty that were typed into a profile by hand here), 131 between 160 and 164 MHz (railways,
   marine, weather radio). A bank could take the bookmarks inside the band as its list where a
   profile gives none. That is little work on top of what is here. It ends where there are more
   bookmarks in a band than a bank can carry: every channel of a bank costs something whether
   anybody is on it or not.
2. **Which of them, or what else, is on the air.** The receiver sees the whole band in its spectrum
   ten times a second (`SpectrumWatch`). A channel would get a demodulator when somebody appears on
   it and lose it when they have gone, so that only what is on the air costs anything: about 15 %
   of a core each at 8 to 10 MS/s. The first quarter of a second of a transmission would be lost,
   as with any scanner. What makes this more than a detail is what a band is full of: a look at 450
   to 470 MHz at night found more than seventy carriers over the noise within twenty seconds, most
   of them data and control channels that never stop. It needs rules for those (leave alone what
   never stops or is over in a moment, prefer what is bookmarked, a limit to how many at once) and
   a way to lock a frequency out from the page.
3. **What kind of signal it is.** DSD-FME recognises P25 phase 1, DMR, D-STAR, YSF and X2-TDMA by
   itself (`-fa`); NXDN, M17 and P25 phase 2 it has to be told. A demodulator could run FM and
   DSD-FME side by side and take whichever makes sense of the signal; the fifth of a second that
   the mixer holds back anyway is enough to decide before anything is heard. AM or FM follows from
   the band.

Suggested order: 1, then 2 with its rules, then 3. Each is useful without the next.

## Picking channels, and a mixer

Zones were heard whole or not at all, every channel as loud as it came, and the sum was cut off at
full scale. What a listener can do about that now is theirs alone: every listener has a bank and a
mixer of their own on the receiver, and what they set is kept by their browser and sent along with
the zones they have switched on (`owrx.zones.parseMix`). The mix is still made on the receiver and
still comes as one stream; what is set is heard when the audio that is on its way has been played.

- **Picking.** A touch on a channel picks it, and its zone is heard on what is picked only. A long
  touch, or the other button of a mouse, mutes a channel. The heading of a zone says how many are
  picked and muted and has an "All" while there is something to undo. Picks are remembered, mutes
  are forgotten with the page, as the scanners do it: a mute that is forgotten about is traffic
  that is missed.
- An analog channel that is not heard still runs, so that the list shows when somebody is on it:
  the zones are a look at the band as well as something to listen to. A digital channel that is
  not picked has no decoder. That is what makes a system of many channels affordable when two of
  them are wanted.
- **The gate.** What opens a channel is a gate that is keyed by how much there is on the channel,
  not by its audio (an FM channel that is open with nobody on it is noise at full level, louder
  than anybody speaks, so "all open" is not something to mix). Its threshold is so many dB over
  the noise, which the listener sets: with the squelch slider, which means that in this mode, or
  at the mixer. Where few channels can be heard less is asked by itself. A channel has a share of
  its own on top, can be held open, and all of them can stay open for a while after what was on
  them has gone.
- **The noise** is what the quietest channel is at right now, and what a channel always has more
  of than that, up to 3 dB, is that channel's own (`owrx/squelch.py`). It was what half of the
  channels are below, which failed where most channels of a bank carry something: with four of
  seven weather channels on the air only the strongest was heard, and more of them once a zone of
  idle channels was switched on as well. That was found by the owner, by ear.
- **The sum** (`owrx/mixer.py`). A channel has a level. The sum is turned down by 3 dB for every
  doubling of the channels that are talking at the moment, as a mixer for many microphones does
  it: by how many talk, not by how many could. A limiter keeps it below a ceiling; it holds 20 ms
  back to see what is coming and lets go over half a second. Both can be switched off.
- **The mixer** (`htdocs/lib/Mixer.js`) is behind a button at the top that is there while the mode
  is Zones. For all of it: what goes out and how far the limiter has it down, the threshold and
  the hold of the gate, the limiter, turning down. For each channel of each zone, in sections that
  fold: its level, a meter of how far it stands out of its noise against where it opens and of how
  loud it is in the mix, and behind a button its share of the squelch, holding it open, and going
  back to what its zone gives it. The receiver says what the meters show five times a second while
  the mixer is open, and the page shows it when what it is of is heard.
- **Where a channel starts** is in its zone: a level and a share of the squelch can be written
  into the zone, on the page where zones are made, for what a channel always needs.
- Shown by: 420 tests; `devtools/zones_check.js`; and in a browser on the air, on weather radio:
  five stations open at once where one was, a channel picked and the others stepping back, one
  muted and heard again, the threshold raised until only the strongest was left, a level taken
  down by 12 dB and its meter with it, a channel held open on noise.
- Not there yet: left and right (it takes a stream of two channels); playing what overlaps one
  after the other; a tone or code that a channel has to carry; a noise reference that does not
  need one channel to be free (all channels of a bank busy at once is taken for the weakest of them
  being the noise).

## Next

1. **An automatic mode**, as above.
2. Left and right for the channels of a zone, and playing what overlaps one after the other.
3. **The other P25 modes on the change of phase.** P25 Trunk QPSK still feeds DSD-FME an FM
   discriminator. Phase 1 has 4800 symbols per second, phase 2 has 6000, and the step has to follow
   when a call is followed from one to the other.
4. **Channel lists and talkgroup names** per profile (`-C`, `-G`), which DMR tier III, NXDN and EDACS
   need to follow calls, and which give names to talkgroups everywhere.
5. Scanning from the page: hold, lock out, talkgroups, analog channels.
6. **Doing more in the SDR itself.** Some SDRs can filter and decimate before the samples reach the
   computer; the one this receiver uses has an FPGA in its receive path. Decimating there would mean
   fewer samples to carry and to process, and more resolution for weak signals than eight bits at
   the full rate give, which is what limited reception of the local P25 system. Not examined yet.
   Whatever comes of it belongs behind the SDR source, so that everything above stays the same for
   every device: what is here has to keep working with any SDR.
7. Then what was planned before: one decoder that stays on a control channel for everybody, with a
   panel of who is talking, and listeners that pick what to follow.
8. **MeshCore.** The owner wants more of it than the mode that is there, which comes from upstream.
   On a branch of its own, after this one. What it is to do has not been said yet.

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
