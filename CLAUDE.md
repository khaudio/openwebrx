# OpenWebRX+ fork: working notes

This file is for whoever picks up work on this repository, a person or a model, without having been
there for what came before. It says what the fork is for, how to work in it, what has been changed and
why, and what has been learned the hard way. Keep it current: when something here stops being true, fix it.

## What this is

A fork of OpenWebRX+ (`luarvique/openwebrx`), taken at v1.2.133, commit `9bfc9212`. Upstream has said that
mobile devices are not supported, so what it takes to make the receiver work on phones lives here. Beyond
that, the fork is for fixing bugs and adding features: themes, integration of decoders that are normally
installed separately, tuning the center frequency without a preset profile.

The server is Python and only runs on Linux, with the csdr bindings and connectors of an OpenWebRX+
installation. The page is plain JavaScript and CSS without a build step.

## How to work here

- Work goes on a branch. It is merged to `master` when the owner says so, fast-forward. The owner pushes.
- Commit messages follow the history: one sentence that says what changes, ending in a period, then a
  body that says why. One commit per thing.
- Fix causes, not symptoms, and show that the fix works on the real receiver, not only in a test.
- Do not guess about what a device does. Find out (see "Reports from the page" below). Two rounds of
  plausible guesses about an iPhone were wrong; one look at what it reported was enough.
- Names are plain and consistent: "Phosphor Green", not "Matrix".
- What somebody reads on the page is short: a word or two on a label, and the explanation in its
  tooltip. "Scale", not "Turn down by how many are talking". What is seldom set goes behind the
  dots ("…") of its line, where a sentence on what it does has room.
- How something on the page looks or is handled is not decided by taste. `docs/ux-notes.md` says how
  to go about it (several ways laid out, what is known read first, the choice with what speaks against
  it) and has every such decision so far, with what was read for it and how. Add to it.
- What is learned here about designing interfaces and holds for other programs too is also kept
  outside of this repository, as skills of whoever works here with an assistant (`ux-foundations`,
  `ux-mobile-web`, `ux-audio-tools`). After a decision of that kind: the case into the first, what a
  phone or a browser taught into the second, what is about audio, radio or instruments into the
  third. Each says at its end how it is kept current.
- Say what has been verified and how, and what has not. If what was built is not what was said
  beforehand, say that first, with what it means.

## Where things are

| Path | What |
|---|---|
| `owrx/websocket.py` | The WebSocket server, written by hand on top of `http.server`. One thread per connection. |
| `owrx/connection.py` | What a connected client is: its send queue, its SDR, its DSP chain, the messages it understands. |
| `owrx/dsp.py`, `csdr/` | The demodulator chains. External decoders run as child processes (`ExecModule`). |
| `owrx/source/` | SDR devices. A source runs while it has clients and is stopped when the last one leaves. |
| `owrx/feature.py` | What the receiver can do, and the checks for the programs each feature needs. |
| `external/` | How programs the receiver uses but does not ship are built and installed. See its `README.md`. |
| `owrx/dsdfme.py` | DSD-FME: its modes, reading what it prints, and the connection it tunes its receiver over. |
| `owrx/scanner.py` | Taking a listener to whichever of a profile's channels has a call: the rules, and reading a spectrum. |
| `owrx/mixer.py` | One stream of audio out of several decoders that come and go. |
| `csdr/chain/bank.py` | Several channels listened to at once, each by its mode: the bank behind the mode Zones. |
| `owrx/zones.py` | Zones: lists of channels with a mode each. What one is, storing, importing, which are listened to. |
| `owrx/slices.py` | Which channels are cut out of a slice of the band that they share, so that many are affordable. |
| `owrx/squelch.py` | Finding the level a channel has to reach to be heard, among many. |
| `owrx/samplerate.py` | How wide the band of an SDR can be made while listening: what is offered, and what is refused. |
| `owrx/widths.py` | How wide a filter a channel starts at, by the service it belongs to. |
| `owrx/tags.py` | What a bookmark belongs to, where it says nothing itself: the table of what the band plan puts where. |
| `owrx/controllers/` | HTTP: pages, static files (`assets.py`), templates (`template.py`), settings (`settings/zones.py`: the page for zones). |
| `owrx/config/defaults.py` | What a receiver is like if nobody has set it up. Stored settings override this. |
| `htdocs/openwebrx.js` | The receiver page: WebSocket client, waterfall, scale, touch and mouse handling. |
| `htdocs/lib/` | The rest of the page: `AudioEngine.js`, `UI.js` (settings, themes), `ClientLog.js`, `Zones.js`, panels. `settings/` has the scripts of the settings pages (`ZoneEditor.js`). |
| `htdocs/css/themes.css` | Themes. |
| `htdocs/lib/Phone.js`, `htdocs/css/phone.css` | The same page laid out for a phone. `Fader.js` is the fader that stands in for a slider there. |
| `test/` | Unit tests (`unittest`). |
| `devtools/` | Probes, harnesses and the screenshot tool. See `devtools/README.md`. |
| `deploy/deploy.sh` | Builds the fork into a Debian package and installs it. See `docs/install.md`. |
| `deploy/drivers.sh` | What an SDR needs on the machine, one device at a time. Not part of a deployment. |
| `deploy/settings.sh` | A receiver's own settings, bookmarks, zones and users, off one machine and onto another. |
| `debian/` | What that package is: its dependencies, its service, what it does when installed. |
| `docs/roadmap.md` | What has been asked for and is not built yet, in order, with what is known about each. |
| `docs/ux-notes.md` | Why the controls of the page are the way they are: what was weighed, what was read, what other programs do. |

## Testing

    python3 -m unittest discover -s test -t .

- Not on Windows. The read loop of the WebSocket uses `select()` on a pipe. Use WSL or the receiver.
- Tests that need the csdr bindings (`test_connection.py`, parts of `test_themes.py`, `test_template.py`
  where its imports fail) are skipped where those are missing. `devtools/vm-test.sh` runs everything on
  the machine the receiver runs on, without touching what runs there.
- `test/test_websocket.py` drives the real `WebSocketConnection` over a socket pair. Add to it when
  touching `owrx/websocket.py`.
- There is no test framework for the page. `devtools/*_harness.js` run its own code under Node against
  scripted input. Extend them when touching touch handling or the audio engine.
- `devtools/phone_check.js` goes through the layout for phones in a real page, with scripted fingers. Run
  it after touching `Phone.js`, `Fader.js`, `phone.css`, or anything of the page that they move or follow.
- A change is not done when its tests pass. Check it against a running receiver with the probes in
  `devtools/`, and read the server log.

## Deploying

