# What is next

What the owner has asked for and has not been built, in the order it is meant to be done, with what
is known about each. `CLAUDE.md` says what has been built and why; this says what comes next. What is
measured says so, and what is not known says that. Dates are 2026-12-08.

## 1. A layout for phones

Upstream does not support phones, and the page shows it: it is the page for a desk, shrunk.

**Measured** on the receiver page at the size of a phone (a headless Chromium, 390 points wide, with
made-up channels; not Safari):

- The page is fitted to the screen at nine tenths of its size with zooming switched off, so everything
  is a tenth smaller than its stylesheet says.
- 108 of 115 things to touch are under 44 pixels on their shorter side, 75 under 24. The usual one is 22.
  The lines of the channels are 22 pixels tall, the thumb of a slider is 15 on a track of 5.
- A fader of the mixer has 94 pixels of travel for 42 dB.
- The receiver panel covers 65% of the width and 76% of the height, and lies over the list of the zones.
- On a tablet everything has the same size, with room to spare.
- Starting the scanner, searching and editing bookmarks and shifting the passband take a right button,
  a pointer that hovers or a keyboard. A finger cannot do them at all.

**What is wanted**, as the owner put it: adjusting squelch and gain, looking at the channels, moving the
waterfall and touching bookmarks are what a phone is used for. Chat and status are in the way there.
The receiver panel is several pages. Faders are large. Nothing looks like a piece of equipment: no
knobs, no bezels, no gradients that pretend to be metal.

**Built** (`htdocs/lib/Phone.js`, `Fader.js`, `htdocs/css/phone.css`; `CLAUDE.md` says how it works).
A prototype outside of this repository came first; the owner tried it on an iPhone, said what to
change, and it was brought in with those changes:

- What the receiver is on is a bar at the top: frequency (a touch brings up keys to enter one), mode,
  level, and the profile as something large enough to touch.
- Under the waterfall, the controls, one page at a time: Tune (modes, squelch, volume, step, noise
  reduction), Channels (the bookmarks of the band as a list, and the zones or what a decoder shows),
  Mixer (while the mode is Zones), Gain, Display. What is not set while listening is behind dots.
- The controls are as tall as they are wanted: folded away, half of the page, or all of it.
- A fader of our own in place of the browser's slider, which judges by itself whether a finger means
  to move it or to scroll the page.
- A theme is a handful of colours, and the themes of one colour are that colour in a few strengths.
- A phone gets this layout by itself, a tablet and a desk the page they had. Anybody can choose.
- With the waterfall and the spectrum both off, something is left to move the band by: the scale
  carried on downwards.
- A bar for all of the band, with what is seen marked on it and a button at each end for wider and
  narrower ("Overview" on the page Display). It is under whatever is shown of the band, the
  waterfall included, unless somebody switches it off.
- "Free", next to what moves the band: what is seen can be moved past an edge of the band, and the
  receiver follows when the finger lets go, the way a drag does in programs that have the SDR to
  themselves. On the page of a desk nothing switches it on yet.
- The middle of the band can be entered: by a line "Center" next to what moves the band, and in the
  keys for a frequency. A frequency outside of the band is not turned away where the band can be
  moved: to move the band there is offered. On the page of a desk there is neither.
- A band that has been moved is no profile's: the list of profiles shows none then, on both
  layouts, and choosing the profile puts the band back.
- The bookmark that is tuned to is marked over the scale as it is in the list.
- "Bandwidth" on the page Tune: how wide what is listened to is, as a fader.
- Bookmarks that would lie over each other on the scale are one flag, with a name and how many it
  stands for; a touch on it brings them up to choose from.

Checked in a headless Chromium with scripted fingers (`devtools/phone_check.js`), and by the owner
on an iPhone as a prototype. As part of the receiver it has not been on an iPhone yet.

Why each of these is the way it is, what else was thought of, and what was read for it, is in
`docs/ux-notes.md`. A decision about the look or the handling of the page goes there.

**Still to do:**

1. *What a finger cannot do* on either layout gets a way: searching bookmarks from the page of a desk,
   shifting the passband without making it wider or narrower. (The scanner, moving the band and the
   width of the passband have controls in the layout for phones.)
