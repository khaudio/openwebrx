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
- **Squelch** for the analog channels as before: found, not set (`owrx/squelch.py`), among the
  analog channels of the bank whatever their mode.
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

## A mixer for the channels: looked into, not built

The question was what it would take to give the listener control over each channel of a bank, in a
panel of its own, and whether that means a stream of audio per channel.

It does not have to. Where the mix is made and where it is controlled are two questions.

What there is now, per listener: channel, squelch, FM demodulator, a gain control that levels each
channel by itself, then the mixer (`owrx/mixer.py`), which adds up whoever is talking and cuts off
what goes over full scale, then one stream to the page. Every listener has a bank and a mixer of
their own already, so one listener's mix is nobody else's.

**The mix stays on the receiver, the page controls it.** The page gets a panel with a row per channel
and sends what is set there; the mixer applies it as it adds up. One stream, as now.

- Level, mute and solo are a multiplication in a loop that runs anyway. Solo is "hold" by another name.
- Priority: a channel that is marked takes the others down by so many dB while somebody is on it.
- Meters: the receiver knows the level of each channel before the mix and can send it along with the
  list of channels, a few bytes ten times a second.
- Left and right need a stream with two channels. The page plays one only for wide audio (48 kHz,
  as for broadcast FM); the narrow path that the banks use would have to learn it. Twice the audio
  (96 instead of 48 kbit/s), and still one stream. Worth it: two voices that come from different
  sides can be told apart where two from the same place cannot, which is what the mix lacks most.
- What a control does is heard when the audio that is already on its way has been played: the page
  keeps up to a second of it, and without a secure context it plays in blocks of 0.1 to 0.3 s. So
  a quarter of a second at best, and to be measured. Fine for setting up a mix and for muting,
  not for riding a fader.
- The sum should go through a limiter. Two channels at full level are cut off as it is.

**A stream per channel, mixed in the page.** Not more connections: the frames of every channel would
go down the one WebSocket, marked with their channel, and only channels with somebody on them send
anything (48 kbit/s each). The browser then has what a mixer is made of: gain, pan, filters, a
compressor, a meter per channel, all acting at once, and each channel could be recorded by itself.

What it costs is on the page. Its audio is built around one stream: one decoder, one buffer, one
clock. Each stream would need its own, and each buffer can run dry by itself. Without a secure
context there is no audio thread in the page at all (see `CLAUDE.md`), and that is how this receiver
is reached, also by the phones on which audio was hardest to keep going. And the receiver would have
to keep the mix of its own as well, for pages that do not take streams.

**Suggested:** the first. It does what a mix for listening needs with nothing new between receiver
and page but a few numbers, and the panel is the same either way: what it sets is data (per channel:
level, mute, solo, side, priority), kept by the page per profile. If acting at once turns out to
matter, streams can be put underneath the same panel later. In this order:

1. A panel with a row per channel: meter, mute, solo, level. Rows, not strips side by side: thirty
   channels have to fit a phone. A limiter on the sum.
2. Priority.
3. Left and right.
4. One at a time: a transmission that starts while another is heard waits and is played after it,
   and the pauses in between are skipped to catch up. Nothing is lost and nothing lies on top of
   anything, which no mixer can do and a receiver can.
5. What belongs before the mix in any case: a high-pass for the tone under the voice, tone squelch.

The same mixer serves the bank of digital decoders. Open, for somebody who mixes for a living:
whether the gain control in front of the fader should be something one can switch off per channel,
and whether a mix belongs to the listener only or a profile should be able to bring one.

## Next

1. **An automatic mode**, as above.
2. A mixer for the channels of a bank, as above, is not next: the owner has set it aside for now.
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