- **The fork is its own Debian package.** `deploy/deploy.sh`, run in a checkout on the machine the
  receiver runs on, builds one from the commit that is checked out and installs it: it adds the
  package repository of OpenWebRX+ (where the DSP libraries and the connectors come from, which this
  fork does not build), installs what it takes to build, builds, installs, and keeps apt from
  putting the packaged OpenWebRX+ over it (`/etc/apt/preferences.d/openwebrx-fork`). After a pull it
  is the whole of a deployment. `docs/install.md` is the account for whoever sets up a machine.
  - Every build is its own version, the commit on the end of the one in `debian/changelog`
    (`1.2.133+fork52.g887671a2`), so apt sees each as newer than the last. The build writes
    `owrx/build.py` into what it packages; `owrx/version.py` reads it, and the receiver says it in
    its log and to `openwebrx --version`. The checkout never has that file.
  - The build runs the tests, and a failing one stops it before anything is installed. Tests that
    need the checkout (`external/`) skip where it is not there. The DSP bindings do not skip: what
    discovers the tests imports every package it walks through, and `csdr/` imports `pycsdr` at its
    top, so a build without `python3-csdr` fails in its own tests. The deployment installs it with
    the build tools, and `debian/control` names it as a build dependency.
  - `--build-only` leaves the `.deb` next to the checkout; the package is `Architecture: all`, so
    one built anywhere installs anywhere. `--dirty` packages the working tree, and a dirty tree
    stops a deployment otherwise.
  - The decoders that come as packages are `Recommends` of this one, so apt brings them with it.
    The ones that are built because nobody packages them (`external/`: dsd-fme and what is under
    it) are not: `--with-external` does them, and a deployment that leaves them out says so.
  - Nothing in the receiver is compiled, so there is no build step of its own. The `Makefile` is a
    front for the above and the tests, one line per target, for hands that type `make` first.
- **Drivers are not part of a deployment** (`deploy/drivers.sh`): a receiver is whatever hardware
  somebody has. One command per device, and `--check` says what is installed and what is plugged
  in, asking the device nothing, so it runs while the receiver is using it. A HackRF Pro needs
  nothing of its own: it says it is a HackRF One on the bus (`1d50:6089`). A bladeRF does: what
  comes with it tags the device for whoever is logged in (`uaccess`), which on a receiver is
  nobody, so the script puts it in `plugdev` instead.
- **What a receiver has been set up as is its own** (`deploy/settings.sh save|show|load`):
  `settings.json`, `bookmarks.json`, `zones.json` and `users.json` in `/var/lib/openwebrx`. That is
  how it moves between machines, and `save` writes into `local/`, which git keeps out. None of it
  belongs in the repository: it says where the receiver is and what is listened to around it.
- A machine may still run the fork the old way, out of a checkout, with a drop-in that points the
  service at it. That drop-in is what decides what runs, whatever is installed; `deploy.sh` finds
  one and offers to remove it.
- The server reads the page files (`htdocs`) from disk for every request. A change to them is live as
  soon as the files are in the checkout the receiver runs from. Python changes need a restart of the
  service, which disconnects whoever is listening.
- Browsers are told to keep scripts and stylesheets for an hour. Pages refer to them with a version in
  the URL that changes when any file under `htdocs` changes (`AssetVersion` in `template.py`), so a
  reload gets the current code. Files that are loaded by script (the audio worklet) do not have it.
- How a receiver is set up to run this code is in `docs/install.md`. Where the one runs that the
  fork is developed on is not in this repository.
- A restart is not the only thing that reaches whoever is listening: so does a test that switches
  the profile, which changes what everybody hears. Look at who is listening (`metrics.json`) in the
  same command that would restart or switch, and let it stop there if somebody is. A number that
  is printed and not acted on is not a check.
- What a page shows can often be tried without the receiver doing anything: tell the page what a
  receiver would tell it (`Zones.set(...)`, the `update` of a panel) in a headless browser.

## What this fork has changed, and why

### WebSocket server (`owrx/websocket.py`)

- **Frames that arrive in pieces.** The read loop made up to four reads per frame and closed the
  connection on a short one (`incomplete read on websocket`). TCP delivers frames in as many pieces as it
  likes; iOS clients were seen to split 11 of 66. A split exactly between two reads lost the bytes
  already read and parsed the rest as a new frame. Now there is a receive buffer per connection and only
  complete frames are taken out of it. Also: 64-bit lengths, a size limit, fragmented messages, pong
  with the payload of the ping, close with the status of the close, invalid UTF-8 closes cleanly.
- **Why a connection ended.** One log line per connection with client, duration and reason; INFO if it
  ended in an error, DEBUG otherwise. The first split frame of a connection is logged at INFO.
- **Writing.** `send()` in a loop that copes with partial writes, in place of `sendall()` on a
  non-blocking socket. A client is given up on after it has taken no data at all for `SEND_TIMEOUT`
  (30 s), not after 10 s of a full buffer. The size of a text frame is that of the encoded text.

### Clients that are slow (`owrx/connection.py`)

- The waterfall goes to the client through a queue of 100 messages. A full queue used to disconnect the
  client, without a word in the log. At 30 lines per second that is three seconds: any stall, or any
  link slower than the stream (about 1 Mbit/s here), dropped the client over and over. This, not the
  split frames, was what dropped phones most.
- Waterfall data is now `Perishable`: dropped when the queue is filling up with it, when it has waited
  for more than a second, and when the socket is not ready to take it. The last one leaves a slow link
  to the audio, which is small and cannot be skipped.
- A client that disconnects while the SDR is starting no longer raises an exception that kept the other
  clients of that SDR from being told that it runs (`handleSdrAvailable`, `SdrSource.setState`).
