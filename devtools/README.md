# Tools for working on this fork

None of this is needed to run a receiver. These are the tools that the changes in this fork were found,
tested and verified with. They talk to a receiver from the outside, or run the code of the receiver page
outside of a browser. See `CLAUDE.md` in the root of the repository for what they were used for.

## Talking to a running receiver

All of these take the host and port of a receiver. They behave like a listener, never change profile or
frequency, and need nothing but Python 3.

| Tool | What it does | What it tells |
|---|---|---|
| `ws_split_probe.py HOST [PORT]` | Sends its handshake frame in two TCP segments 150 ms apart, then a split ping, then a close frame. Connects as a map client, so it does not start the SDR. | Whether the server has the partial-frame fix. The unfixed server drops the connection at the first split. |
| `ws_listener_probe.py HOST PORT PLAN [early]` | Does what the page does on opening: connects, starts the demodulator with the squelch open, counts what arrives. `PLAN` is a list of sessions, `gap:listen:close`, for example `0:8:clean,3:8:abrupt`. With `early` it starts the demodulator the way a page that reconnects does, before the server has told it everything. | Whether audio and waterfall actually flow, and how long after connecting. |
| `ws_stall_probe.py HOST PORT SECONDS [BYTES_PER_SECOND]` | Reads normally for a few seconds, then not at all for `SECONDS` (a phone whose browser is suspended), or no faster than `BYTES_PER_SECOND` (a slow link). | Whether the server keeps a client that falls behind. The server log tells why it dropped one. |
| `ws_hangup_probe.py HOST PORT` | Connects and resets the connection a quarter of a second later, while the server is still starting the SDR. Use it when nobody is listening: it only shows something if the SDR has to start. | Whether a client that leaves during start-up causes exceptions in the server log. |
| `ws_clientlog_probe.py HOST PORT` | Checks that the server asks pages for reports, and sends one. | Whether `OPENWEBRX_CLIENT_DEBUG=1` is in effect: the line shows up in the server log. |
| `ws_waterfall_probe.py HOST PORT [SECONDS]` | Listens the way a page does, and tells the receiver that it does not look at the waterfall, then that it does again. | How much is sent as waterfall, as audio and as everything else, with the waterfall on, off and on again. |
| `ws_gain_probe.py HOST PORT [--key KEY] [STAGE=VALUE ...]` | Reports what the receiver tells pages about the gain of its SDR. With stages, asks for that gain, which changes it for every listener. | Whether gain can be set from the page, what the device's stages are, and what the receiver answers to a request. |
| `ws_width_probe.py HOST PORT MOD FREQ_HZ WIDTHS` | Listens in a mode at one frequency with filters of the widths given, one after the other, on a channel with nobody on it. | What the meter reads at each: the noise grows with the width of the filter as long as the channel is taken wide enough for it (3 dB from 8 to 16 kHz). Which services the receiver says there are in its band, and how much audio arrives. |

`ws_trunk_probe.py HOST PORT SECONDS MOD [--profile NAME] [--freq HZ] [--gain GAIN] [--squelch DB] [--zones IDS] [--restore]`
listens in a mode the way a page would and prints what the server reports about it: what is decoded,
where the server moves the listener to follow a call, errors, how much audio arrives and what the meter
shows. In the mode `zones` it says which zones the receiver has and how much of each is in the band,
listens to the ones given with `--zones` (or the ones that are on by themselves), and says which
channels are in use whenever that changes. With `--profile` it switches the
SDR, which changes what every listener hears. Look at who is listening first.

## Running the code of the page without a browser

These need Node. They take the file to test, load the relevant part of it as it is, and give it stand-ins
for the rest of the page. Nothing in them is a reimplementation of what they test, so they can be run
against any version of the file, including the one a receiver serves (`compiled/receiver.js`).

| Tool | What it does |
|---|---|
| `node touch_harness.js htdocs/openwebrx.js` | Scripted touch sequences against the touch and drag code: drags, taps with a wobbling finger, pinches, touches that the system takes away, identifiers as iOS and as Android hand them out, including negative ones. Prints what the page made of each. |
| `node audio_harness.js htdocs/lib/AudioEngine.js` | The audio engine against a stand-in for the audio context that gets interrupted and resumed the way a phone does it. |
| `node clientlog_harness.js htdocs/lib/ClientLog.js` | Shows the lines that the page would report to the server for a number of gestures. |
| `node gain_harness.js` | The gain controls against a scripted server and a scripted finger on a slider: what is shown, what is sent and how often. |

## Looking at the page

`node screenshot.js URL OUT.jpg [options]` takes a screenshot with a headless Edge (any Chromium, see `EDGE`
in the file). It can set things up before the page loads and run script in it afterwards:

    node devtools/screenshot.js http://receiver:8073/ green.jpg --width 1280 --height 800 \
        --before "localStorage.setItem('ui_theme','phosphor-green')" --wait 13000

    # a phone in portrait
    node devtools/screenshot.js http://receiver:8073/ phone.jpg --width 433 --height 736 --scale 2 --mobile --wait 9000