2. *A phone on its side, and a tablet.* The owner asked on 2026-12-09 for a layout for a phone that
   is held sideways, a little different from the one for upright. Nothing is laid out for it today:
   the controls stay under the waterfall, where a screen 390 points tall leaves them a few lines, and
   the bar at the top takes the room that the band wants.
   - What to look into: the controls beside what is shown of the band rather than under it, so that
     both have their room; what the receiver is on in one line, as narrow as it can be; which pages
     are worth having at all on a screen that is shallow; whether the keys for a frequency come up
     beside the band instead of over it; where the bar for all of the band goes.
   - It is also where a tablet is decided: the phone's layout with more room, or the desk's with
     larger controls. Today a tablet gets the desk's unless somebody chooses otherwise.
   - What stands in the way first: the page takes the waterfall to be as wide as the window in a
     dozen places (`waterfallWidth()`, `window.innerWidth` in the scale). Controls next to the
     waterfall need that to be asked of the waterfall itself. Two coordinate systems hang on it,
     which `CLAUDE.md` says under what the page taught.
   - A layout that comes and goes as the phone is turned has to keep what is set and what is seen
     across the change, and must not be chosen by the width alone: a phone upright and a small
     window on a desk are the same number of points wide.
3. *The panels of the decoders* (FT8, APRS and the like) are shown as they are, not laid out anew.
4. *The other pages.* Most of the settings pages and the files page do not say how to be fitted to a
   narrow screen.
5. *A secure connection*, described in `docs/install.md`: without one a browser gives the page no
   audio thread of its own and does not keep the screen awake, and both matter most on a phone.
6. *Bookmarks that lie over each other* on the page of a desk, where a pointer over one raises it
   and nothing else helps. (In the layout for phones they are one flag for several.)

**Not decided:** whether a tablet gets the phone's layout with more room or the desk's with larger
controls (today: the desk's, unless chosen); how dense the mixer is (a channel is 133 pixels tall,
which is 30 channels in 4000).

## 2. The waterfall, per listener

The waterfall is nearly all of what the receiver sends. On the receiver this is developed on (8192
points, 30 lines a second, compressed) the page counts between 1.2 and 1.7 Mbit/s coming in, of which
the audio is about 50 kbit/s. The waterfall is made once for every SDR (`SpectrumThread` in
`owrx/fft.py`) and handed to every listener of that SDR as it is (`SdrSource.writeSpectrumData`),
whatever they see of it.

- **Off: built.** A listener who looks at neither the waterfall nor the spectrum says so and is not
  sent what they are drawn from ("Visualization" in the receiver panel and on the page Display of a
  phone, with a switch for each of the two under it). The connection takes itself off the list of
  those the spectrum is written to, and the spectrum of an SDR stops when nobody is on that list, so
  a receiver whose only listener has both off does not work it out at all. The scanner of the page
  and tuning to the next signal read the same data: they say that they cannot work without it.
  `devtools/ws_waterfall_probe.py` measures what is sent.
- **The spectrum by itself** saves nothing yet: it is drawn seven times a second from 30 lines a
  second, all of which are sent. It is the first that would gain from fewer lines (below).
- **Resolution.** Asked for, and of low priority. A phone is sent 8192 points for a screen that is
  1200 pixels wide. The points cannot be thinned out per listener without unpacking and packing them
  again, but a second spectrum of a quarter of the size, shared by everybody who asks for less, costs
  one more transform per SDR. Fewer lines a second is the other half, and the cheaper one: the
  connection passes on every second or third line.

## 3. Making all of it fast

The owner wants the receiver to feel the way PhantomSDR does, and has said that this can come after
the layout. Nothing below has been measured yet, and the first step is to measure: this is where to
look, not what to do.

**The page**

- Every line of the waterfall is unpacked, coloured point by point in script (`Waterfall.drawLine`),
  written to a canvas and every canvas is moved, 30 times a second, on the thread that also plays the
  audio where there is no secure connection.
- The script of the page is 709 kB (198 kB as it is sent), read and run before anything shows.
- A listener is sent the whole band at full resolution however far they are zoomed in or out.

**The receiver**

- A thread per connection, in Python, for everything that is sent.
- What a listener costs in the DSP is known for the channels of the zones (`owrx/slices.py`,
  `devtools/lab/stage_cost.py`) and for nothing else.