- **A listener can do without the waterfall and the spectrum** ("Visualization", with "Waterfall" and
  "Spectrum" set in under it, in the receiver panel and on the page Display of a phone;
  `UI.setVisualization`). The two are drawn from the same data, which is nearly all of what a
  listener is sent. With neither shown the page says that it is not looked at (a message
  `waterfall` with `on`), and the connection takes itself off the list of those the spectrum of its
  SDR is written to (`setWaterfall`). The spectrum of an SDR is only worked out while somebody is
  on that list. A page says it to every new connection, since a receiver takes a new one to want
  the data, and drops lines that still arrive. What reads the data besides the eye goes with it
  and says so: the scanner of the page, and tuning to the next signal.
  `devtools/ws_waterfall_probe.py` measures what is sent with and without.
  - "Visualization" is on while either of the two is. Switched off, both go; switched on, what
    was on when it was last on comes back (`ui_visualization` in the browser's storage). With
    the waterfall off and the spectrum on, the receiver goes on sending all of it: only both off
    saves anything.
  - The two are set together (`UI.setVisualization`), also as the page starts
    (`UI.loadVisualization`): setting one stores the other as it is at that moment, so loading
    them one after the other stores the first before the second has been read.

### The page

- **Touch** (`process_touch` in `openwebrx.js`). The identifier of a touch can be any number. An iPhone
  on iOS 18.6 counts from about minus 941 million, and the code took a negative number for "no finger":
  nothing but a mouse-down ever came of a touch. iOS also gives every touch a new identifier and does
  not always report that a finger has gone, which left the code waiting for it forever. A tap had to
  stay within one pixel to tune; it is ten now. A drag past the edge of the band stops at the edge.
- **A pinch zooms about the fingers** (`zoom_at` in `openwebrx.js`), on both layouts: the frequency
  under the middle between them stays under it, as the wheel has always zoomed about the pointer. It
  used the page's own `zoom_set`, which puts what is tuned to where it lies in all of the band, so a
  view that had been taken to another signal was fetched back to what is listened to as soon as two
  fingers touched it. What zooms by a button is about what is listened to; what zooms by a gesture is
  about where the hand is.
- **What follows a pointer is not followed by a finger** ("Show pointer frequency",
  `UI.toggleCrossFreq`). It shows the frequency beside a pointer that hovers over the band. The
  page makes mouse events out of touches, and such a mousemove says that no button is down, so a
  finger that moved the band dragged the display along over whatever lay there, and left it behind
  where it went up: a finger that goes up is no mouseleave. Which mouse events were made from a
  finger is now known (`touch_made_mouse`), and they do not show it; a button that goes up hides it
  as one that goes down does. Its switch is on the page of a desk, where a pointer is, and is not
  in the layout for phones. Why not by asking the browser what the device can do is in
  `docs/ux-notes.md`.
- **Audio** (`AudioEngine.js`). A browser can stop a page's audio at any time, and phones do so to a
  page that has been in the background. The page kept drawing the waterfall in silence until it was
  reloaded. It now notices, asks for the audio back on every touch and when it becomes visible, and
  brings back the start button if that takes a touch.
- **Reports from the page** (`ClientLog.js`). With `OPENWEBRX_CLIENT_DEBUG=1` in the environment of the
  server, pages report to the server log: the layout of the screen, every touch gesture and what came of
  it, what the browser does to the audio, reconnects. This is how to see what happens on a device that
  one cannot look into. Turn it on before theorizing, and off again afterwards.
- **A layout for phones** (`Phone.js`, `Fader.js`, `phone.css`). On a phone the page is laid out anew
  before the receiver's code starts: what the receiver is on at the top (frequency with keys to enter
  one, mode, level, profile), the waterfall, and under it the controls a page at a time: Tune,
  Channels, Mixer (while the mode is Zones), Gain, Display, and behind the dots what is not set while
  listening. A bar at their top is dragged to fold them away, to half, or to all of the page.
  - It is chosen by itself where the screen is small and touched (`Phone.isPhone`), by anybody in the
    list "Layout" (kept by their browser), and for a look by `?layout=mobile` or `?layout=desktop`.
    On the page the two are called Mobile and Desktop, which is what the owner asked for. The code
    keeps its own names: this one is the phone's (`Phone.js`, `phone.css`, the prefix `ph-`), the
    other the desk's. What a browser stored under the old names, and an address that asks for one
    by them, still mean the same (`Phone.NAMES`).
  - The mixer stands next to the channels: both are about the channels of the zones. It is there
    while the mode is Zones, and what comes after it moves along when it comes and goes. What
    speaks against that, and what would end it, is in `docs/ux-notes.md`.
  - The controls are the receiver's own, moved, not copied, and they stay inside the panels they were
    in: the code of those panels listens for them there. Where the layout has to know what that code
    has done, it runs after the function that did it (`Phone.after`). The rest of the page knows
    nothing of the layout, which keeps what upstream changes apart from it. `test/test_phone.py`
    fails if a function that is followed or an element that is moved is gone.
  - A fader stands in for every slider. The slider stays, hidden, and stays what is read and set; the
    fader takes over its `value` and `disabled` to see what others do to it. It moves by as much as the
    finger moves and never jumps to it. What a finger means is judged once per touch by our own rule
    (`Fader.judge`: sideways and up to 60 degrees off it moves the fader, steeper scrolls, and a finger
    that has rested has hold of it), and the browser is told not to scroll in the one place it asks,
    the first `touchmove`. Left to the browser (`touch-action: pan-y`), anything past the diagonal
    scrolled, which is what a thumb does when it starts to push.
  - What belongs to a switch or a line stands under it and looks it. What a switch switches is
    set in under it, with a line down its side (`.ph-under`). What is behind the dots of a line
    of the mixer opens out of that line (`Mixer.unfold`, 150 ms), the dots stay lit and turn
    into what closes it, and the line and what came out of it have one edge around both. A line
    that would open below what can be seen is kept in sight while it opens (`Mixer.reveal`).
  - While neither the waterfall nor the spectrum is shown, the waterfall's place does not go
    altogether (`Phone.band`). Nothing was left to move the band by: a drag on the scale tunes.
    What stays is the scale carried on downwards, which is moved, pinched and touched the way the
    waterfall is: it is the waterfall's own element, empty, that takes the touches, and what is
    drawn lies under it. The lines run off both sides and move under the finger, which is what
    says that they can be moved.
  - A bar for all of the band ("Overview" on the page Display; `Phone.band.set`) has what is seen
    marked on it, the bookmarks as lines along it, what is tuned to, and a button at each end for
    wider and narrower. It says how much there is to either side, and is moved itself from
    anywhere on it. Its buttons, and those of the zoom on the page Display, zoom about what is
    tuned to, which stays where it is on the screen, and never move the band (`Phone.band.zoomTo`,
    KiwiSDR's way, which the owner chose): they zoomed about the middle of what was seen, as a
    map's do, and a map has nothing that is listened to. Where what is tuned to is not seen, or
    nothing is, the middle of what is seen stays in the middle. Near an edge of the band what is
    seen stops at the edge, and what is tuned to moves on the screen with it. It is under whatever
    is shown of the band (the waterfall, the spectrum by
    itself, the scale carried on) and over the controls, unless somebody switches it off, which
    their browser keeps. Off is off: with nothing shown, the scale carried on is still there.
    Behind controls that take all of the page it is not there, as the scale is not.
  - The keys for a frequency (`Phone.keypad`) are for tuning. Where the receiver lets its band be
    moved, they are also for the middle of the band: by the line "Center" under what moves the
    band on the page Tune, which says where it is and is touched to enter it, and by a switch at
    the top of the keys. The keys come up for tuning unless that line brought them up, whatever
    they were for the last time: what moves the band for everybody must not be what was left
    over. A frequency outside of the band is not turned away there: where the band would be is
    said, and one more touch moves it ("Move the band"), to where the frequency is as far from
    its middle as what was tuned to before.
  - After a move of the band the page tunes to the frequency in its address, if that is in the
    band, and takes mode and squelch from there too. So where to tune after a move is written into
    the address before the receiver is asked (`Phone.keypad.address`), without telling the page
    that its address changed: told, it would tune at once, where the band is not yet.
  - The bookmark that is tuned to is marked in the list and over the scale, by its frequency
    (`Phone.markBookmark`): the same whether the list was touched, the flag, or the frequency
    entered, and nothing stays marked that is not tuned to. The flags are made anew whenever the
    receiver sends bookmarks, so they are marked again then.
  - Bookmarks that are close to each other lay over each other over the scale: of thirty within a
    few pixels one could be read and touched. Flags that would touch are shown as one
    (`Phone.flags`), which has a name and says how many it stands for; a touch on it brings them
    up to choose from (`Phone.chooser`), and a flag that has room is as it was. Which ones go
    together is read off the gaps between neighbours over all of the band, so they part only as
    what is seen gets narrower, and nothing comes or goes while it is moved sideways. The flags
    themselves stay the page's own, where the page puts them, unseen while one of ours stands for
    them: the page makes them anew whenever bookmarks arrive, and they are read again then.
  - How wide what is listened to is has a fader on the page Tune ("Bandwidth", `Phone.passband`).
    On the page of a desk the two edges of the passband are dragged on the scale, where a finger
    tunes. The fader moves them the way they are moved there (`Demodulator.moveBandpass`), so the
    width is kept for the mode by the browser as it is there. What stays where it is depends on
    what the passband is: one that lies to both sides of what is tuned to keeps its share to
    either side, a sideband keeps the edge at the carrier, CW keeps its middle, where the tone
    is. It is heard while it is moved, and two taps put it back to what the mode has.
  - `themes.css` is taken out of the page in this layout (`Phone.head`): it paints the page of a desk.
    A theme is a handful of colours at the top of `phone.css`, so a new theme has to be added there
    too, and every rule in that file hangs on `html.ph` so that none reaches the page of a desk.
    The tests check both.
- **Moving the band by moving past its edge** ("Free", next to what moves the band on the page Tune
  of a phone; `UI.toggleFree`, the functions `free_...` in `openwebrx.js`). Where the receiver lets
  listeners move its band, what is seen can be dragged past an edge of the band. While it is
  dragged, the page shows it where it has been taken to (`free_shift`, which
  `get_visible_freq_range` adds): the scale goes on, and where the receiver is not looking yet
  there is nothing. When the finger lets go, the receiver is asked once for its band around the
  middle of what is seen, so that there is room to move either way afterwards.
  - Once, not all the way there: a new center is a new start of the demodulator for every listener,
    and for everybody it moves what they see.
  - When the receiver says where its band is, what is seen stays what it was if the move was asked
    for from here, and the waterfall that is drawn stays where its frequencies are, whoever moved it
    (`free_arrived`). What is tuned to stays if it is still in the band: the page tunes to the
    frequency in its address, as it does after any move of the band.
  - A receiver that does not move says nothing. The page waits three seconds, puts the view back
    and says so.
  - Programs that have the SDR to themselves move it while the finger moves, and do not agree on
    where what is tuned to ends up. What they do, read in their sources, is in `docs/ux-notes.md`.
  - It works only in the layout for phones, where its switch is (`UI.movesBand`). A browser that
    had switched it on there moved the band for everybody from the page of a desk, where nothing
    says that it is on.
- **A band that has been moved is no profile's** (`profile_show`, `band_moved` in `openwebrx.js`;
  `SdrSource.getProfileCenterFreq`, `activateProfile`). The list of profiles went on naming the
  profile after a listener had moved the band away from where that profile has it. It shows none
  then, on both layouts: an entry without a name, which is in the list only while that is so.
  - The receiver says where the profile has the band (`profile_center_freq`) with every word
    about where the band is. So a page knows a moved band whoever moved it, by whichever way, and
    whenever the page came. A page that remembered where the band was when it arrived would take
    a band that somebody else had moved before for the profile's.
  - Choosing a profile puts the band where that profile has it, the profile that is active
    included: that is how a listener asks for the band back. Before, switching only moved the
    band where two profiles differed in it, so another profile with the same center left it
    where it had been moved to.
  - The entry without a name is what lets the active profile be chosen: a list only says that it
    changed when something else is chosen than what it shows.