A script to run in the page is given by the name of its file (`--eval-file`, and `--before-file` for
what runs before the page's own scripts) or as text (`--eval`, `--before`). By its file is the better
way: as text the shell eats every `$` in it unless it comes out of a file (`"$(cat script.js)"`), and
a command can only be so long, which on Windows is 32 thousand characters for all of it.

`modes_check.js` is such a script: it says which modes have a button and which are in the list
next to "DIG", then picks from the list, presses buttons and follows a link, and says what came of each.
It changes the mode of its own session only.

    node devtools/screenshot.js http://receiver:8073/ out.jpg --wait 11000 --eval-file devtools/modes_check.js

`--eval` and `--eval-file` can be given several times; the scripts run one after the other, and one of
them may take the browser to another page. That is how to get to a settings page, which wants a login first.
`zones_check.js` goes through the page on which zones are made: it makes zones, writes channels, imports
a list and a table, saves, and removes what it made. How to run it is at its top.
`tags_check.js` goes through the tags of the bookmarks, on either layout: that every tag of the band
is offered with how many bookmarks it has, that a bookmark is drawn while any of its tags is drawn,
that what is switched off is said with a count and is struck through rather than dimmed, that one
touch brings all of them back, and that a browser keeps what was chosen. The bookmarks it works with
are made up, in the band the receiver is on, and are told to the page the way the receiver tells it
bookmarks; the receiver's own are put back afterwards. It changes nothing for anybody else.

    node devtools/screenshot.js "http://receiver:8073/?layout=mobile" out.jpg --width 390 \
        --height 820 --scale 2 --mobile --wait 11000 --eval-file devtools/tags_check.js

`phone_check.js` goes through the layout for phones: that the page is laid out, what a finger means on
a fader (sideways, at an angle, up and down, after resting), the buttons at its ends, the keys for a
frequency (for tuning, for the middle of the band, and what they offer for a frequency outside of the
band), how wide the band is (the list of sample rates, with what a receiver would answer made up), the
bookmarks, moving what is seen past the edge of the band ("Free"), what the band is
moved by while neither the waterfall nor the spectrum is shown, the bar for all of the band and its
switch ("Overview"), the switches for the
waterfall and the spectrum and the one over both, how a line of the mixer opens and how a channel is
muted, at the mixer and in the list of its zone (with made-up channels, unless the mode is Zones), and
how large what is touched is. It tunes and sets the squelch of its own
session and puts both back. It does not move the band of the receiver: what the page would ask for that
is kept from the receiver, and the page is told what a receiver would answer.

    node devtools/screenshot.js "http://receiver:8073/?layout=mobile" out.jpg --width 390 --height 720 --scale 2 --mobile --wait 10000 --eval-file devtools/phone_check.js

The waterfall needs 8 to 16 seconds to fill. This is Chromium, which says nothing about Safari. What leans
on newer CSS has to be looked at on an iPhone or iPad by somebody who has one.

## Finding channels, and measuring how well they are received

These run on the machine the receiver runs on, in the directory of the receiver, while somebody is
listening (the SDR stops when nobody is; `ws_trunk_probe.py` from another machine will do). They read
the same samples the receiver reads, next to it. Give them the center frequency and sample rate of the
active profile where they take them: what the SDR's process was started with is no longer true once
somebody has switched profiles.

- `band_survey.py [SECONDS] [DB] [CENTER_HZ RATE]` lists every signal in the band that stands out of
  the noise: frequency, width, level. Levels are the strongest seen, so they flatter weak signals.
- `lab/channel_record.py FREQ_HZ SECONDS OUT.cf32 [HALF_WIDTH_HZ]` records one channel as the receiver
  cuts it out (`CENTER` and `RATE` in the environment, as above).
- `lab/channel_demod.py IN.cf32 OUT.raw GAIN [nodc]` turns a recording into what the receiver feeds
  DSD-FME, to try the decoder on it: `dsd-fme -fs -i - -s 48000 -o null < OUT.raw`.
- `lab/phase_demod.py IN.cf32 OUT.raw DELAY SCALE` does the same with the change of phase over `DELAY`
  samples in place of an FM discriminator (8 for P25 phase 2, 10 for phase 1).
- `lab/fsk_eye.py IN.cf32 SAMPLES_PER_SYMBOL` says how clean a four-level FSK signal is.
- `lab/scan_levels.py CENTER_HZ RATE SECONDS MHZ[,MHZ...]` runs the scanner's spectrum watch next to
  the receiver and says how far each of the channels stands out of the noise, and how often.
- `lab/cpu_sample.sh` says how busy the receiver, the SDR's connector and the decoders are, over six
  seconds. For what one more listener, decoder or channel costs: sample with and without it.
- `lab/slice_cost.py RATE SLICES CHANNELS_PER_SLICE SECONDS` runs that many FM channels next to the
  receiver, cut out of slices of the band that they share, to measure what that costs.
- `lab/stage_cost.py [RATE] [SECONDS]` measures what moving a band in frequency and filtering it cost
  on their own, for several filters, at the pace of a real SDR. It needs no SDR. The numbers in
  `owrx/slices.py` come from it; measure again on a machine that is much unlike this one.

Keep recordings in `/tmp`, not in `/dev/shm`: what a user leaves there is deleted when their last
session ends.

## On the machine the receiver runs on

Both need `OWRX_VM=user@host`, and take `OWRX_VM_KEY` for an ssh key. `vm-push-wip.sh` also needs
`OWRX_VM_PATH`, the checkout the receiver runs from on that machine.

- `vm-test.sh [unittest arguments]` runs the tests there against the working tree of this checkout. Tests
  that import `owrx.connection`, `owrx.waterfall` and the like need the csdr bindings, and are skipped
  anywhere else.
- `vm-push-wip.sh` copies changed page files into the checkout the receiver runs from, for a look at work
  in progress. The server reads page files from disk for every request, so no restart is needed.