**What PhantomSDR's own documents say** (its README, and the README and user guide of
PhantomSDR-Plus; read, not measured). In their words: "many users (>100 on a good setup)"; "optional
dependencies such as cuFFT or clFFT", which are transforms on a graphics card; and of a waterfall,
"about 10 KB/s". As their settings are described: a waterfall 1024 points wide, packed with zstd, and
audio as FLAC or Opus. Ten kilobytes a second is a fifteenth of what this receiver sends for its
waterfall, and that may be most of what is felt on a phone. How they make the audio of each listener
their documents do not say.

**In what order:** what a listener is sent (section 2 is the start of it), then how the page draws it,
then the receiver. Each with a number before and after: bytes a second, frames a second and time on
the main thread on a phone, CPU per listener on the receiver.

## 4. Asked for, and waiting

- **MeshCore.** More of it, on a branch of its own. Which features has not been said.
- **A handheld radio as the loudspeaker.** Looked into, not built: the audio of the zones out of a
  handheld that takes audio over Bluetooth from the phone, so that one listens through the receiver's
  antenna and answers on the handheld. A page can do the audio if the radio behaves as a Bluetooth
  loudspeaker to the phone. That the handheld is transmitting is best seen by the receiver itself,
  on the air; no radio that was looked at says so over Bluetooth.
- **An app for the iPhone.** Only for what a page cannot do there: audio while the phone is locked,
  and Bluetooth. Not before the layout has shown what a page can do.
- **A pinch that follows the fingers.** Asked for on 2026-12-09, to be built later. A pinch zooms
  about the place between the fingers (`zoom_at`), but in whole steps of the fourteen widths the page
  has, and the step law is wrong: it wants twice the finger distance for one step, which is 1.45 times
  on a band of 2.4 MHz, so the picture lags the hands and a slow spread does nothing at all. What it
  takes, read out of the code:
  - `zoom_level` is an index into `zoom_levels`, and the factor is read as `zoom_levels[zoom_level]`.
    The array is geometric (`maxc` to the power of i over 14), so a level between two of them already
    means something: one function `zoom_factor(level)` replaces every lookup, and the ratio, now a
    local of `mkzoomlevels`, has to be kept.
  - Where the factor is read: `openwebrx.js` in `get_visible_freq_range`, `zoom_calc` and
    `resize_canvases`; `Phone.js` in `showAt` and where grouped flags work out how far to zoom to
    part. Where a whole number is assumed: the `parseInt` of `zoom_set` and `zoom_at`, which would
    throw the fraction away; three tests for `zoom_level === 0` in `mkscale`; the bounds of
    `zoom_step`; what the buttons add in `Phone.band.zoom`, which has to round to the next whole step
    so that they stay as they are; the line `ClientLog.js` writes.
  - The gesture becomes the logarithm of the ratio of the finger distances over the logarithm of the
    step ratio, with a guard for fingers that meet.
  - What it costs: every zoom change runs `mkscale` (the scale, the envelopes, and the bar for all of
    the band through the hook on `mkenvelopes`), `bandplan.draw`, `bookmarks.position` and
    `Phone.flags.lay`, which groups every flag anew and writes to the DOM. That happens a few times
    per gesture now and would happen on every touchmove, so it wants to be done once per frame
    (`requestAnimationFrame`), with a deadband so that two fingers that drag do not shake the zoom.
  - Not the cheap way: scaling the canvases with a transform during the gesture and snapping on
    release is one property per frame, but the scale, the bookmarks and the bar would all lie while
    the fingers move, and the release would jump. That is what the pinch was changed to avoid.
  - The two checks for the pinch in `devtools/phone_check.js` hold as they are: they ask that less of
    the band is seen and that the frequency under one place on the screen stays. The checks for the
    buttons ask for whole levels, which is the rounding above.
- **How wide a channel is, what is left of it.** Built: a width by service, FM and AM taken wide
  enough for it (`owrx/widths.py`). Left: narrower widths for the decoders (DMR and P25 at 10 kHz in
  place of 12.5), which want trying on the air with their error counts first; a deviation per service
  for how loud FM comes out (a 2.5 kHz signal is 6 dB quieter than a 5 kHz one whatever the filter);
  a width carried by a bookmark.