- **Tags on bookmarks** (`owrx/tags.py`, `UI.js`, `BookmarkBar.js`, `Phone.js`). A receiver with a
  few hundred bookmarks draws a few hundred flags over its scale. Every bookmark carries at least
  one tag, and a listener switches tags off; which are off is their browser's own, like what they
  have picked and muted.
  - A bookmark is drawn while any of its tags is drawn (`UI.bookmarkShown`), so one disappears only
    when nothing on the page wants it. The flags, the list beside them, the bar for all of the band
    and the scanner all ask that one function; searching does not, and says which tag has what it
    found, which is what switches that tag back on.
  - A bookmark that says nothing about itself is tagged from where it is: `owrx/tags.py` is the
    table of the allocations, read from the most particular that holds a frequency, and answering by
    the mode only where no allocation says anything. **One derived tag, never two**: a bookmark with
    a second tag that is still on would not go away when the first is switched off, and a switch
    that does nothing reads as a switch that is broken. That is why the repeater inputs are
    "GMRS input" and not also "GMRS". What is set by hand, in the settings table, may be several.
  - Derived tags are not stored (`Bookmark.forPage` sends them, `__dict__` does not keep them): the
    band plan may say something else of a frequency tomorrow.
  - What is switched off is said with a count where bookmarks are read, and there is "All" to get
    them all back. What is off is struck through and steps back in colour, not dimmed: it is what is
    touched to get the bookmarks back. On the page of a desk the switches are a step away, behind
    the line that says the count, because that section already runs off a window that is 800 pixels
    tall. `devtools/tags_check.js` goes through all of it in a real page, on either layout.
  - What speaks against it, and what the two other programs that have this do, is in
    `docs/ux-notes.md` ("Tags on bookmarks").
- **Panels at the start** (`index.html`). Chat and Status are closed until somebody opens them with
  their buttons at the top: on a phone they covered a good part of the waterfall. The chat, which is
  also the log, still opens by itself for an error or a chat message. Which panels are open is not
  remembered: a page that is loaded again starts the same way. `test/test_panels.py` checks the markup.

### Themes (`htdocs/css/themes.css`, `UI.js`, `owrx/waterfall.py`)

- A new receiver starts out with the theme Black and the waterfall Eclipse (`ui_theme`,
  `waterfall_scheme` in `defaults.py`). Both come from upstream.
- The theme of a receiver is where a browser starts, no more: the page stores it as that browser's
  own on its first visit (upstream does). A browser that has been there keeps what it had when the
  theme of the receiver changes. The waterfall is not stored like that, and follows the receiver.
- The phosphor themes show everything in one colour on black: Phosphor Green, Red, Yellow, Blue, White.
  They are there to be picked, in the receiver panel or as the default in the settings.
- A theme is defined by `--phosphor` alone. A layer of that colour lies over each part of the page
  (`mix-blend-mode: multiply`), and everything under it loses its own colours first
  (`filter: grayscale(1)` on the children). So rules for what is under the layer are written in white
  and grey (`--ink…`), and the few things that are not under it use the colour itself. This is what
  colours pictures, icons, and what is drawn by script.
- The comment at the top of the phosphor section lists what a new theme needs and where.
  `test/test_themes.py` fails if a part is missing or the waterfall colours on page and server differ.
- A theme can bring waterfall colours (`UI.themeWfColors`), which stand in for the default waterfall
  while it is in use, and the colour of the browser's own bars (`--theme-chrome`).

### Decoders that are installed separately (`external/`, `owrx/dsdfme.py`, `owrx/scanner.py`)

`docs/integrations-plan.md` has the whole account: what was built, what was found when it was tried on
the air, what is not done. In short:

- **Getting them.** The receiver can use programs it does not ship. `external/` says which, pins the
  version of each as a submodule, and `external/manage.py` builds, installs, checks and removes them,
  in a container if the receiver has no room to build. See `external/README.md`.
- **DSD-FME as a demodulator** (the modes that start with `dsd`). It is fed demodulated FM, or, for
  signals that are modulated in phase, by how much the phase changed over the last symbol
  (`PhaseStep`): fed the former, it misread half of the bursts of a P25 phase 2 signal, fed the latter,
  one in a hundred. Who is talking is read from one line that DSD-FME is patched to print
  (`external/patches/dsd-fme`).
- **Following calls.** DSD-FME follows a call by telling the receiver that feeds it to retune. Here
  that moves the listener's demodulator within what the SDR receives (`RigControlEndpoint`,
  `DspManager.tune`), and the page is told (`tuned`). This works on the air, on a simulcast P25
  system whose control channel and voice channels lie within what one band of the SDR covers: the
  mode P25 Trunk QPSK on the control channel reads it, is taken to a voice channel when a call
  starts, decodes it with talkgroup and radio numbers on both time slots, and comes back. A system
  that has channels in two bands 85 MHz apart is followed only in the band whose control channel is
  on the air; what a scanner database lists is not what is in use.
- **P25 Phase 2** listens to a voice channel of a system without its control channel. The profile has
  to say which system it is ("P25 system"), and the signal has to be well above one step of the SDR's
  converter: gain mattered more than anything else.
- **Scanning.** Where calls cannot be followed, a profile can list the channels of a system ("Channels
  to scan"), and the receiver takes the listener to whichever has a call. It does not step through
  them: it sees all of them in the spectrum at once (`SpectrumWatch`), and `ChannelScanner` has the
  rules for where to be.
- **Zones** (`owrx/zones.py`, `ZoneBank` in `csdr/chain/bank.py`). The mode Zones listens to every
  channel of the zones a listener has switched on, all at once, so that nothing is missed while
  something else is listened to. A zone is a list of channels that the receiver keeps
  (`zones.json` next to the settings), made in the settings ("Zones") by hand or by import, and
  every channel has a mode: FM, AM, or digital voice by a decoder of DSD-FME per channel. Zones
  belong to no profile; the channels that lie in what the SDR receives are the ones that are heard.
  What a channel of a mode is made of is its `Kind`. The voice of all of them is mixed into the one
  stream of audio (`owrx/mixer.py`), and the page shows the zones and a line per channel.
- An analog channel is heard while somebody is on it: it has a gate that is keyed by how much there
  is on the channel, with a threshold in dB over the noise (`owrx/squelch.py`). The noise is what
  the quietest channel is at. The threshold is the listener's: the squelch slider means that in
  this mode.
- **What a listener makes of the zones** is theirs alone and kept by their browser
  (`htdocs/lib/Zones.js`, `owrx.zones.parseMix`): a touch picks a channel, and its zone is heard on
  what is picked only; the loudspeaker at the end of its line mutes one; and a mixer
  (`htdocs/lib/Mixer.js`, behind a button at the top while the mode is Zones) has a level, what
  mutes it and a share of the squelch for every channel, and for the sum turning down by how many
  are talking and a limiter (`owrx/mixer.py`). The mix is made on the receiver and comes as the one
  stream; most of what is set the bank is told while it runs (`ZoneBank.update`), and only other
  channels or another decoder take another bank.
- **Muting is one thing, done in two places** (`Zones.mute`): by the loudspeaker at the end of a
  channel's line in the list of its zone, and by "Mute" in its line of the mixer. It was a long
  touch on the line and nothing else, which nothing on the page said, and the mixer showed what was
  muted without a way to mute it or to get it back. The long touch still does it.
  - Both say it at once (`Zones.muted`), before the receiver has answered: a button that was
    touched and looks as it did reads as one that did not work. The receiver says it again with
    its next table.
  - A muted channel is still received. Its line goes on saying who is on it, and the part of its
    meter that shows how far it stands out of its noise goes on moving: that is what says that
    something is being missed. What is muted is its share of the mix (`ZoneBank._applyMix`).
  - What is muted is struck through, and steps back in the colour of what is read second. It is
    not dimmed, and neither is what mutes it: dimmed is taken for something that cannot be
    touched, and these are touched to get the channel back. A line that is not heard because
    others of its zone are picked steps back the same way and is not struck through.
  - The heading of a zone says how many are muted, on both pages, and "All" next to it gets all of
    the zone back. In the list the count has a place of its own, so that it is not what is cut
    short where many are talking.
  - A mute is forgotten when the page is loaded anew, as it always was. What is picked and what is
    set at the mixer is kept.
  - What was weighed and read for this, and what speaks against it, is in `docs/ux-notes.md`.
- **Slices.** Cutting a channel out of the band costs the same however narrow it is, so channels that
  are close to each other are cut out of a slice of the band that they share (`owrx/slices.py`
  decides which, among channels that are cut down to the same).
- How much is listened to at once is counted by cost: an analog channel is one, a decoder six, 48
  is the most (`owrx.zones.afford`).
- An automatic mode (channels from the bookmarks, demodulators only for what is on the air, the kind
  of signal recognised) has been looked into and not built; the plan has what was found.
- **Buttons, and the list next to DIG** (`button` of a mode in `owrx/modes.py`, `DemodulatorPanel.js`).
  A mode has a button if it does its work wherever one tunes to a signal of its kind. A mode that
  works in one place only, which one gets to by a profile or a bookmark, says `button=False` and is
  kept in the list, under "Digital voice", above the decoders: the DSD-FME modes, which took five of
  nine rows of buttons. Such a mode is still listened to in place of anything else, not next to it
  like a decoder. `devtools/modes_check.js` checks all of this in a real page.
  Zones is the first of the buttons (`DemodulatorPanel.render`): on a phone they are a row that is
  moved sideways, and the last of them is the furthest away. In `modes.py` it stays the last. That
  order is also that of the lists in the settings, whose first entry is what a new profile starts with.

### Gain while listening (`owrx/gain.py`, `htdocs/lib/Gain.js`)

- The gain of an SDR could only be set in the settings pages, per profile. Finding a good one meant
  going back and forth between two pages. The receiver panel now has a "Gain" section with one control
  per amplifier of the device, if the device says what its amplifiers take (the HackRF does:
  `getGainStageRanges` in its description) and the receiver allows it (`allow_gain_changes`, off unless
  switched on in the general settings).
- The gain belongs to the SDR, so a change is a change for every listener and for background decoders.
  That is why it has to be allowed, why it takes the magic key if one is set, and why every page is told
  the new gain and shows it. That it is everybody's is said where it is allowed ("Gain is global",
  under the switch in the general settings), not next to what sets it: there it was in the way.
- It is not written to the profile. It sits in the same layer of the source's settings as a center
  frequency that was changed from the page, and is dropped when the profile changes
  (`SdrSource.setGain`, `resetGain`). The running device gets it the way it gets a changed setting,
  without a restart.
- A request is fitted to what the stages take before it goes anywhere near the device: only known
  stages, only numbers, within range, on the step (`owrx.gain.fit`).

### How wide the band is, while listening (`owrx/samplerate.py`, `sample_rate_show` in `openwebrx.js`)

- How wide the band is that an SDR receives is its sample rate, which could only be set in the
  settings, per profile. The owner asked for it in the receiver. Where the receiver allows it
  (`allow_samp_rate_changes`, off unless switched on in the general settings), the page has a list
  of widths ("Sample rate"): under the list of profiles on the page of a desk, and with what moves
  the band on the page Tune of a phone.
- It is the SDR's, so another width is another band for every listener, whose demodulators all
  start anew for it, and more or less work for the machine. That is why it has to be allowed, why
  it takes the magic key if one is set, and why it is said where it is allowed ("Sample rate is
  global").
- It is not written to the profile. It lies in the same layer of the source's settings as a center
  and a gain that were set from the page (`SdrSource.setSampleRate`, `resetSampleRate`), and is
  dropped when a profile is chosen, the active one included. The device is told the way it is told
  when a profile changes, over the connection it is controlled by, without being started anew, and
  is told where to tune again after it (see "About external decoders" below for why).
- A band that is not as wide as its profile has it is no profile's, like one that was moved: the
  receiver says how wide the profile has it (`profile_samp_rate`) with every word about how wide
  the band is, and the list of profiles shows none then (`band_moved`).
- What can be chosen lies between the narrowest and the widest profile of the device
  (`owrx.samplerate.limits`). Beyond the widest, nobody has shown the machine to keep up: every
  listener's share of the work grows with the rate. Below the narrowest, a device may take a rate
  that it does not filter for, so that what is next to the band folds into it, and its description
  does not say where that begins. Between the two: the rates of the profiles, the single rates a
  device takes, and a short series (`choices`). A rate that the device does not take is refused,
  not rounded to one it does: that would be another band than the one that was asked for.
- A receiver whose profiles are all of one width has nothing to choose from, and the list is not
  there.
- When the width changes, the page clears what it has drawn, which was of another band, and shows
  all of the new one. What is tuned to stays if it is still inside. Where it is not, and the band
  may be moved, the page asks for the band to be moved first, by as little as keeps it inside
  (`sample_rate_changed`); where it may not, it goes to the nearest frequency inside, in the same
  mode (`address_within_band`). Tuned by its address to a frequency outside, the page had dropped
  mode and squelch with it.
- A list, and nothing that goes a step at a time: every change is a gap in what everybody hears.

### How wide a channel is (`owrx/widths.py`, `WideIfChain` in `csdr/chain/demodulator.py`)

- The owner asked what width each kind of signal and each band should start at, and for sensible
  maximums. A mode had one width wherever it was tuned (`owrx/modes.py`): FM 8 kHz, narrower than
  even narrowband FM is (11K0F3E), and far narrower than FM with 5 kHz deviation (16K0F3E). What
  was read for it, what other receivers start at, and what speaks against it are in
  `docs/ux-notes.md` ("How wide a channel is").
- **FM and AM take their channel at twice the audio rate** (`WideIfChain`). They ran at the rate of
  the listener's audio, 12000 per second for most browsers, and no filter can be wider than that.
  The channel is brought down to the audio rate right after it is demodulated, inside the
  demodulator, so that the AGC and the listener's audio run as before. The AGC of FM gets twice the
  gain to reach and to start from: what FmDemod puts out is half as large at twice the rate. Only
  where no decoder takes the channel at the audio rate (`ClientDemodulatorChain._wideIf`). The page
  lets their filter go as wide as the channel is (`Filter` in `Demodulator.js`).
- **A table of services** (`owrx/widths.py`) says what a filter starts at there, for the regions of
  the band plan where that is the rule: 16 kHz for FM with 5 kHz deviation (GMRS main channels and
  repeater inputs, the two wide MURS channels, marine, the weather radio, 800 MHz, amateur FM in the
  Americas), 12.5 kHz for FRS between the GMRS channels and for FM wherever nothing else is said,
  AM by service (aviation, CB, medium and short wave), broadcast FM 180 kHz. A single channel says
  more than a range, a narrow range more than a wide one. Digital modes keep theirs: narrower would
  want trying on the air with their decoders.
- The receiver sends a page what lies in its band (`widths`, with the bands). The page starts the
  filter at that width and follows when it is tuned into another service (`Demodulator.followWidth`).
  What a listener sets is kept by their browser for that service (`bp-<mode>@<service>:<mode>`),
  and two taps on "Bandwidth" put back the service's.
- **Zones** listen to an FM channel of a wide service wide (`kindOf` in `bank.py`). Its power is
  compared with the others' as if it were as wide as they are (`Kind.spread`): a wide channel takes
  in 2 dB more noise all the time, and was that much nearer to being opened by it. Channels of
  different rates share a slice of the band, which is as wide as the widest needs (`owrx/slices.py`):
  planned apart, the GMRS main channels and the FRS ones between them took two slices for one, and
  the bank 87 % of a core for 30 channels where it takes 73 % now.
- `devtools/ws_width_probe.py` shows on a running receiver that a channel is taken wide: the noise in
  a filter grows by 3 dB from 8 to 16 kHz where it is, by 1.8 where it is cut off at 12 kHz.


## Learned the hard way

**About phones**

- iOS touch identifiers: any number, negative included, never reused. A touch that iOS takes over for a
  gesture of its own may end without `touchend` or `touchcancel`.
- Over plain HTTP there is no `AudioWorklet` (it needs a secure context). The page falls back to
  `ScriptProcessorNode`, which runs on the main thread.
- The page of a desk on a phone: on a screen 433 pixels wide, the receiver panel covers two thirds of
  it, and a touch on a panel never reaches the waterfall, see-through or not. That is why a phone gets
  a layout of its own. A tablet still gets the page of a desk unless somebody chooses otherwise.
- A browser asks whether it may scroll once per touch, with the first `touchmove` after the finger has
  left the spot. Saying no there (`preventDefault` in a listener that is not passive) is the only way
  to decide it oneself; later it is too late, and `touch-action` leaves the judging to the browser.
- What does something when a finger comes down on it (`pointerdown`) does it to a finger that only
  came down to scroll. A button acts when it is let go.
- An iPhone zooms the page in when a field with text smaller than 16 pixels is touched.
- A finger is not a pointer that hovers. It is on the glass or gone, and when it goes there is no
  `mouseleave`, so whatever followed the pointer stays where the finger left it. A mouse event that
  the page makes from a touch also says that no button is down, so code that tests for a drag that
  way takes a dragging finger for a hovering pointer. Where behaviour hangs on hovering, ask where
  the event came from, not what the device has: `any-hover` answers for any input the machine has,
  and a laptop with a touch screen has both.
- The lists that open on a phone are drawn by the system and cannot be themed.
- Screenshots from `devtools/screenshot.js` are Chromium. They say nothing about Safari.
- CSS columns that are limited in height do not scroll: they grow more columns to the side. For a
  list in columns that scrolls downwards, use a grid and set its number of rows.

**About the page**

- What is told anew several times a second (the lines of the channels) has to stay the same
  elements and be given new text. Made anew each time, a touch that began on a line never ends on
  it, and nothing can be held.
- A long touch is `pointerdown` and a timer, on what holds the lines, not on the lines. A finger
  that moves is scrolling. The menu a long touch brings up comes after it and must not do it again.
- What takes the receiver a moment has to look like it on the page. The receiver says what it has
  (which zones it listens to, with every table of channels), and while that is not what was asked
  for, the page shows the difference: a button that looks done before the thing is done reads as
  a button that did not work.
- The sections that fold have a height that is cut off, which is how they fold. A section with a
  list in it needs a height of its own, or the list ends in the middle.
- Two panels that each fit do not fit together. Look at the page with everything open that can be.
- Characters outside of ASCII in a script are written by their codes. How they arrive in the file
  depends on what wrote it, and so does whether they arrive as codes: an editor that is handed
  `\u2212` may write the character it stands for. `test/test_phone.py` fails if one is in the
  scripts of the layout for phones.
- A sheet that says something new above its keys moves the keys, under a finger that is on its way
  to one. Keep the room for the longest thing it can say free from the start.
- A list (`select`) says that it changed only when something else is chosen than what it shows.
  For what it shows to be chosen again, it has to show something else first.
- The page of a desk gives many things their size by their id (`#openwebrx-sdr-profiles-listbox`). A
  rule without an id loses to that whatever else it names: look at what a thing measures in the page,
  not at the rule that was written for it. A list that was 27 pixels tall under a rule that said 52 is
  how this was learned.
- What is left when a number is taken away from what it was added to is not nothing. A move that
  the band had room for left a hundred-billionth of a hertz "past the edge", and the receiver was
  asked to move its band for it. Compare with the least that matters, not with zero.
- With a shadow of one pixel to each side on an element thousands of pixels wide, Chromium did
  not paint what lay beside that element. With borders in its place it did.
- Something that opens has to be seen opening where it is looked at. Behind the dots of the last
  line that could be seen, the mixer opened below the page, and the touch seemed to do nothing.
- A list (`select`) has a margin of its own. One that is as wide as a section that folds (which cuts
  off what is too tall, and so scrolls what is too wide) gives that section a bar to scroll sideways.
- A rule that names a special case outweighs every rule for a state that comes after it. On a phone
  the rule for a line of a channel named the two columns that a zone of more than ten is shown in,
  to outweigh what the page of a desk says of those, and outweighed with it the rules for a channel
  that somebody is on: in such a zone nobody was ever marked. Give a rule the weight it needs and no
  more, and look at every state in every arrangement there is.
- What is dimmed is taken for something that cannot be touched, and text at half strength is below
  what can be read by many. What has to be touched to get something back is not dimmed: it steps
  back in the colour of what is read second.
- Every word of the receiver about its configuration starts the demodulator of the page anew
  (`setCenterFrequency` in the handler of `config`), whatever the word is about. What only puts
  something on the page back to what is set is sent as a message of its own (`samp_rate`).
- A function that is declared at the top of a script belongs to `window`, and whoever calls it by
  name gets what is there at that moment. That is what lets `Phone.js` run after such a function, or
  stand in for it, without the script it is in being touched.
- Where a pointer is, `offsetX`, is counted from the element it landed on. After the band has
  moved, the canvases of the waterfall that were drawn before lie to the side, and a tap there tuned
  to where that canvas had been. Count from what the position means something in: the container,
  `clientX` less its left edge.
- There are two such things, and they are not the same one. Which frequency is under a pointer is
  counted from the left of the canvases, which are as wide as all of the band (`get_relative_x`,
  `UI.getFrequency`). Where on the screen a zoom holds something still is counted from the left of
  the window, which is where the band begins on the screen (`zoom_at`, `zoom_center_where_calc`,
  `waterfallWidth`, the width of the body). Once anything is zoomed in the canvases begin to the
  left of the window: measured on the receiver at level 5 of 13, a thousand pixels to the left of
  it. Taking the one for the other reads as a bug in the other direction, and the fix for it would
  have made the pinch zoom about a place three screens to the right.
- A fader that counts its stops from its least value puts every stop off the grid of its step when
  the least is not on it: 8 kHz came out as 8.1 once the step was 250.

**About the server**

- The settings of an SDR are layers, and only what differs when a layer changes is told to those who
  listen for it. Switching to a profile that has the same value as the one before tells nobody
  anything about that value, and what lies over it (a center that a listener has set) stays.
- Stored settings (`settings.json` in the data directory) override `defaults.py`. A receiver that has a
  theme set keeps it when the defaults change.
- With a squelch level set and nobody transmitting, the server sends no audio at all. That is not a bug.
- Stream size: waterfall lines per second times half the FFT size in bytes when compressed, plus audio.
- The first client of a stopped SDR waits for it to start inside the handshake, on the thread that
  reads its WebSocket. Messages it sends in the meantime are handled afterwards.
- The chain of a connection is built with its first demodulator by its constructor, not by
  `setDemodulator`. What `setDemodulator` sets up for a demodulator has to be set up there as well:
  the first FM of every connection stayed narrow until its mode was set again.
- A test that fails one time in three after a change is a finding, not bad luck. The one of a zone
  that holds a channel open did, when that channel became wide: its noise was the cause.
- Lines to look for in the log: `websocket connection from … closed after … : <reason>`,
  `arrived in more than one piece`, `is not keeping up, skipping waterfall data`, `client <addr>: …`
  (reports from the page).

**About external decoders**

- A decoder that prints text for people prints it differently for every protocol. Before parsing that,
  look for one place in its source where it composes the same thing uniformly, and print that.
- The SDR's control port (`-c` of the connector) serves the receiver and nobody else. Other connections
  wait and time out. Settings of a running SDR are changed through the receiver's properties.
- What the connector's process was started with (`ps`) is not what it is tuned to after a change of
  profile: it is retuned, not always restarted.
- "20 dB over the noise" in a spectrum that keeps the strongest value says little. Measure the signal
  itself (`devtools/lab/fsk_eye.py`) before blaming a decoder, or a decoder's input.
- Files in `/dev/shm` on the receiver's machine disappear when the last session of their owner ends.
- A script that lies outside of the checkout imports the receiver that is installed as a package, even
  when run from inside the checkout. Set `PYTHONPATH` to the checkout.
- What is local to the receiver stays out of this repository: frequencies, names and numbers of the
  systems around it say where it is. They belong in the receiver's settings and in its zones, which
  are kept in its data directory. `.gitignore` keeps `zones.json`, zones that were written out, and
  a directory `local/` for anything else that is one's own out of the repository.
- That goes for examples, too. A frequency in a test, a placeholder or a comment has to be one that
  is the same everywhere (a channel of the handheld radio bands, a nationwide calling channel) or
  made up. The ones that come to mind first are the ones that were last worked with, and those are
  somebody's. Search what is about to be committed for them.
- dsd-fme does not leave when asked to terminate while it waits for input; it leaves when its input
  ends. Stopping it by closing its input takes no time; waiting for it to honour the signal took three
  seconds per decoder.
- The page clears its metadata panels every time it sets its mode, and it does that more than once as
  it starts. What a panel needs to know has to be sent again, not once: send the whole state on every
  change and every few seconds, and let the page show what it is sent.
- What this does has to work with any SDR. What a particular SDR can do better belongs behind its
  source (`owrx/source/`), where the rest does not see it.
- A device may place its oscillator by the rate it samples at. A HackRF Pro that was given
  another rate and nothing else received everything 2 MHz off afterwards, a quarter of the new
  rate, until it was tuned anew. A change of profile had hidden that: there, where to tune
  follows the rate as a word of its own, unless two profiles have the same center. A running
  device is told where to tune after every new rate, whether that has changed or not
  (`ConnectorSource.onPropertyChange`).
- Told the frequency it has, that device does nothing, so telling it again is not tuning it anew:
  the first fix for the above did just that and changed nothing. Told a frequency one hertz to
  the side and then its own, it was right, at once. Which of the three (the receiver's
  connector, the driver, the device) leaves out a frequency that has not changed was not found
  out; that it is left out was measured.
- Nothing said that anything was wrong in either case: the band was as wide as asked, the audio
  ran, every check of the page passed. It was found by looking at where carriers that are there
  all the time stood before and after. A change to what a device is set to is checked on what the
  device receives.
- What the description of a device says it takes is not what it does well. The HackRF takes
  sample rates from half a megahertz, and its maker advises against less than 8 MHz: the filter
  before its converter is no narrower than 1.75 MHz, and at a low rate what is next to the band
  folds into it. What the profiles of a receiver have is what somebody has tried there.

**About the DSP library (csdr, pycsdr)**

- Every stage that cuts something out costs in proportion to the samples per second that go into it,
  not to what comes out. The filter is the larger part, and it is the longer, the narrower its
  transition. Measure before assuming (`devtools/lab/stage_cost.py`).
- `Squelch` passes an eighth of a second as it starts, whatever its level, and then a third of a
  second of silence: it treats its start like the end of a signal. It reports the power of every
  block, open or closed. A level of exactly 0 means open. When it starts is when the first samples
  reach it, which with many channels on a busy machine is well after it was set up: count from
  what comes out of it.
- `NfmDeemphasis(8000)` has coefficients of 1e11 and puts out garbage. 12000 and up are fine.
- An FM channel that is open with nobody on it is noise at full level, louder than speech. What
  opens it has to be keyed by what is on the channel, not by its audio.
- "What half of the channels are below" is not the noise where most channels of a bank carry
  something. Take the quietest, and try a bank that is mostly busy: weather radio is one.
- A `Selector` takes a sample rate that is not a whole number, which a slice of the band usually has.
- A profile's own squelch level ("initial squelch level") is sent by the page in whatever mode it
  starts. A demodulator that does something else with squelch has to expect a level that was meant
  for one FM channel.
- After the service is restarted, the SDR is on its first profile again, not on the one it was on.
- What a mode puts out decides which parts of the chain behind it are there at all
  (`csdr/chain/clientaudio.py`). A mode that puts out something no other mode does (analog channels in Zones:
  whole numbers at the rate the page takes) runs through code that nothing has run through before.
  Noise reduction ended its audio. Try the controls of the panel on a new mode, not only the mode.
- The service takes the time zone of the machine when it starts. Its log has the old one until then.
- `Agc` counts its attack, its decay, how long it holds and how far it looks ahead in samples, and
  pycsdr takes nothing but its own four profiles (`AgcProfile`). Run at another rate, a chain has
  another AGC. Change the rate before the AGC, not after it.
- `FmDemod` puts out how far the phase turned in a sample, divided by pi: half as much at twice the
  rate, for the same signal.
- Channels whose noise is compared (`owrx/squelch.py`) have to be compared per hertz. A channel that
  is wider than the others is the noisier all the time.

**About the machine a receiver runs on**

- A deployment by `git fetch` from a bundle leaves a pack in the checkout every time. On a small
  disk that fills it: `git gc --prune=now` after fetching. With no room left to do that, copy
  `.git` to memory (`/tmp`), collect there, copy back.
- A settings page can be tried without touching the receiver that runs: a second one on another
  port, with a configuration file of its own (`openwebrx.py -c FILE`: data directory, port) and no
  SDR in its settings. A file `./openwebrx.conf` does not do it: `/etc/openwebrx` is read after it.

**About the tools**

- Calling `wsl.exe` or `ssh` from Git Bash: `$variables` and `$(…)` inside a quoted command are expanded
  on the way. Put anything of that kind into a script file. `MSYS_NO_PATHCONV=1` keeps `/mnt/…` paths
  from being rewritten.
- Backslashes do not survive several layers of quoting either. Use forward slashes in Windows paths.
  A script that is handed to an interpreter through the shell loses one of every two: keep them
  out of such scripts, or write the file with a tool that takes it as it is.
- `tar -cf C:/...` takes `C:` for another machine. Write to standard output and redirect.
- A command can only be so long: on Windows 32 thousand characters for all of it. A script that is
  handed over as text (`--eval "$(cat script.js)"`) stops working the day it has grown past that.
  `devtools/screenshot.js` takes the name of the file (`--eval-file`).
- `pkill -f something` over ssh also matches the shell that runs it, if its command line has the word.
- `grep` stops at the first line it takes for binary and says so on a channel that is easy to miss. A
  log that ends early may not have ended: `grep -a`.
- A panel of the page of a desk opens with a transform (`toggle_panel`). What is measured of it
  while it opens is scaled, and its lines have no height: wait until it has opened.
- A script that replaces what stands between two places in a file takes with it everything that
  has been put between them since. A file that still parses is not a file that still has its
  functions: compare their names before and after.
- To commit a part of what has changed in a file, write the file as it is to be after that commit
  and add that. Cutting the hunks out of a diff without context (`git apply --cached
  --unidiff-zero`) puts lines that are only added in the wrong place as soon as a hunk before them
  is left out, and says nothing. Read what is staged before committing it.

**Seen in upstream code and left alone**

- `owrx/dsp.py`: `stopDemodulator()` and `stop()` can run at the same time when a client leaves while
  its mode changes (`'NoneType' object has no attribute 'stop'`). Harmless so far.
- `htdocs/openwebrx.js`: `frequency_container.on("wheel", canvas_mousewheel, false)` passes arguments
  jQuery does not understand that way, so the handler is never called.
- `owrx/connection.py`: "other side must have closed connection" is logged several times for one client.
- A reconnecting page backs off for up to 512 seconds, and does not reconnect when it becomes visible.
- `owrx/connection.py`: a fifth connection from one address within ten seconds fails. The check for
  robots reads `self.stack` before it exists (`if self.robotAlert >= 30 and self.stack[...]`), the
  constructor raises, and the connection never finishes its handshake.
- `owrx/wifi.py` logs an ERROR on every start of a machine without `nmcli` ("Failed to get connected
  SSID"). Nothing else comes of it.
