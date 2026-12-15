# How the page is designed, and what that rests on

Notes on the look and the handling of the receiver page: what was asked for, what was weighed, what was
read, what was decided, and what is not known. `CLAUDE.md` says what has been built and `roadmap.md`
what comes next; this says why a control is the way it is, so that the next one can be decided the same
way and nobody has to read the same things twice.

Keep it current. Every decision about how something looks or is handled gets an entry under
"Decisions", with its date, and what was read for it goes into "Sources" with how it was read. A
decision that is changed later is not rewritten: what changed and why is added to it.

How something was read is said with every source:

- **read**: the page itself, by a reader that was sent to it for this, with the words taken from it.
- **read twice**: read again by a second reader, to check what the first one reported.
- **second hand**: a forum, a magazine, or the excerpt a search shows of a page that could not be opened.

What comes from memory and was not checked is not a source and is not in here as one.

## How to go about it

The bar for all of the band is what the owner called great, so this is how it came about, written down
to be done again:

1. **Say the problem as what a finger cannot do.** "With both off I can only select within the view I
   already have", not "add a scroll bar". The cause was one line long: a drag on the scale tunes, so
   nothing was left that pans.
2. **Lay out three or four ways that differ in kind**, not in colour, and draw each at the size of a
   phone before judging any. Here: a strip that is dragged; a bar of the whole with a window; something
   like a dial; the first with the second under it.
3. **Read before choosing.** Three kinds of sources, each for its own question: studies and guidelines
   (what is known about how people handle such a thing), programs of the same kind (what a listener
   will expect), and programs of other trades that have the same problem (editors for audio and video,
   instruments, charts, maps), which is where the best-worked answers usually are.
4. **Have the reading done with the question open.** A reader that is told what is hoped for finds it.
   Ask for the exact words and the address of every claim, for what could not be read to be said, and
   for the two strongest arguments against whatever it recommends.
5. **Choose by what the reading says and by what is particular here**: a phone, often one thumb, a
   screen 390 points wide, and a receiver that several people listen to at once. Write down what
   speaks against the choice.
6. **Take the details from the complaints.** What users of other programs complain about is the best
   list of what to avoid: handles that merge, a window that shrinks to nothing, a mark that cannot be
   seen in a dark theme.
7. **Build it out of what the page has.** The strip is the waterfall's own element, empty, so a drag, a
   pinch and a touch on it do exactly what they do on the waterfall, by the same code.
8. **Check it with scripted fingers** (`devtools/phone_check.js`), look at it at the size of a phone,
   and say what a real phone has not confirmed. Chromium says nothing about Safari.

## What the page holds to

Each of these has decided something already. The numbers are sources, at the end.

- **What can be moved says so by being cut off at the edge and by moving under the finger.** Dots are a
  weak sign, arrows are easily missed, and a grip is read by fewer people than its designers think
  [1][2][3][4][5]. Something that looks complete is taken to be all there is [2].
- **A second view of the whole is liked and is not faster.** On a desk four in five preferred having
  one and were no quicker with it; on a small screen people were quicker without, and did not prefer
  it [7][8]. It costs room and the effort of bringing two views together [6]. So it is a choice, it is
  thin, it shows marks and not a small copy, and the two views move together at once [6][7].
- **Whatever takes two fingers or a drag can also be done by one touch** [9][10].
- **What is touched is 44 pixels or more** where it stands alone; 24 is the least that is allowed, and
  what is chosen by where it is touched (a slider, a bar) counts as one thing to touch [11][12][13][14].
- **The same input does not mean two things where a slip reaches somebody else.** Where it has to, it
  starts from the common meaning every time, never from what it was left at, and what it means now is
  shown in two ways [15][16].
- **What reaches other listeners is not done as a side effect.** What somebody asked for by name is done
  at once. What would follow from something else they asked for is offered, with what it would do, and
  takes one more touch [17][18][19][20].
- **What cannot be done as asked is answered with what can be done**, next to what was entered, and
  what was entered stays [21][22].
- **Keys do not move under a finger.** Room for what may be said is kept free beforehand.
- **What is on is filled, never sunk, and says so a second time somewhere else.** Of two options, the
  filled one was taken for the one that is on by all but one in a hundred, and the one that looked
  pressed in by one in six [88]. A button that only lights leaves open whether it says what is so or
  what a touch will do [86], and a mark on the screen by itself does little against a state that has
  been forgotten [98]. So the name of what is switched changes too, and a heading counts.
- **What can be touched is not dimmed.** Dimmed is how every guideline that was read shows what cannot
  be used, and the rule for how well text has to stand out makes an exception only for that:
  "visible but not currently operable" [89]. What steps back does so in the colour of what is read
  second, and what gets it back stays as it is.
- **What is not seen is not found.** Where a hidden gesture was the only way to something in
  Apple's own programs, about half of those who use an iPhone daily did not know the thing existed;
  those who knew the gesture used it first [95]. So a gesture is a second way, never the only one
  [92], and the first way is something that is seen.
- **A label is a word or two, and the word the trade uses.** A switch is named for what is there when it
  is on, and reads right with "on" or "off" after it. Words made up for the occasion are skipped by
  readers [23][24][25][26][27][28].
- From the owner, not from reading: **few words on a page of controls**, and a caution stands where
  something is allowed, not where it is used. **What belongs to something looks it**: set in under its
  switch, or enclosed with its line. **Motion is fast** (150 ms) and only shows what opened. **Nothing
  imitates a piece of equipment.**

## Decisions

### Tags on bookmarks, and switching sets of them off (2026-12-15)

**Asked:** "Can we create groups of bookmarks? Similar to zones like GMRS, Business, and if so, what
would be a wise way to group them? The idea being that groups can be switched off so they don't
appear until switched on. Or would that cause too much clutter and confusion?" Then, having been
told what multi-membership would mean: "Tags for bookmarks sounds like a good way to do it because
then some could have multiple tags and if all tags are set to hidden then it hides the bookmark."

**The numbers:** this receiver has 222 bookmarks, 133 of them in the band of one profile. At the
widest view they are one flag over the scale. With the two sets that nobody listens to switched off
(the repeater inputs, and the channels that were heard but are in no database and are named by
their frequency), 99 of 133 go and the one flag becomes two. So switching sets off thins the band
but does not undo the crowding: of what is left, 64 are still business channels inside four
megahertz. The two are different problems, and this is not the fix for the second.

**Weighed:** (A) one group per bookmark, chosen from a list, as a field like its name. (B) Tags,
several per bookmark, switched off by the listener. (C) No new field: the group is the file a
bookmark came from, which the receiver already keeps several of. (D) No groups; a text filter over
the list, which the page of a desk already has as a search. (E) One bit per bookmark: show it at
every zoom, or only when zoomed in. (F) Reuse the zones, which already are named lists of channels
that a listener switches on.

**What others do:**

- Gqrx has exactly this: a bookmark carries tags, and 2.17 changed the panadapter to draw only the
  bookmarks of the tag groups that are active [158]. Its scanner takes a list of tags to visit.
- SDR# keeps one group per entry, shows one group at a time rather than any set, and remembers
  which was chosen; names on the spectrum come and go between versions and forks [159][160].
- Scanners (Uniden and the like) have systems and departments inside a favourites list, each of
  which can be "avoided"; there, avoided means not listened to, not merely not shown.

**What the reading says:** nothing was found that tests either rule. The rules that decided it are
the ones already in this file: a status that is no longer true is worse than none, what is dimmed is
taken for something that cannot be touched, and one way must not mean two things.

**Decided:**

- Tags, several per bookmark, and the rule the owner stated: a bookmark is drawn while any of its
  tags is drawn, so one disappears only when nothing on the page wants it.
- Nothing is tagged by hand that need not be. A bookmark that says nothing about itself is tagged
  from where it is in the band plan (`owrx/tags.py`), reading the most particular allocation that
  holds it and answering by the mode only where no allocation says anything.
- **One derived tag, never two.** Under the rule above, a tag switch does nothing to a bookmark that
  carries a second tag that is still on: tag the repeater inputs both "GMRS" and "GMRS input", and
  switching the inputs off leaves all of them on the band. A switch that does nothing reads as a
  switch that is broken. So the derivation hands out one tag, and the inputs are "GMRS input" and
  not "GMRS". Several tags are for what really belongs to two things, set by hand, where either one
  is reason enough to draw it.
- Derived tags are not stored. The band plan may say something else of a frequency tomorrow, and a
  tag that was derived once would then be wrong and stay wrong.
- Which tags are off is the listener's own and kept by their browser, like what they have picked and
  muted. The bookmarks themselves stay the receiver's.
- What is switched off is said with a count where bookmarks are read, so that a thin band does not
  read as a receiver that lost them, and there is an "All" that brings everything back, which is the
  word the zone headings already use for the same job. A tag that is off is struck through and steps
  back in the colour of what is read second; it is not dimmed, since it is what is touched to get
  the bookmarks back.
- Searching looks through the ones that are switched off as well and says which tag has them, and
  that is what switches the tag back on: a search that finds nothing because of a switch somewhere
  else is worse than one that says where the thing is.
- The scanner visits what is drawn. What is seen is what one expects a scanner to step through.
- On the page of a desk the switches are a step away, behind the line that says how many are not
  drawn, because the section they stand in already runs off the bottom of a window 800 pixels tall
  before anything is added to it. On a phone they are a chip each, over the list of the bookmarks.

**Against it:**

- The count of what is not drawn is not on every page of the phone layout. It is in the list of the
  bookmarks and on the button that opens that list, the way a zone says how many of its channels are
  muted; from the page Tune, nothing says that the band is missing anything. The alternative was the
  top bar, which is for what is listened to.
- "One derived tag" means there is no single switch for "everything GMRS, inputs included". Two
  switches do it.
- A listener who switches a tag off and comes back a week later finds a band with holes in it and
  the reason three touches away. The count is what has to carry that, and it is small.
- The word "tag" is already used in this code for what the band plan hangs on a band. They are
  different fields on different things, and nobody sees the band ones.

**Not built:** no colour per tag, as Gqrx has, because the phosphor themes are one colour. No tag
field in the dialog that adds a bookmark from the receiver page: what a listener adds in their own
browser is tagged "Mine". Nothing was done about the flags that still join into one at a wide view;
that is its own job.

### Moving the band with nothing of it shown (2026-12-08)

**Asked:** with the waterfall and the spectrum both off, there was no way to see other parts of the
band, or more or less of it. "Make that space something that will allow me to move like a dial or maybe
extend the lines on the freq meter so it is clear the spectrum can be manipulated."

**Weighed:** (1) the scale carried on as a strip that is moved, pinched and touched; (2) a bar for all
of the band with a window on it for what is seen; (3) a strip that tunes by steps when it is moved, like
a dial, without showing the band; (4) the first with the second under it, as a thin bar.

**Read:**

- Content that is cut off at the edge and moves under the finger is what says "this scrolls". In the
  words of [1]: "The illusion of continuity, created by half images or text that look like they are
  continued beyond the vertical edge of the screen, is a strong carousel cue", and "Dots are generally
  weak signifiers" (both read twice). That is for the first way and against the third, which has
  nothing that is cut off, and which tunes where the problem was that nothing pans.
- A view of the whole is liked for knowing where one is, and has not been shown to make anything
  faster [6]. At thirty times the width, a window on a bar of 300 pixels is 10 wide.
- No SDR program and no editor for audio or video that was looked at had a bar of the whole on a touch
  screen: they move their content directly and zoom with two fingers.
- A drag and a pinch each need a way that is a single touch [9][10]. The example the standard gives is
  this one: "As a single-pointer alternative, the map also includes plus/minus buttons to zoom in and
  out" [10].
- No study of controls made like a ruler was found, for or against.

**Decided:** the fourth. The strip is what is moved, because it looks like what it is. The bar is thin,
says how much there is to either side, and what is seen on it is never narrower than a finger (40
pixels), however far in the view is. It is moved from anywhere on it, without handles; a touch beside
what is seen brings it there; the buttons at its ends are the single touch that a pinch needs.

**What went wrong on the way:** a shadow of one pixel on an element thousands of pixels wide kept
Chromium from painting what lay beside it; and what is left when a number is taken from what it was
added to is not nothing, which had the page ask the receiver to move for a hundred-billionth of a hertz.
Both are in `CLAUDE.md`.

### The bar as something that stays: "Overview" (2026-12-08)

**Asked:** "Make the bar a switchable option that can stay on all the time. I like it so much I want it
with or without the spectrum and waterfall." A name was asked for too: "Universe", as one audio
program has it, "doesn't make as much sense here since it has essentially no beginning nor end".

**What others call it** (the table further down has all of them). In tools for audio the word is
"Overview" in six (Ableton Live, Cubase and Nuendo, WaveLab, iZotope RX, Sound Forge, Logic) and
"Navigator" in five or six (REAPER, Reason, Audition, WaveLab's montage, SONAR). "Universe" is one
vendor's word, "Summary" another's. Outside of audio, oscilloscopes say "Zoom Overview", maps "overview
map", chart libraries "navigator" or "range slider", code editors "minimap". In writing about
interfaces it is "overview and detail" [6]. No SDR program that could be checked has such a bar under
any name, so there is no word of the trade to keep to or to break with.

**Decided: "Overview".**

- It is the commonest word for this in the tools the owner comes from, and the commonest overall, and
  a label is to be the word people have met [23][25].
- It is a noun for what is shown, as a switch is to be named [26][27], it reads right with "on" and
  "off" [24], and it stands well next to "Waterfall" and "Spectrum", which are names of the same kind.
- It does not claim what "Universe" claims. An overview is of what there is to see. The nearest
  relative is the oscilloscope, where what is recorded is a piece of a signal that has no end, the way
  the band is a piece of the spectrum, and there it is the "Zoom Overview", which "shows the entire
  waveform record" [39].
- Set aside: "Navigator" names a purpose, not what is seen, and in most of those programs is a window
  of its own. "Minimap" promises a small copy of the content, which this is not, and is the word of
  another trade. "Band scope", "Panorama" and "Wideband" mean other things in radio. "Band bar" names
  a shape and is made up.

**The switch means what it says** [24]. Before, the bar came by itself when nothing of the band was
shown. A switch that reads "off" with the bar on the screen would contradict itself, so now it is one
thing: on, the bar is there whatever is shown; off, it is not, and with nothing shown the scale carried
on is still there to move the band by. It is kept by the browser.

**On unless switched off, which the reading does not settle.** For "off": on a small screen people
were quicker without an overview and did not prefer one [8]; an overview takes room that could be
detail [6]; most people never change what they are given [29]; Cubase, Pro Tools and OpenLayers start
without theirs. For "on": on a desk four in five preferred one [7]; what was tested were windows that
took a good part of the screen, not a strip of 40 pixels, and nobody has measured that; this bar also
carries the only buttons on the first screen that make the view wider and narrower, which a pinch has
to have [10]; and before this, with nothing shown, it was always there. It is on. With the waterfall
shown it takes 57 of about 200 pixels of it on a phone held upright. If listeners turn out to switch it
off, the default is one word in `Phone.js`.

**Where it is:** under the waterfall and over the controls, where it was. No study was found that
compares above with below. Editors for audio put theirs above, what grew out of a scroll bar is below.
Below, the hand that moves it does not cover what it moves [12].

**Not taken over from others, and why:**

- *Handles at the ends of the window to zoom by* (Cubase, RX, Sound Forge, Reason, chart libraries).
  They are what people complain about: "both ends of it merge into one and it's hard to grab, even on a
  large monitor" [38]; 7 pixels wide in one library and 6 in another [41][42]. The buttons at the ends
  of the bar do it, and a pinch on the waterfall.
- *Dragging up and down to zoom* (Ableton). On a page that scrolls and folds up and down, that is
  taken already.
- *Two touches for all of the band* (Ableton, RX). The button for wider gets there, and two touches
  would hold up the one.

**Thought of, not built:** marking on the bar which channels are in use, since marks of what is looked
for made searching quicker on a phone [43]; a pinch on the bar itself, so that both views are handled
alike [7]; letting touches a little above and below the bar count.

### What the two layouts are called: Mobile and Desktop (2026-12-09)

**Asked:** "Name the layouts Desktop and Mobile instead of desk and phone".

**What was there:** the list "Layout" offered Automatic, Phone and Desk, and the address took
`?layout=phone` and `?layout=desk`. Those are the words this work was done in: a page for a desk, a
layout for phones.

**Decided:** on the page they are Mobile and Desktop, and the address takes `?layout=mobile` and
`?layout=desktop`. The old names are still understood, wherever they come from: a browser that chose
one before reads as the same choice, and a link somebody kept still opens what it opened
(`Phone.NAMES`). A name a listener chose is not worth breaking, and nothing says on the page what
the old words meant.

**Why:** Mobile and Desktop are what people call the two, whatever they are holding. The layout is
for a small touch screen, which a phone is the usual one of but not the only one, and the other is
for a pointer and a large screen, whether or not it stands on a desk. Phone and Desk also name the
furniture rather than the thing, and they read oddly next to Automatic, which names a rule.

**What speaks against it:** the code keeps the old words, since `Phone.js`, `phone.css` and the
prefix `ph-` are in several thousand lines, in tests and in these notes, and renaming them changes
nothing for anybody who reads the page. So two names for one thing live side by side, which whoever
works here has to know; `CLAUDE.md` says it where the layout is described.

### What follows a pointer, where there is no pointer (2026-12-09)

**Reported:** "when I scroll the spectrum with 'show pointer frequency' enabled, the frequency overlay
stays open when it shouldn't and covers part of the UI". The switch for it could not be found in the
layout for phones, so it was switched off from the page of a desk.

**What was there:** upstream shows the frequency beside the pointer while it hovers over the band
("Show pointer frequency", `UI.toggleCrossFreq`). It hides it when a button goes down and when the
pointer leaves. The layout for phones makes mouse events out of touches, and such a mousemove says
that no button is down, so a finger that moved the band dragged the display along with it, over
whatever lay under it. A finger that goes up is no mouseleave, so what the finger had been dragging
stayed on the page, in the way, with nothing to put it away.

**What was measured** in the page on the receiver, with scripted fingers: a finger down showed
nothing, a finger moved showed the frequency and kept it under the finger, and a finger lifted left it
where it had gone up. The switch is in the page in that layout but never shown.

**Ways:**

- A finger never shows it: it belongs to a pointer that hovers, and there is none here.
- Show it under the finger while the finger is down, and take it away when the finger goes.
- Ask the browser whether the device can hover (`@media (hover: none)`) and switch the whole thing off
  where it cannot.
- Leave it as it is and put its switch into the layout for phones, so that it can be put away there.

**Decided:** the first. What was made from a finger is known to be (`touch_made_mouse`), and such an
event does not show it; a button that goes up hides it as one that goes down does, so nothing is left
on the page that no pointer is on. A pointer that hovers has it as before.

**Why not by what the device has:** what matters is where the event came from, not what is plugged in.
A tablet with a mouse and a laptop with a touch screen have both, and the media features cannot say
that the pointer at hand is one that cannot hover: `any-hover` answers for any input the machine has
[155], a laptop with a touch screen and a trackpad has been seen to answer `none` to both [156], and
the group that writes the standard says as much, with a query of their own proposed for it and not
there [157].

**What speaks against it:**

- The switch is on the page of a desk only, and now has no effect for somebody who works that page
  with fingers alone, on a tablet. It says "pointer", and there is none; nothing on the page says
  that, which is the cost.
- Somebody might want the frequency under the finger while placing it. The layout for phones says
  what is tuned to at the top, and a tap tunes, so what the finger is on is read there a moment
  later. A display under the finger is also under what it points at, which is what the owner saw.
- The switch is still not in the layout for phones. It is left out, since nothing a finger does can
  bring the display up now.

### Where the buttons of the zoom zoom: about what is tuned to (2026-12-09)

**Asked:** "When zooming in via the "+" key on the overview bar, I expect to zoom centered on the
selected frequency." Then, of the two ways that were read: "Do it the way kiwisdr does."

**What was there:** the plus and minus at the ends of the bar zoomed about the middle of what was
seen, as a map's buttons do (the example the bar was built from [10]). The plus and minus on the
page Display used the page's own zoom, which keeps what is tuned to where it lies in all of the band,
and drifts a little with every step. Two ways on one page, and neither was about what is listened to.

**What others do** (a table further down has them):

- KiwiSDR's buttons keep the passband where it is on the screen while it is seen, and zoom about the
  middle of what is seen when it is not; its wheel zooms about the pointer [153].
- SDR++ puts what is tuned to in the middle whenever its zoom changes, in and out: "center vfo on
  screen" [151].
- Audacity: "Zoom In and Zoom Out commands will attempt to keep the editing cursor position, or the
  selection, centered in the track display" [154].
- Gqrx zooms about the middle of its plot, and has buttons of their own to bring what is tuned to
  ("Demod", "Center plot on filter offset") or the middle of the band ("Center") into the middle [152].
- Maps zoom about the middle of what is seen [10]. A map has nothing that is selected, so the middle
  of what is seen is all there is to zoom about.

**Decided:** KiwiSDR's way, which the owner chose of the two. Both buttons of the bar, and those of
Display, zoom about what is tuned to, and it stays where it is on the screen, so that nothing jumps
as the view gets wider or narrower. Where it is not seen at all, or nothing is tuned to, the middle
of what is seen stays in the middle, as before. A zoom never moves the band, which is everybody's:
near an edge of the band what is seen stops at the edge, and what is tuned to moves on the screen
with it. The bar still moves what is seen anywhere.

**And the pinch zooms about the fingers** (2026-12-09, after the owner tried it): "Sometimes I see
activity on a frequency I don't have selected, and when I pinch zoom in to check it out, I get
snapped back to the active channel, and I lose my place in the spectrum." It was said above that a
pinch zooms about the fingers; it did not. The pinch used the page's own `zoom_set`, which puts what
is tuned to where it lies in all of the band, so a view that had been taken somewhere else was
fetched back to what is listened to, at the moment when the eye was on something else. Now the
frequency that is under the middle between the fingers stays under it (`zoom_at`), as the wheel has
always zoomed about the pointer. So the two kinds of control answer the two kinds of want: the
buttons are about what is listened to, the gesture is about where the hand is. This is KiwiSDR's
split as well (its wheel zooms about the pointer) and what every map does.

**Why not in the middle, which was built first:** it jumps. What is tuned to is somewhere on the
screen, and the first press moves it to the middle, which is a move nobody asked for; the presses
after it move nothing. Keeping it where it is makes every press the same, and the band is where the
eye left it.

**What speaks against it:**

- Somebody who has moved the view to look at something else, and zooms to see it better, is not taken
  to what they listen to: the middle of what is seen is kept instead. SDR++ and Audacity would bring
  it back. Here the bar is the way back.
- What is tuned to is not brought into sight by a zoom at all. There is nothing on the first screen
  that does that; the bar shows where it is (a line on it), and a touch there goes.
- Near an edge of the band it cannot be kept in place, so the one case where the view is already
  against a stop behaves unlike all the others.

### Saying where the middle of the band is to be: "Center" (2026-12-08)

**Asked:** "figure out the most intuitive way to explicitly set the center frequency. Maybe clicking
the freq at the top should have a button for it?"

**Weighed:** (a) a switch at the top of the keys for a frequency, "Tune" or "Center", for what the
number is; (b) a readout of the center next to what moves the band, which brings up keys of its own;
(c) no center at all: a frequency outside of the band moves the band, at once or after one more touch;
(d) several of these.

**What others do** (table further down). Four patterns:

1. *Two readouts*, one for what is tuned to and one for the center: HDSDR ("LO" and "Tune"), CubicSDR,
   RF Analyzer, SDRangel. Plain, and HDSDR's pair is known to confuse people who are new (second hand).
2. *One readout and a mode* that says whether the band follows it: SDR++ (Normal, Center), SDR# (Free,
   Sticky, Center), Icom (Center, Fixed, Scroll), Yaesu (CENTER, CURSOR, FIX).
3. *The band follows by itself* when a frequency outside of it is entered: SDR++, Gqrx, CubicSDR, RF
   Analyzer, SDRuno. None asks first, and all of them have the SDR to themselves.
4. *As on an instrument:* which number it is first (FREQ, then Center), then digits, then a key with the
   unit that ends it [34][35][36]. The keys here already end with kHz and MHz, like those and like the
   firmware of a HackRF with a screen [37].

A switch inside the keys for a frequency was found in no program. No program was found that lets
somebody type a center on a receiver that is shared: upstream moves the band by a quarter at a time,
by keys and a right click that nothing on the page shows, and drops a frequency outside of the band
without a word [33]. On SDRuno, one oscillator serves several receivers of one user, and its manual
warns that moving it moves all of them, and has a lock against it [32].

**What the reading says:**

- A mode is "same input, different results", and the example given for what goes wrong is the one where
  others bear it: "the dreaded Reply All instead of Reply to sender". Where a slip can do harm: "go for
  other design alternatives - like two separate controls". Where a mode is used: "at least two visual
  indicators" [15]. That is against (a) and for (b).
- For (a): a control of two choices at the top of a sheet, which says what the sheet makes, is what
  Apple's own calendar does (an event or a reminder) [16]; and everybody goes to the large frequency at
  the top first, which is also where the owner would look.
- A second step is for "actions with serious consequences", not for what is done all the time [17];
  for a "side effect of a user request", for "consequences that users might not be aware of" [18]; for
  what "affect[s] multiple users" [20]. What was asked for by name needs none.
- An error is to "offer some potential remedies", to "guess the correct action and let users pick it",
  and to keep what was entered [21][22]. That is for (c) with one more touch, in the sheet and not in a
  dialog of its own [19].

**Decided: all three, each for what it is good at.**

- **(b) A line "Center" on the page Tune**, under what moves the band, which says where the middle of
  the band is and is touched to enter another. This is the main way: nothing in it means two things.
- **(c) A frequency outside of the band is not turned away** where the band can be moved. Under it
  stands where the band would be, that this is for every listener, and "Move the band". One more touch,
  because moving the band was not what was asked for and other people bear it. Where the band would be
  is said because that is where a wrong unit shows: 146.52 with kHz touched in place of MHz offers a
  band at the bottom of the spectrum, and says so.
- **(a) The switch at the top of the keys**, as the owner thought of it, with what the reading asks of a
  mode: the keys come up for "Tune" every time unless the line "Center" brought them up, the choice is
  never kept, and what it means is shown twice (the switch, and the line under the number, in the
  colour that means "somebody is on this"). The reading is against this one. It is kept because it is
  where people will look, and it can go without anything else changing.
- **An entered center is asked of the receiver at once**, without a second touch: it was asked for by
  name, and the buttons that move the band do not ask either.

**Where what is tuned to ends up.** Programs do not agree: SDR++ puts it a tenth of the view from the
edge that was crossed, so that most of the new band lies in the direction of travel [30]; CubicSDR puts
the center exactly on it [31]; Gqrx keeps it as far from the center as it was [44], and so do SDRuno and
HDSDR. Here it is as far from the middle as it was. The picture stays as it is laid out and the numbers
change, and what was not on the middle of the band is not put there, where many receivers have a line
of their own ("Often is is desired to receive offset from the center frequency because of a DC spike
with some receivers", the author of Gqrx [44]). After an entered center, what is tuned to stays if it
is still in the band, and otherwise keeps its place in the band, and its mode and squelch.

**Not built:** offering a move only to where the device can tune, since the page is not told what
that is. Going back after a move of the band, which the reading asks for [17], came a day later as
part of the next entry: with the band moved no profile is shown, and choosing the profile puts the
band back.

### A band that has been moved is no profile's (2026-12-09)

**Asked:** "When the center frequency is changed either by scrolling or by setting, clear the preset.
Blank can indicate that it has been moved."

**The fault:** the name of the profile stayed at the top after the band had left where that profile
has it. A name that is no longer true is worse than none: what the page says about where the
receiver is has to be so [22].

**Weighed:** nothing in place of the name; the name of the device without that of the profile; the
name with a mark on it; the center in its place. **Decided:** nothing, as asked. The place keeps its
size, since it is still the way to a profile, and what it is called for a screen reader says why it
is empty.

**What followed from it:**

- *Whose word it is.* A page cannot know by itself: one that came after somebody else had moved the
  band would take what it found for the profile's. So the receiver says where the profile has the
  band, and every page shows the same, however the band was moved and by whom.
- *The way back.* With no profile shown, the natural thing is to choose the profile again. That did
  nothing: a list says that it changed only when something else is chosen, and the receiver put the
  band back only where two profiles differ in it. Both are mended: the empty entry is something
  else to have been shown, and choosing a profile always puts the band where that profile has it.
  This is also the going back that was missing after a move of the band (see "Center").

No reading was done for this one.

### The bookmark that is tuned to is marked on the scale (2026-12-09)

**Asked:** "If a bookmark is selected from the list on the channels page, its corresponding bookmark
on the spectral view should be highlighted."

**Decided:** by the frequency, not by what was touched. The flag over the scale and the line in the
list are marked whenever what is tuned to is a bookmark's frequency, whether the list was touched,
the flag, or the frequency entered; and nothing stays marked after something else is tuned to, which
the page of a desk does. The marked flag is in the colour that says "this is on" and lies over its
neighbours. If it is outside of what is seen, the view is not moved to it: the bar for all of the
band shows where it is. No reading was done for this one.

### How wide what is listened to is: "Bandwidth" (2026-12-09)

**Asked:** "add a bandwidth field in the tune panel."

**Two things it can mean:** the passband of what is listened to (what CubicSDR has next to its
frequency and its center: "the active modem frequency, bandwidth and the center frequency" [31]), or
how wide the band of the SDR is. Built: the first. A finger had no way to it at all: on the page of
a desk the edges of the passband are dragged on the scale, where a touch tunes. The second is a
setting of the profile that no listener can change today, and would need the receiver to take a
sample rate and to know which ones its device takes.

**Decided:**

- **A fader, not a field that is typed into.** How wide is right is found by ear, with the signal
  running, so it is heard while it is moved, like the squelch. The buttons at its ends go by a step
  for an exact width, and two taps put it back to what the mode has.
- **What stays where it is** when it gets wider or narrower depends on the kind of passband: one
  that lies to both sides of what is tuned to keeps its share to either side; a sideband keeps the
  edge at the carrier; CW keeps its middle, which is where the tone is, so the frequency that is
  shown does not move.
- **By the page's own way of moving the edges**, so the limits of each mode hold and the width is
  kept for the mode by the browser, as it is after a drag on the page of a desk.

**Not built:** typing a width; shifting the passband without changing its width.

### Bookmarks that lie over each other on the scale (2026-12-09)

**Asked:** "Think upon ways to improve the overlapping bookmarks in the spectral view."

**The numbers:** a flag is 60 to 70 pixels wide, so four or five fit side by side on a phone. With all
of a band of 10 MHz in sight, a block of channels 12.5 kHz apart is a pixel or two per channel. Thirty
flags lay in one place, and the one on top could be read and touched. Neighbours of such a block
stand apart only when the view is some hundred times narrower, so for most of the way no arrangement
of single flags can show them.

**Weighed:** (A) flags that would touch become one, with a count; a touch shows more of that part.
(B) Rows: what does not fit goes into a second and a third row. (C) A line on the scale for every
bookmark, and a name only where it fits, the one that is tuned to first. (D) A touch on a crowded
place spreads the flags out. (E) Names pushed apart sideways, with a line to where each belongs.
(F) Names turned on their side. (G) A touch on a crowded place brings up a list of what is there.

**What others do** (the table further down has them):

- Radio programs mostly do nothing, drop names, or stack rows. SDR++ paints them over each other
  [76]. Gqrx fills rows up the plot, and what fits in none is not drawn and cannot be clicked [73].
  KiwiSDR sends fewer when zoomed out ("reduce dx label clutter"), staggers two rows, and brings
  one to the front when a pointer is over it [74]. WebSDR shows none at all in a wide view and cuts
  each off at its neighbour [75]. Upstream cuts names at 50 pixels and raises one under a pointer,
  which a phone does not have [33].
- The one phone program that could be read, RF Analyzer, does most: up to seven rows, then names cut
  down to four letters, then merged into one that says how many; a touch on a single one tunes, a
  touch on a merged one brings up a list [72].
- Maps join what is close into one mark with a number, and a touch shows that part larger
  [70][71]. Apple names such a mark after one of its members, with "+N more" [69].
- Editors for audio stack lanes (REAPER, up to 48) or cut a name off at the next marker (Logic), and
  keep the full names in a list [81][82]. None joins them.

**What the reading says:**

- Against a bare number that zooms, the one finding that was tested, and on phones: an app "tried to
  solve this problem of crowded pins by aggregating multiple pins into a single icon with a number
  ... This solution to reduce the number of targets displayed is tempting, but is confusing to most
  users and should not be implemented." What people saw after the touch was "a confusing combination
  of house icons and more numbers" [68].
- For joining them: "Cluster overlapping points of interest to improve map legibility" [69]. That is
  a guideline, not a study.
- Names that come and go while a view is moved are what to avoid: "labels should not vanish or
  appear during panning", and what is shown should depend on where the view is, "not ... on the
  history of how we arrived at that state" [77]. Those rules are their authors' own, not tested.
- A zoomed-out view may show something else than a smaller copy: "it is potentially more effective
  to see a different representation" [84]; for groups, their names [83].
- No study of spreading flags out on a touch was found. Maps do it only when showing more cannot
  part what is there [70].

**Decided: A with a name, C for which one is named, and G for the touch.**

- Flags that would be nearer to each other than 8 pixels are one flag. It has a name and, set apart
  from it, how many it stands for: what their names begin with alike ("GMRS", 15), or the first of
  them and how many more. Never a number alone [68][69].
- **The one that is tuned to names its flag**, which is then marked and stands over its frequency.
- **A touch on such a flag brings up what it stands for**, a line each as the list of the page
  Channels has them, from the lower edge where a thumb is; a touch on a line tunes. Not a zoom: one
  step cannot part a block of twenty, so the touch would show more flags with numbers, which is what
  was seen to confuse [68]. The list is two touches to any of them and leaves the view alone. "Zoom
  in" is in the list for whoever wants what a map does, and goes to where the widest gap among them
  parts.
- **Which ones go together is read off the gaps between neighbours** over all of the band, not off
  what is in sight. So they part only as the view gets narrower, join only as it gets wider, and
  moving sideways changes nothing [77].
- Under such a flag, a line along the scale from the first to the last of what it stands for, with a
  short one for each: where they are is not lost with their names.
- A flag that has room is as it was, and a touch on it tunes.

**What speaks against it:** the tested finding is against joining at all [68], and with all of a band
in sight the row may hold little but joined flags, none of which tunes by itself: WebSDR and KiwiSDR
show less there instead. A list on a touch is not what maps have taught. And a name for several can
mislead where their names have nothing in common.

**Not built:** rows (each costs 30 pixels of a waterfall that has 150 to 250, and multiplies what
fits only by their number); cutting a name in its middle so that what tells two apart stays; fading
what joins and parts.

### The mixer next to the channels (2026-12-09)

**Asked:** "Move mixer next to channels."

**Decided:** the pages are Tune, Channels, Mixer, Gain, Display. The mixer and the channels are about
the same channels, and whoever is at one of the two is often on the way to the other; what is alike
stands together [104].

**What speaks against how it is there**, which is as it was before: the page Mixer is there only
while the mode is Zones. Apple: "Don't disable or hide tab bar buttons, even when their content is
unavailable. Having tab bar buttons available in some cases but not others makes your app's
interface appear unstable and unpredictable. If a section is empty, explain why its content is
unavailable." [91] Android asks for "Consistent destinations across app screens" [105]. Lists that
rearrange themselves were slower than lists that stay [103]; that was measured on menus on a desk,
and that it carries over to five tabs is not. With four pages a tab is 97 pixels wide and with five
78, so every tab but the first changes its place when the mixer comes or goes, wherever it stands.
Next to Channels, two of them move by a whole place; where it was, one did.

**Not built:** the page Mixer always there, saying outside of Zones what it is for (what Apple asks
for, and what the page Gain does where the gain is not to be set); the mixer as a third list of the
page Channels, next to Zones and Bookmarks, which would leave the tabs alone.

### Muting a channel, at the mixer and in the list of its zone (2026-12-09)

**Asked:** "It's probably a good idea to have a way to mute and unmute the channels in the mixer
window as well as the channel panel. Think and research and implement something."

**What was there:** in the list of a zone a long touch muted a channel, and nothing said that it
would. At the mixer a muted channel was shown as muted and there was nothing to mute it or to get it
back with.

**The numbers:** in a zone of more than ten channels a line is 175 pixels wide and 44 tall, in two
columns. A button of 40 at its end leaves 135 for the name and for who is on it: a name of six
letters and a time of day fit, a longer name is cut short earlier than before. At the mixer the name
had 249 of 378 pixels to itself.

**Weighed, for the mixer:** (A) a button with the letter M; (B) one with the word; (C) a loudspeaker
that is crossed out; (D) a switch "On" per channel, lit while it is heard; (E) a touch on the name;
(F) no button: the fader at its lower end. **For the list:** (A) the long touch, as it was; (B) a
button at the end of every line; (C) a line pushed sideways shows "Mute"; (D) a button in the
heading after which touches mute, until "Done"; (E) a touch on a line brings up what can be done
with its channel; (F) a touch goes from heard to picked to muted; (G) a line opens into its line of
the mixer.

**What others do** (two tables further down have them):

- Who mixes gets a letter or a word, everybody else a loudspeaker. "M" in every program for
  recording [116][118][120]; the word on the touch screens of mixers for the stage: Soundcraft
  "MUTE", Mackie, Allen & Heath "Mute" [107][110][111]. A loudspeaker in what is made for everybody:
  OBS Studio, GarageBand [121][117]. Lit means muted in most. The other way round (Yamaha's "ON",
  the Track Activator of Ableton Live, the lamp of FL Studio) is the one that gets misread: Behringer
  ships both [109][118][119].
- There is no colour for muted that they agree on: red at Mackie and Allen & Heath, blue in Logic
  [110][111][116]. A page of one colour gives nothing up.
- More than the button changes. Yamaha: "its name and level meter will dim" [109]; Allen & Heath:
  "the fader cap is coloured red" [111]. And what is silent for another reason is drawn differently
  from what is muted: Mackie "oxblood red" for muted by a group, Ardour "drawn outlined" for silent
  because something else is soloed, Logic's buttons flash [110][120][116].
- The meter of a muted channel goes on showing what comes in. RME says why: "to be able to visually
  monitor where a signal is currently present" [115]. Mackie: "Changes made to the EQ, mute and fader
  do not affect these meters." [110]
- Nobody asks "are you sure" for a mute. What mixers for the stage do against a mute by mistake is
  keep the button away: a switch that arms all of them (X AIR, Mixing Station), which one user took
  for a broken button [112][113][123]; a hold in place of a touch, in Yamaha's program for
  performers on phones: "Press and hold this icon for a while to turn channels and buses on and
  off. When off, icons will be grayed out", with a setting that switches the hold off [108]; or no
  button on a phone at all: Soundcraft's page for phones "displays panning/balance, solo, and mute
  status, but for control you should use the EDIT page" [107]. All of them guard a mix that a room
  hears. Here a mute by mistake is heard by nobody else and costs one touch.
- Against a mute that is forgotten: a sign that something is muted, where the sum is (Soundcraft,
  RME), and one touch that takes all mutes away (PreSonus "All Off", Logic Remote "Reset Mute", X AIR
  "Unmute All") [107][115][114][116][112].
- Scanners silence what is talking: a key that is pressed while the channel is in the display. The
  plain press is for now. Uniden: "To Temporary Avoid, press Avoid once. To Permanent Avoid, press
  twice", and "Temporary Avoids are cleared when you cycle power" [126]; Whistler's "L/OUT" is until
  the scanner is switched off, and for good with another key first [129]; Motorola's "Nuisance
  Delete" lasts until the scan is started anew [130]. None of them hides it behind a hold: where a
  hold of that key does anything, it brings all of them back [128].
- A web page that is made like a scanner, Rdio Scanner, has "AVOID" for the call that is playing, and
  a list in which a touch switches a talkgroup off or on. It keeps what is off across a reload, and
  got mutes that end by themselves (30, 60, 120 minutes) after a user wrote "I sometimes forget to
  re-enable the talk groups" [132]. Another, trunk-player, has "Mute TalkGroup" in a menu of each
  call, strikes the name through, and forgets at a reload [136].
- What scanners are complained about for is a lockout that was forgotten and cannot be seen
  [138]. A Uniden manual: "Write down your locked-out channels and put in a convenient place in case
  you need to restore them." [128] Three manuals list it under what to check when nothing is heard
  [126][127][132].

**What the reading says:**

- A button that shows a state and changes it has to say both: "users cannot easily tell what the
  current state is and what they are switching to". "The safest solution is to use 2 UI elements,
  one for current state and another one for the switch-state action", or both in one: "A text label
  indicating what will happen if the user will tap on that control" and "An icon indicating the
  current system state". And: "This design should NOT rely on the user remembering the color of the
  button in its two states" [86]. This is somebody who watches people use programs, not a test.
- The W3C's own example of a button that stays pressed is this one: "a button labelled mute in an
  audio player could indicate that sound is muted by setting the pressed state true", and "it is
  critical the label on a toggle does not change when its state changes" [87]. A word that changes
  ("Unmute") is the other way to build it, without the pressed state. The two are not to be mixed.
- Which look says "on" has been tested, with over a hundred people, on pairs of options: filled
  against not filled, 0.9 % took the wrong one; looking pressed in, 83.3 % [88]. Not reviewed by
  others, and about which of two is on, not about what one button means.
- A long touch is a second way at most. Apple: "Always make context menu items available in the main
  interface, too", and of gestures of one's own: "Not the only way to perform an important action"
  [92]. What people try first on a line depends on their phone: "Android users tried long taps first
  and iOS users were more likely to try a fling first", and a hint that was shown did not help [96].
  What is hidden took nearly four times as long as what is shown and had all of the failures [97].
- Text of something that can be touched has to stand out by 4.5 to 1. The exception is for what
  cannot: "An inactive user interface component is visible but not currently operable." [89] White
  at 45 % on black is at about 4.4 to 1, and a coloured ink far below.
- A name that is struck through means "no longer relevant" in a text. The one place where it means
  "taken out, and back at a touch" is the legend of a chart: "Label will be rendered with a
  strike-through effect" for what is hidden [100].
- A mark on the screen does little against a mode that has been forgotten: in the one experiment it
  accounted for 4.8 % of the difference [98]. What the programs for meetings came to is saying so at
  the moment it matters, when somebody speaks while muted [106].
- What a mixer is set to was found faster, and with less cost to listening, where all channels are
  seen at once than where they are moved through; nine people [125].
- An icon by itself is guessed at: "a text label must be present alongside an icon to clarify its
  meaning in that particular context" [102]. And one or two things that fit on the surface are not
  to be put into a menu [101].
- Of touching: one study found 9.2 mm enough for a thumb [99]. 44 pixels are about 7.

**Decided:**

- **At the mixer, a button with a loudspeaker and the word "Mute"** in the first line of every
  channel, after the name. Filled while the channel is muted, with the loudspeaker crossed out, and
  the word stays: that is what every other button of the page does that stays on, what the W3C's
  example does [87], what Apple describes for a button that stays on [93], and what the touch
  screens of mixers do. The word because not everybody who listens has used a mixer [102]; the
  loudspeaker because it is what the list has.
- **In the list, the same loudspeaker at the end of every line**, as a target of its own, 40 pixels
  wide and as tall as the line. A touch on the line picks, as before. One touch, where the channel
  is, and it is seen: what is not seen is not found [95][97], and a second thing to do with a line
  goes to its end as a target of its own [94]. Without the word, for which there is no room: the
  mixer, one page on, says what it is.
- **The long touch stays**, as a second way to the same thing. Both buttons are buttons to a
  keyboard as well, which the long touch never was [90].
- **It is one thing, kept in one place** (`Zones.mute`): muted at the mixer is muted in the list, and
  the button says so at once, before the receiver has answered.
- **How muted looks:** the name struck through, in the colour of what is read second; the
  loudspeaker crossed out; at the mixer the button filled, and what is about how loud the channel is
  (what it is at, the fader, the meter) stepped back. Nothing that is touched is dimmed, and neither
  is the name [89]: it is what is looked for to get the channel back. Struck through means muted and
  nothing else [100][136].
- **Somebody on a muted channel still shows**, in the colour of a signal: in the list by who it is,
  at the mixer by the part of the meter that says how far the channel stands out of its noise. The
  part that says how loud it is in the mix stays empty. That is what says that something is being
  missed, at the moment it is [106][115].
- **What is not heard because others of its zone are picked steps back the same way and is not
  struck through.** Before, it was dimmed like what was muted.
- **The heading of a zone says how many are muted, on both pages, and has "All"** next to it, which
  gets all of the zone back. In the list the count has a place of its own that is never cut short;
  it was the end of a line that was, where many were talking.
- **Where it stands at the mixer:** after the name and before what the channel is at, so that those
  numbers stay in one column down the page, and so that the button and the dots do not stand side by
  side.
- **On the page of a desk** the same: the loudspeaker at the end of a line of the list and, without
  the word, in a line of the mixer, where a pointer that rests on it is told.

**What speaks against it:**

- The three readers came back with three answers for the list. One: a button on every line, which
  was built. One: a touch on a line brings up what can be done with it (only this one, mute, how
  loud), because the touch screens that were read do it so (HomePatrol, trunk-player) and because
  what is complained about is a mute by mistake, never a slow one; it puts a step in front of
  picking. One: leave the hold as it is and let the mixer have the button, because that is what
  Yamaha did for the same device and the same kind of user, and because a second target in a line
  of 175 pixels is 7 mm next to another without a gap [99].
- A lit "Mute" is the button the reading on state and action is about [86]. Nothing that was read
  shows that somebody who has never used a mixer takes it for "is muted". The crossed loudspeaker and
  the struck name carry it; a word that changes, or a switch, would not need them.
- Phones are where the makers of mixers took the button away [107][108]. They guard something else,
  but twenty loudspeakers in a list that is there to be read are twenty things more to look past.
- A mute is still forgotten when the page is loaded anew, which a phone does when it likes, while
  what is picked and how loud a channel is are kept. The reading is divided on how long a mute
  should last: scanners make the plain press the one that ends by itself [126][129][130], Rdio
  Scanner keeps it and had to add ones that end by the clock [132].
- "All" next to "2 muted" can be read as "mute all". It takes what is picked with it, and what it
  takes cannot be got back.

**Not built:** "Solo" at the mixer (the list has it as a touch on a line); mutes that are kept, or
that end after a time; "all back" that can be taken back; lines at the top for whoever is talking
right now, with what mutes them (every scanner acts on what is talking, and none of what was read
does it for several at once).

### How wide a channel is, by its service (2026-12-09)

**Asked:** "check what the default bandwidth should be for each format and band. For example, if I
remember correctly, GMRS wide channels are 20kHz and narrow are 12.5kHz, while other FM radios
transmit at 25kHz rather than 20. In practice, actual bandwidth varies greatly, so come up with
sensible defaults as well as maximums for each type."

**What was there:** one width per mode, wherever it was tuned (`owrx/modes.py`), or the last width a
browser had set for the mode. FM started at 8 kHz. And the demodulators of FM and AM ran at the rate
of the listener's audio, 12000 samples per second, so that no filter could be wider than 12 kHz
whatever was set.

**What the rules say** (47 CFR, read as the eCFR text [146]):

- GMRS: 20 kHz authorized on the main channels and the 462 MHz channels between them, 12.5 kHz on
  the 467 MHz channels between them; FRS 12.5 kHz everywhere, 2.5 kHz deviation [146]. The owner
  remembered right.
- "Other FM radios at 25 kHz" is the spacing of the old wide channels, not what they send: those are
  20 kHz authorized too (marine, land mobile before 2013), and 16 kHz necessary bandwidth (16K0F3E,
  5 kHz deviation, Carson's rule with audio to 3 kHz) [146]. GMRS main channels are 25 kHz apart as
  well. Land mobile on VHF and UHF has been 12.5 kHz since 2013: 2.5 kHz deviation, 11K0F3E [146].
- The weather radio: 5 kHz deviation, by the makers of its transmitters [147]. IARU Region 1 amateur
  FM: 3 kHz, 12K0F3E, 12.5 kHz channels; and "the major flaw of the recommendation is the lack of any
  explicit specification of the receiver bandwidth" [148]. Nobody standardises the filter of a
  receiver of analog FM. US amateur practice (5 kHz) is not in a rule.
- AM: 6K00A3E on aviation (25 kHz channels; 8.33 kHz channels in Region 1, 5K6A3E); 8 kHz on CB; a
  broadcast station in the US may occupy 10.2 kHz to either side [146].

**What others start at** (a table further down has them) [149]: FM at 12.5 kHz in SDR++, CubicSDR and
SDRangel, 12 in KiwiSDR, 10 in Gqrx; none at 8. None of them has a width by band. A Uniden scanner has
a table of bands, and it gives the mode and the step, not a width; it starts almost everywhere in
NFM, the weather radio and the amateur bands included, and calls the wrong choice a matter of
loudness, not of distortion [150].

**Decided:**

- **A table of services** (`owrx/widths.py`) with the width a filter starts at there: 16 kHz for FM
  with 5 kHz deviation (GMRS main channels and repeater inputs, the two wide MURS channels, marine,
  the weather radio, 800 MHz, amateur FM in the Americas); 12.5 kHz for the FRS channels between the
  GMRS ones, where the neighbours are 12.5 kHz away, and for FM wherever nothing else is said; 10 kHz
  for FM on CB. AM 8 kHz on aviation and CB, 10 kHz on medium wave in the Americas and 9 kHz
  elsewhere and on shortwave, 6 kHz on aviation in Region 1. Broadcast FM 180 kHz (180KF3E).
- **A single channel says more than a range**, a narrow range more than a wide one. A channel that
  carries both (GMRS radios and FRS radios on the main channels) takes the wider where the neighbours
  are 25 kHz away: too narrow distorts every loud syllable of the wide ones, too wide costs the
  narrow ones 1.6 dB of noise.
- **What a listener sets is kept for that service**, by their browser: a width chosen on a GMRS
  channel is not what a marine channel starts at. Two taps on "Bandwidth" put it back to the
  service's.
- **Maximums are the mode's, not the band's**: what a mode can use. FM and AM now take their channel
  at twice the audio rate (24 kHz) where no decoder takes it from them, which holds FM voice with 5 kHz
  deviation and a broadcast station on medium wave; wider FM is broadcast FM's. The others kept theirs.
- **Zones listen to a channel of a wide service wide.** Its noise, 2 dB more than that of a narrow
  channel, is taken off before the channels' noise is compared.
- **Not changed:** what decoders start at. Narrowing DMR or P25 from 12.5 to 10 kHz is reasoned, not
  measured, and a decoder is judged on the air by its errors.

**What speaks against it:**

- A band says what may be sent there, not what is. In the US the same frequencies carry both widths:
  FRS and GMRS radios on the same channels, amateurs wide and narrow, analog and P25 at 800 MHz. A
  width that changes as one tunes across the edge of a service is a mode the listener does not see.
  Uniden, whose scanners are built around band tables, does not do it [150], and one width that a
  listener learns (12.5 kHz) would get most of what is gained.
- Wider costs reach: 12.5 kHz in place of 8 is 1.9 dB more noise, 16 kHz 3 dB, and neighbours on
  rasters of 6.25 and 12.5 kHz come in. Upstream shipped 8 kHz for years, perhaps for crowded bands.
- A ±2.5 kHz signal is 6 dB quieter than a ±5 kHz one whatever the filter: that is the gain of the
  demodulator, not the width. The table could carry a deviation for it, as Uniden's FM and NFM do in
  effect [150]. Not built.

**Not built:** a width carried by a bookmark; a deviation per service for the level; narrower
widths for decoders, which want trying on the air first.

### How wide the band is: "Sample rate" (2026-12-09)

**Asked:** "By bandwidth I meant what the SDR can see. That number can be set in settings, but I'd
like it to be accessible in the receiver." Later: "Keep both sample rate and bandwidth."

**What was there:** the width of the band was a setting of each profile, typed in the settings
("Sample rate", "S/s"). A listener could change it only by choosing another profile, which also
moves the band and resets the gain.

**What others do** (a table further down has them):

- Where the received width has a label, the label has "rate" in it: 13 of 18 programs and libraries
  that were read, SoapySDR among them ("Set the baseband sample rate of the chain") [139][140].
  Two call it "Bandwidth" (HDSDR, SDR Console) [141].
- "Bandwidth" alone is the filter of the demodulator in 7 of them, and an analog filter of the tuner
  in 7 or 8 [139][140]. A guide to SDR# has to warn "don't confuse this with the bandwidth/sample
  rate that is set in the configure menu" [142], and on SDR Console's forum two experienced users
  talked past each other until one wrote "Oh THAT bandwidth" [141].
- It is a list everywhere it is a control: SDR++, Gqrx, CubicSDR, SDR#, SDR Console, RF Analyzer
  [140][143]. Nobody has a slider; nobody has minus and plus. The list is the device's own, and the
  rate that is stored is in it whatever it is (Gqrx adds it) [140].
- Two of three desktop programs do not change it while they run: SDR++ disables the list, Gqrx stops
  its processing around the change. CubicSDR changes it and keeps the center [140].
- No receiver that several people share lets a listener set it. SpyServer locks even the center and
  the gain "when there are more than one client connected" [144].
- The maker of the HackRF: "Using a sampling rate of less than 8MHz is not recommended", because the
  filter before its converter is no narrower than 1.75 MHz and what is next to the band folds into
  it [145].

**Decided:**

- **"Sample rate"**, the word of the trade and of this receiver's own settings, with the width in
  MHz as the scale writes it ("10 MHz"). The filter of the demodulator keeps "Bandwidth" (the owner
  asked for both). The two cannot be taken for each other on the page: one is a list next to where
  the band is moved, the other a fader next to the step.
- **A list**, with what is set in it whatever it is. Every change is a gap in what every listener
  hears, so nothing goes a step at a time and nothing moves while a finger moves.
- **Between the narrowest and the widest profile of the device**: the rates of the profiles, the
  single rates a device takes, and a short series between. That is what whoever runs the receiver
  has tried there: beyond the widest the machine has not been shown to keep up, below the narrowest
  a device may take a rate it does not filter for [145].
- **Allowed by its own switch** in the settings, off unless switched on, with the magic key if there
  is one, and the caution where it is allowed: "Sample rate is global".
- **As a moved band is**: in the layer of what listeners set, dropped when a profile is chosen. A
  band that is not as wide as its profile has it names no profile, and choosing the profile is the
  way back.
- **When it changes**, every page clears what it drew of the old band and shows all of the new one
  (SDR++ does the same [140]); the center stays (CubicSDR [140]).

**Found on the device:** a HackRF Pro that was given another rate and nothing else received every
signal 2 MHz off, a quarter of the new rate, and a frequency that equals the one it has does not
retune it. Nothing on the page said so. It was found by measuring where carriers that are always on
the air stood before and after, and fixed by telling the device a frequency one hertz to the side
and then its own after every new rate. See `CLAUDE.md`.

**What speaks against it:**

- The name: "Sample rate" names how the receiver works, not what a listener gets, and every manual
  read has to translate it ("The 'sample rate' determines how much of the radio frequency spectrum
  your SDR receiver can show at the same time" [143]). Somebody who wants "wider" does not look
  under "rate".
- The control: nothing read lets a listener change this under other listeners, and the reading's
  answer for a shared receiver is profiles of the same center and other widths. What a profile does
  not give is a width at a center that a listener has moved the band to.
- A listener who narrows the band past what they are tuned to loses that frequency; the reading
  recommends moving the band by as little as keeps it. Not built yet.

**Not built:** a pause after a change in which no other is taken; typing a rate; "only while nobody
else listens", which SpyServer does.

### Moving past the edge of the band: "Free" (2026-12-08)

**Asked:** "scrolling the spectrum to also move the center frequency when it is scrolled and the edge
is reached, similar to programs like SDR++."

**What SDR++ does, read in its source** [30], which corrects what was first reported of it. Its
"normal tuning" moves the band as soon as what is tuned to would leave it, and puts what is tuned to
near the far edge of the new band. Radios have words for the same thing: Icom's scope is in "Center
mode", "Fixed mode", or "Scroll mode", where "when the operating frequency moves outside of the
screen, the displayed frequency range is automatically scrolled" [45]; Yaesu says CENTER, CURSOR and
FIX [46]. RF Analyzer on Android: "Scrolling outside of the current signal also causes an automatic
retune of the device" [47].

**Decided, and where it differs:** the receiver is asked once, when the finger lets go, for its band
around the middle of what is seen. All of those programs have the SDR to themselves and move it while
the finger moves. Here a new center starts the demodulator of every listener anew, so following the
finger would be a stutter for everybody. It is off until somebody switches it on, and it is only there
where the receiver lets its band be moved.

### Earlier, in short

These were decided with the owner, from what they found on an iPhone, without reading for them:

- **A fader for every slider**, which moves by as much as the finger moves and never jumps to it, and
  judges by itself whether a finger means it or means to scroll. `CLAUDE.md` has the rule and why.
- **The controls a page at a time**, as tall as they are wanted, because the panel of a desk covers two
  thirds of a phone.
- **One switch over the waterfall and the spectrum** ("Visualization"), with the two set in under it,
  so that the spectrum does not stand still when the waterfall goes.
- **What is behind the dots of a line of the mixer opens out of that line**, in 150 ms, and the line
  and what came out of it have one edge around both. A touch that seems to do nothing was the fault:
  what opened was below what could be seen.
- **"Gain is global"** is said in the settings, where it is allowed. A sentence over the controls
  themselves was in the way.

## What others call it, and do

### A bar of the whole, in other programs

| Program | Its word | Where | How it is handled | Read |
|---|---|---|---|---|
| Ableton Live | Overview | top | drag sideways scrolls, drag up and down zooms, two clicks show all; can be hidden | read [48] |
| Cubase, Nuendo | overview line | top | drag the rectangle, drag its edges to zoom, click to go there; off until switched on | read [49] |
| iZotope RX | Waveform overview | above | drag to scroll, drag the edges to zoom, two clicks show all | read [50] |
| Sound Forge | overview bar | above | drag to move, drag the ends to zoom, click moves the cursor | read [51] |
| WaveLab (audio editor) | Overview | above | "serves to navigate in the file" | read [52] |
| Logic Pro (audio file editor) | Waveform overview | above | click a part to show it | read [53] |
| Reason | Song Navigator | bottom | drag the frame, click to jump, handles zoom; can be hidden | read [54] |
| Ardour | Summary | bottom | drag, edges zoom, and buttons at its end for wider, narrower and all | read [55] |
| REAPER | Navigator | own window | a box marks what is seen and is dragged | second hand |
| Adobe Audition | zoom navigator | top | drag, edges zoom | second hand [38] |
| Pro Tools | Universe | top | drag the frame; off until switched on | second hand [56] |
| FL Studio | Mini playlist preview | on the scroll bar | edges of the scroll handle zoom | read [57] |
| Kdenlive | zoombar | bottom | edges of the scroll bar zoom | read [58] |
| VS Code | Minimap | side | drag the shaded part; can be switched off | read [59] |
| Highcharts Stock | navigator | below | drag, handles zoom; on unless switched off, 40 pixels tall | read [41] |
| OpenLayers | OverviewMap | corner | starts folded away | read [60] |
| Tektronix, PicoScope | Zoom Overview | above | a box that is moved and resized | read [39][40] |
| Bitwig, Audacity, Saleae Logic | none | | Audacity and Saleae have been asked for one | read, second hand |
| SDRangel, SDR++, CubicSDR | none | | a zoom slider, or keys | read [30][61][62] |
| WiNRADiO G31DDC | no word of its own | | a spectrum of all it receives, with what is tuned "highlighted" | read [63] |

None of the manuals that were read says how narrow the window may become.

### The center, in other programs

| Program | How the center is set | A frequency outside of what is received | Read |
|---|---|---|---|
| SDR++ | one readout, and a button for Normal or Center tuning | band moves at once; what is tuned to lands a tenth of the view from the far edge | read (source) [30] |
| SDR# | one readout, and Free, Sticky or Center tuning | not said | read [64] |
| HDSDR | "LO" and "Tune", each entered; "Quick Tune" sets the LO by itself | Quick Tune moves the LO | read [65] |
| CubicSDR | "Center Frequency" next to "Frequency", each with its own dialog | center jumps exactly onto what was entered | read (source) [31] |
| Gqrx | none of its own: what is entered less the offset | hardware always follows, offset kept | read (source) [44] |
| SDRuno | follows the first receiver; "LO LOCK" stops it | moves for all receivers unless locked | read [32] |
| SDRangel | a dial for the device, and the channel as an offset | nothing said | read [61] |
| RF Analyzer (Android) | a field of its own on another tab | "automatically retunes the SDR if possible" | read [47] |
| PortaPack Mayhem | one field; keys end with GHz, MHz, kHz | does not apply | read (source) [37] |
| tinySA, NanoVNA | CENTER, SPAN, START, STOP, then keys, then a unit | does not apply | read [36] |
| Rigol, Keysight FieldFox | FREQ, Center, digits, unit | does not apply | read [34][35] |
| Icom IC-7300 | scope in Center, Fixed or Scroll mode | Fixed shows "<<" or ">>", Scroll scrolls | read [45] |
| Yaesu FTDX10 | CENTER, CURSOR, FIX | CURSOR scrolls | read [46] |
| OpenWebRX+ (upstream) | a quarter of the band at a time, by keys or a right click; behind a setting and a key | dropped without a word | read (source) [33] |
| KiwiSDR, PhantomSDR | no center: every listener has all of the spectrum | does not apply | read [66][67] |

The word is "Center" nearly everywhere: SDR++, SDR#, CubicSDR, SDRangel, RF Analyzer, upstream,
instruments, Icom, Yaesu. "LO" in HDSDR and SDRuno. "VFO" is what is tuned to in some and the center in
others, so it is not used here.

### Names that lie over each other, in other programs

| Program | What it does with them | A click or touch on a crowded place | Read |
|---|---|---|---|
| Gqrx | rows up the plot; what fits in none is not drawn | tunes to the one under the pointer | read (source) [73] |
| SDR++ | nothing: painted over each other | the one drawn last; a pointer over one shows more | read (source) [76] |
| OpenWebRX+ (upstream) | nothing: one row, names cut at 50 pixels | the one on top; a pointer over one raises it | read (source) [33] |
| KiwiSDR | fewer sent when zoomed out, two staggered rows | the one on top; a pointer over one raises it | read (source) [74] |
| WebSDR | none in a wide view; each cut off at the next | tunes | read (source) [75] |
| RF Analyzer (Android) | up to seven rows, then names cut to four letters, then joined into one with a count | a single one tunes; a joined one brings up a list | read (source) [72] |
| Leaflet, Google Maps, Mapbox | one mark with a number | shows that part larger; Leaflet spreads them when that cannot part them | read [70][71] |
| Apple MapKit | one mark named after a member, "+N more" | not found out | read [69] |
| REAPER | lanes, up to 48 | does not apply | read [81] |
| Logic Pro | a name is cut off at the next marker | does not apply | read [82] |
| vis-timeline | stacked, or joined ("cluster") | two clicks center what was joined | read [79] |
| Highcharts flags | pushed sideways; stacked where on one value | does not apply | read [80] |

### Muting one channel, at mixers and in programs for sound

| Program | What mutes | Lit means | What else shows it, and the meter | Read |
|---|---|---|---|---|
| Soundcraft Ui, on a tablet | "MUTE" on the line of the channel | muted | "the gain meter is displayed in blue"; "M" where the sum is, which leads to all mutes | read twice [107] |
| Soundcraft Ui, on a phone | nothing on the line: "for control you should use the EDIT page" | | the state is shown | read twice [107] |
| Yamaha MonitorMix (phones, performers) | no button: "Press and hold this icon"; a setting switches that off | | "icons will be grayed out" | read twice [108] |
| Yamaha StageMix | "ON" | heard | "its name and level meter will dim"; the meter is still drawn, in grey | read [109] |
| Mackie Master Fader | a button with the word; the page for phones keeps it and drops solo | muted, red | "oxblood red" when muted by a group; the meter is before the mute | read [110] |
| Allen & Heath CQ | "Mute"; can be hidden for longer faders | muted, red | "the fader cap is coloured red", in the small view of all too | read [111] |
| Allen & Heath CQ4You, PreSonus QMix-UC (phones, performers) | none for a channel | | | read [111][114] |
| Behringer X AIR | "Mute", with "Mute Lock" against a touch by mistake | muted, red | "Mute All and Unmute All" | read (a copy) [112] |
| Mixing Station | a button, armed by "Mute enable" | | | read [113] |
| PreSonus UC Surface | "Mute Button", over the fader | | "All Off. Clears all mutes."; the meter is before the fader | read [114] |
| RME TotalMix | mute and solo on the line | muted | a button for all of them lights "as soon as any Mute button is pressed" and takes them away and puts them back | read [115] |
| Logic Pro, Logic Remote | M | muted, blue | the buttons of what a solo silences flash; "Reset Mute" | read [116] |
| GarageBand for iPhone | a button in the head of a track, shown after it is pulled out | | | read [117] |
| Ableton Live | "Track Activator" | heard | Ableton Note, for phones: "Tap M to mute a track" | read [118] |
| FL Studio | a lamp per track | heard | "Unmute All" | read [119] |
| Ardour | M | muted | "drawn outlined" where silent because something else is soloed | read [120] |
| OBS Studio | "A speaker icon" after the meter | | | read [121] |
| Avid Control (phones) | a button on the line; in the view of all, buttons under it "set what happens when you tap a tile" | | | second hand [124] |
| Garmin GMA 345 (aircraft) | a key per radio | heard | a third state, "Muted", that ends at the next signal | read [122] |

Nobody among these asks for a mute to be confirmed.

### Silencing one of many, in scanners and their programs

| Program | Its word | How | How long | All back | Read |
|---|---|---|---|---|---|
| Uniden SDS100, BCD436HP | Avoid | the key, on what is in the display: once for now, twice for good | for now: "cleared when you cycle power" | a menu, "Stop All Avoiding", with a question; on the 436HP the key held | read [126][128] |
| Uniden HomePatrol (touched) | Avoid | touch the channel, "Avoid" in its menu, then OK or "Make Permanent" | which is usual is a setting | "Clear All Avoids", then Yes | read [127] |
| Uniden BC785D | L/O | the key when it has stopped on the channel | until unlocked | the key held for two seconds | read [128] |
| Whistler WS1040 | L/OUT | the key while the channel is on; another key first for good | until switched off | switching off | read [129] |
| Whistler TRX-1 | Skip, Lockout | SKIP while stopped on it; Lockout in a menu | "ignored during the current scan" | "Restore Skipped" in the main menu | read [129] |
| Motorola APX 6000XE | Nuisance Delete | a button while the radio is on that channel | until the scan is started anew | starting the scan anew | read [130] |
| Motorola MCC 7500 (dispatch) | All Mute | one button, for all that is not selected | "a preprogrammed time period (default is 30 seconds)" | by itself | read [131] |
| Rdio Scanner (a web page) | AVOID; off and on in a list | on the call that is playing: until taken back, then 30, 60, 120 minutes; in the list a touch | kept by the browser, or by the clock | "ON" and "OFF" per system | read (source) [132] |
| SDRTrunk | Listen | a switch per name, in another window | kept | | read (source) [133] |
| OP25 | Skip, Lockout | a key or button, on the talkgroup that is on | Skip: four seconds. Lockout: until it is started anew | none | read (source) [134] |
| ham2mon (several at once) | Lockout | the number of the channel's line, "must press during reception" | while it runs | one key | read [135] |
| trunk-player (a web page) | Mute TalkGroup | in a menu of a call | until the page is loaded anew | none | read (source) [136] |
| OpenMHz (a web page) | none: a filter of what to include | | | | read (source) [137] |

"Lockout" is the oldest word and the widest. "Avoid" is Uniden's alone. "Skip" means for the moment
wherever it was read. "Mute" is the word where the thing is a mixer or plays something, which is
what this is: the channel is still received and still shown, and only this listener's mix leaves it
out.

### The received width, and what is called bandwidth, in other programs

| Program | The received width | The demodulator's filter | How the width is set | Read |
|---|---|---|---|---|
| SoapySDR, hackrf_transfer, rtl_sdr | sample rate | none; "bandwidth" is the analog filter | a call or an option | read (source) [139][145] |
| SDR++ | a list without a label; "Sample rate" in the manual | "Bandwidth" | a list per device, off while it runs; the zoom is reset | read (source, manual) [140][143] |
| Gqrx | "Input rate" | "Filter width"; "Bandwidth" is the analog filter | a list that takes typing, in a dialog | read (source) [140] |
| CubicSDR | "Sample Rate" | "bandwidth" of the modem | a menu, while it runs; the center is kept | read (source, manual) [140] |
| SDRangel | "Sample rate" | "RF bandwidth" | digits on wheels | read [140] |
| SDR# | "Sample Rate" | "Bandwidth" | a list | second hand [142] |
| HDSDR, SDR Console | "Bandwidth" | "filter" (SDR Console) | behind a button; a list | read, second hand [141] |
| RF Analyzer (Android) | "Sample Rate", automatic by default: it follows the zoom | "Channel Bandwidth" | a list when not automatic | read [140] |
| KiwiSDR | fixed | "passband" | not at all | read [140] |
| SpyServer | the operator's file | | not by a client; center and gain locked with more than one | read [144] |
| Analysers | "Span", with "Center" | "RBW" | typed, turned, or 1-2-5 | read [140] |

### Where the buttons of a zoom zoom, in other programs

| Program | Buttons or slider | Wheel or pinch | Read |
|---|---|---|---|
| SDR++ | what is tuned to in the middle, in and out | | read (source) [151] |
| Gqrx | the middle of the plot; "Demod" and "Center" bring what is tuned to or the band's middle there | | read (source) [152] |
| KiwiSDR | the passband stays where it is on the screen if seen, else the middle | the pointer; a pinch on a trackpad the passband | read (source) [153] |
| Audacity | the cursor or the selection in the middle | | read (manual) [154] |
| OpenWebRX, the page of a desk | what is tuned to stays where it lies in all of the band | the pointer | read (source) |
| Maps | the middle of what is seen | the fingers, the pointer | read [10] |
| This page on a phone, now | what is tuned to stays where it is on the screen; the middle of what is seen when it is not seen | the fingers | |

### Filter widths that receivers start at

| Program | FM | AM | SSB | CW | Broadcast FM | By band | Read |
|---|---|---|---|---|---|---|---|
| SDR++ | 12.5 kHz | 10 kHz | 2.8 kHz | 200 Hz | 150 kHz (250 at most) | no | read (source) [149] |
| Gqrx | 10 kHz ("Normal") | 10 kHz | 2.7 kHz | 500 Hz | 160 kHz | no | read (source) [149] |
| SDRangel | 12.5 kHz; 11 for 12.5 kHz channels, 16 for 25 | | | | | by channel spacing | read (source) [149] |
| CubicSDR | 12.5 kHz | 6 kHz | 2.7 kHz | | 200 kHz | no | read (source) [149] |
| KiwiSDR | 12 kHz | 9.8 kHz | 2.4 kHz | 400 Hz | none | no | read (source) [149] |
| Uniden SDS100 | NFM | AM | | | FMB | mode and step by band, no width | read (manual) [150] |
| This receiver, before | 8 kHz | 8 kHz | 2.6 kHz | 200 Hz | 150 kHz | no | |
| This receiver, now | 12.5 kHz, 16 on wide services | 8 kHz, 6 to 10 by service | 2.6 kHz | 200 Hz | 180 kHz | by service | |

## Not known

- Whether somebody who has never used a mixer takes a filled "Mute" for "is muted". No test of it
  was found, nor one that compares a button at the end of a line with a hold, a menu or a line that
  is pushed sideways for the same thing.
- How often somebody who is looking at the list wants one channel gone. That is what decides between
  a button on every line and a hold.
- Whether a mute that is kept is forgotten more often than a mute that ends at a reload is missed.
- Whether five tabs of which one comes and goes cost anything that can be measured.
- Anything in Safari on an iPhone that Chromium cannot show: a pinch on the strip, the bar under a
  thumb, the keys.
- Whether a strip of 40 pixels costs a listener on a phone anything that can be measured. What was
  tested were windows that took a good part of the screen.
- Whether above or below is the better place for a view of the whole. No study was found.
- What HDSDR and SDR# do with a frequency entered outside of what they receive, where RF Analyzer puts
  what is tuned to, and what SDR Touch and MagicSDR do at all.
- Whether units after the number are better than a list of units, or whether a mode that always starts
  the same way is as safe as none. Nothing was found on either.
- What the device of a receiver can tune to. The page is not told.
- Whether a width that follows the service is noticed, or taken for a fault, by somebody who
  tunes across the edge of one. And how much of what is heard on a band is the width its rules give.

## Sources

How each was read is in brackets. Where a page could not be opened and only an excerpt was seen, it is
"second hand".

Signs that something moves, and views of the whole

1. Nielsen Norman Group, "Mobile Carousels" (read twice). https://www.nngroup.com/articles/mobile-carousels/
2. Nielsen Norman Group, "The Illusion of Completeness" (read twice). https://www.nngroup.com/articles/illusion-of-completeness/
3. Nielsen Norman Group, "Horizontal Scrolling" (read). https://www.nngroup.com/articles/horizontal-scrolling/
4. Nielsen Norman Group, "Drag and Drop" (read). https://www.nngroup.com/articles/drag-drop/
5. Apple, Human Interface Guidelines, "Scroll views" (read). https://developer.apple.com/design/human-interface-guidelines/scroll-views
6. Cockburn, Karlson and Bederson, "A Review of Overview+Detail, Zooming, and Focus+Context Interfaces", 2008 (read). https://www.microsoft.com/en-us/research/wp-content/uploads/2008/01/cockburn-ComputingSurveys09.pdf
7. Hornbaek, Bederson and Plaisant, "Navigation Patterns and Usability of Zoomable User Interfaces with and without an Overview", 2002 (read). https://courses.ischool.berkeley.edu/i247/s04/resources/p362-hornbaek.pdf
8. Buering, Gerken and Reiterer, "Usability of overview-supported zooming on small screens with regard to individual differences in spatial ability", 2006 (read: the abstract). https://kops.uni-konstanz.de/entities/publication/4944effb-4bcc-4178-b515-5e27508b8e7f

Touching

9. W3C, WCAG 2.2, "Dragging Movements" (read). https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html
10. W3C, WCAG 2.2, "Pointer Gestures" (read). https://www.w3.org/WAI/WCAG22/Understanding/pointer-gestures.html
11. W3C, WCAG 2.2, "Target Size (Minimum)" (read). https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
12. W3C, WCAG 2.2, "Target Size (Enhanced)" (read). https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html
13. Apple, Human Interface Guidelines, "Accessibility" (read). https://developer.apple.com/design/human-interface-guidelines/accessibility
14. Google, Android accessibility help, "Touch target size" (read). https://support.google.com/accessibility/android/answer/7101858

Modes, second steps, and what to say when something cannot be done

15. Nielsen Norman Group, "Modes in User Interfaces: When They Help and When They Hurt" (read). https://www.nngroup.com/articles/modes/
16. Apple, Human Interface Guidelines, "Segmented controls" (read). https://developer.apple.com/design/human-interface-guidelines/segmented-controls
17. Nielsen Norman Group, "Confirmation Dialogs Can Prevent User Errors - If Not Overused" (read). https://www.nngroup.com/articles/confirmation-dialog/
18. Microsoft, Windows guidelines, "Confirmations" (read). https://learn.microsoft.com/en-us/windows/win32/uxguide/mess-confirm
19. Apple, Human Interface Guidelines, "Action sheets" and "Alerts" (read). https://developer.apple.com/design/human-interface-guidelines/action-sheets
20. GitHub Primer, "Confirmation dialog" (read). https://primer.style/product/components/confirmation-dialog/guidelines
21. Nielsen Norman Group, "Error-Message Guidelines" (read). https://www.nngroup.com/articles/error-message-guidelines/
22. Nielsen Norman Group, "10 Usability Heuristics for User Interface Design" (read). https://www.nngroup.com/articles/ten-usability-heuristics/

Words

23. Nielsen Norman Group, "Category Names Suck" (read). https://www.nngroup.com/articles/category-names-suck/
24. Nielsen Norman Group, "Toggle-Switch Guidelines" (read). https://www.nngroup.com/articles/toggle-switch-guidelines/
25. Nielsen Norman Group, "UI Copy" (read). https://www.nngroup.com/articles/ui-copy/
26. Microsoft, "Toggle switches" (read). https://learn.microsoft.com/en-us/windows/apps/design/controls/toggles
27. Apple, Human Interface Guidelines, "Writing" and "Toggles" (read). https://developer.apple.com/design/human-interface-guidelines/writing
28. GOV.UK Service Manual, "Writing for user interfaces" (read). https://www.gov.uk/service-manual/design/writing-for-user-interfaces
29. Nielsen Norman Group, "The Power of Defaults" (read). https://www.nngroup.com/articles/the-power-of-defaults/

Programs for radio, and instruments

30. SDR++, `core/src/gui/tuner.cpp` and its manual (read). https://github.com/AlexandreRouma/SDRPlusPlus/blob/master/core/src/gui/tuner.cpp and https://www.sdrpp.org/manual.pdf
31. CubicSDR, `src/FrequencyDialog.cpp` and its manual (read). https://github.com/cjcliffe/CubicSDR/blob/master/src/FrequencyDialog.cpp and https://cubicsdr.readthedocs.io/en/latest/application-window.html
32. SDRuno, User Manual (read: a copy that is not the maker's). https://wtfda.org/wp-content/uploads/SDRs/SDRuno_User_Manual.pdf
33. OpenWebRX+, the page and the server as upstream has them (read). https://github.com/luarvique/openwebrx
34. Rigol, DSA800 User's Guide (read). https://people.ece.ubc.ca/~eng-services/files/manuals/Man_SA_Rigol-DSA800.pdf
35. Keysight, FieldFox help, spectrum analyzer mode (read). https://helpfiles.keysight.com/csg/D_Series_FieldFox_WebHelp/n9918-90020/ch9_sa/ch9_sa.htm
36. tinySA, its menus, and the NanoVNA guide (read). https://tinysa.org/wiki/pmwiki.php?n=Main.FREQ and https://cho45.github.io/NanoVNA-manual/
37. PortaPack Mayhem, `firmware/application/ui/ui_receiver.hpp` (read). https://github.com/portapack-mayhem/mayhem-firmware/blob/next/firmware/application/ui/ui_receiver.hpp
38. Adobe community, a thread on the zoom navigator of Audition (second hand). https://community.adobe.com/t5/audition-discussions/little-tiny-imported-clips/m-p/10281320
39. Tektronix, 5 Series quick start, as a manual site has it (read). https://www.manualslib.de/manual/854375/Tektronix-5-Serie.html?page=37
40. Pico Technology, PicoScope 6 training manual (read). https://www.batronix.com/files/Pico/PicoScope2000/Downloads/PicoScope_6_Training_Manual.pdf
41. Highcharts Stock, "Navigator" (read). https://www.highcharts.com/docs/stock/navigator and https://api.highcharts.com/highstock/navigator.handles
42. D3, "d3-brush" (read). https://d3js.org/d3-brush
43. Burigat and Chittaro, "On the effectiveness of Overview+Detail visualization on mobile devices", 2013 (second hand: the abstract in an excerpt). https://link.springer.com/article/10.1007/s00779-011-0500-3
44. Gqrx, `src/applications/gqrx/mainwindow.cpp`, and its author on its mailing list (read). https://github.com/gqrx-sdr/gqrx/blob/master/src/applications/gqrx/mainwindow.cpp and https://groups.google.com/g/gqrx/c/bVGQ6wDVghg
45. Icom, IC-7300 manual, page 67, and the notice for firmware 1.40 (read). https://www.manualslib.com/manual/1106166/Icom-Ic-7300.html?page=67 and https://icomfrance.com/uploads/files/produit/not-IC-7300_ENG_Info_V140_0a-en.pdf
46. Yaesu, FTDX10 manual, page 22 (read). https://www.manualslib.com/manual/2150765/Yaesu-Ftdx10.html?page=22
47. RF Analyzer, its documentation (read). https://demantz.github.io/RFAnalyzer/

Editors, charts and maps

48. Ableton Live manual, "Arrangement View" (read). https://www.ableton.com/en/manual/arrangement-view/
49. Steinberg, Nuendo 13 manual, "Overview Line" (read). https://steinberg.help/nuendo/v13/en/cubase_nuendo/topics/project_window/project_window_overview_line_c.html
50. iZotope RX 9 help, "Spectrogram/Waveform Display" (read). https://s3.amazonaws.com/izotopedownloads/docs/rx9/en/spectrogram-waveform-display/index.html
51. Sound Forge help, "Data windows" (read). https://cdn.borisfx.com/borisfx/Documentation/soundforge/2026/en/content/data_windows.htm
52. Steinberg, WaveLab manual, "Audio Editor Window" (read). https://steinberg.help/wavelab_cast/v2/en/wavelab/topics/audio_files_editing/audio_editor_window_r.html
53. Apple, Logic Pro 10.2.1 help, "Audio File Editor interface" (read). https://help.apple.com/logicpro/mac/10.2.1/en.lproj/lgcp2158cc79.html
54. Reason 13 manual, "Common operations and concepts" (read). https://docs.reasonstudios.com/reason13/common-operations-and-concepts
55. Ardour manual, "The Summary" (read). https://manual.ardour.org/ardours-interface/the-summary/
56. Production Expert, on the Universe window of Pro Tools (second hand: not Avid's own). https://www.production-expert.com/production-expert-1/how-to-use-the-pro-tools-universe-and-video-universe-windows
57. FL Studio manual, "Playlist" (read). https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/playlist.htm
58. Kdenlive manual, "Timeline" (read). https://docs.kdenlive.org/en/user_interface/timeline.html
59. Visual Studio Code, "User interface" (read). https://code.visualstudio.com/docs/getstarted/userinterface
60. OpenLayers, "OverviewMap" (read). https://openlayers.org/en/latest/apidoc/module-ol_control_OverviewMap-OverviewMap.html
61. SDRangel, its notes on the spectrum and on its plugins (read). https://github.com/f4exb/sdrangel/blob/master/sdrgui/gui/spectrum.md
62. CubicSDR manual, "Application window" (read). https://cubicsdr.readthedocs.io/en/latest/application-window.html
63. WiNRADiO, G31DDC (read). https://winradio.com/home/g31ddc.htm
64. Airspy, "SDR# Big Book", 2024, page 29 (read). https://airspy.com/downloads/SDRsharp_Big_Book_2024.pdf
65. HDSDR, its questions and answers and its keys (read). https://www.hdsdr.de/faq.html and https://hdsdr.de/hdsdr_keyboard_shortcuts.htm
66. KiwiSDR, README (read). https://github.com/jks-prv/KiwiSDR
67. PhantomSDR, README (read). https://github.com/PhantomSDR/PhantomSDR

Names that lie over each other

68. Nielsen Norman Group, "Maps and Location Finders on Mobile Devices", 2014 (read). https://www.nngroup.com/articles/mobile-maps-locations/
69. Apple, Human Interface Guidelines, "Maps", and MapKit on clustering annotations (read). https://developer.apple.com/design/human-interface-guidelines/maps and https://developer.apple.com/documentation/mapkitjs/clustering-annotations
70. Leaflet.markercluster, README (read). https://github.com/Leaflet/Leaflet.markercluster/blob/master/README.md
71. Google Maps Platform, "Marker clustering", and the source of its clusterer (read). https://developers.google.com/maps/documentation/javascript/marker-clustering
72. RF Analyzer, `AnalyzerSurface.kt` and `MainViewModel.kt` (read). https://github.com/demantz/RFAnalyzer/blob/HEAD/app/src/main/java/com/mantz_it/rfanalyzer/ui/AnalyzerSurface.kt
73. Gqrx, `src/qtgui/plotter.cpp` (read). https://github.com/gqrx-sdr/gqrx/blob/master/src/qtgui/plotter.cpp
74. KiwiSDR, `web/openwebrx/openwebrx.js` and `rx/rx_cmd.cpp` (read). https://github.com/jks-prv/Beagle_SDR_GPS/blob/master/web/openwebrx/openwebrx.js
75. WebSDR, the script of one public receiver (read). http://websdr.ewi.utwente.nl:8901/websdr-base.js
76. SDR++, `misc_modules/frequency_manager/src/main.cpp` (read). https://github.com/AlexandreRouma/SDRPlusPlus/blob/master/misc_modules/frequency_manager/src/main.cpp
77. Been, Daiches and Yap, "Dynamic Map Labeling", 2006 (read). https://cs.nyu.edu/visual/home/pub/infovis06.pdf
78. Vogel and Baudisch, "Shift: A Technique for Operating Pen-Based Interfaces Using Touch", 2007 (read). https://projects.csail.mit.edu/hci-reading/papers/chi2007-vogel.pdf
79. vis-timeline, its options (read). https://visjs.github.io/vis-timeline/docs/timeline/
80. Highcharts Stock, flags: `allowOverlapX` and `stackDistance` (read). https://api.highcharts.com/highstock/plotOptions.flags.allowOverlapX
81. REAPER, what is new in its versions (read). https://www.reaper.fm/whatsnew.txt
82. Apple, Logic Pro, "Rename markers" (read). https://support.apple.com/guide/logicpro/rename-markers-lgcp4d438ec1/mac
83. Microsoft, "Semantic zoom" (read). https://learn.microsoft.com/en-us/windows/apps/design/controls/semantic-zoom
84. Bederson and Hollan, "Pad++: A Zooming Graphical Interface for Exploring Alternate Interface Physics", 1994 (read). http://www.cs.umd.edu/hcil/pad++/papers/uist-94-pad/uist-94-pad.pdf
85. Nielsen Norman Group, "Touch Targets on Touchscreens" (read). https://www.nngroup.com/articles/touch-target-size/

A button that stays on, what is hidden, and what steps back

86. Nielsen Norman Group, "State-Switch Controls: The Infamous Case of the 'Mute' Button" (read twice). https://www.nngroup.com/articles/state-switch-buttons/
87. W3C, ARIA Authoring Practices Guide, "Button" (read twice). https://www.w3.org/WAI/ARIA/apg/patterns/button/
88. Kuric, "What Makes A Great Toggle Button? (Case Study, Part 2)", Smashing Magazine, 2022 (read twice). https://www.smashingmagazine.com/2022/08/toggle-button-case-study-part-2/
89. W3C, WCAG 2.2, "Contrast (Minimum)" (read twice), and "Use of Color" and "Non-text Contrast" (read). https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
90. W3C, WCAG 2.2, "Keyboard" and "Pointer Cancellation" (read). https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html and https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html
91. Apple, Human Interface Guidelines, "Tab bars" (read twice). https://developer.apple.com/design/human-interface-guidelines/tab-bars
92. Apple, Human Interface Guidelines, "Context menus" (read twice) and "Gestures" (read). https://developer.apple.com/design/human-interface-guidelines/context-menus and https://developer.apple.com/design/human-interface-guidelines/gestures
93. Apple, Human Interface Guidelines, "Toggles" and "Lists and tables" (read). https://developer.apple.com/design/human-interface-guidelines/toggles
94. Google, Material Design as it first was, "Lists: controls" (read; what stands in its place now could not be read). https://m1.material.io/components/lists-controls.html
95. Pong, thesis, 2020, chapter 8: what Pong and Malacria found in 2019 about what a swipe brings up on an iPhone (read). https://pepite-depot.univ-lille.fr/LIBRE/EDSPI/2020/50376-2020-Pong.pdf
96. Arleth, Damkjaer and Knoche, "But Wait, There's More! A Deeper Look into Gestures on Touch Interfaces", 2020 (read). https://vbn.aau.dk/ws/portalfiles/portal/313255981/_But_Wait_Theres_More_A_Deeper_Look_into_Gestures_on_Touch_Interfaces_conference_3_.pdf
97. Munir and Murano, "The Usability of Hidden Functional Elements in Mobile User Interfaces", 2023 (read). https://scitepress.org/publishedPapers/2023/118277/pdf/index.html
98. Sellen, Kurtenbach and Buxton, "The Prevention of Mode Errors Through Sensory Feedback", 1992 (read). https://billbuxton.com/ModeErrors.html
99. Parhi, Karlson and Bederson, "Target Size Study for One-Handed Thumb Use on Small Touchscreen Devices", 2006 (read: the abstract). https://www.microsoft.com/en-us/research/publication/target-size-study-for-one-handed-thumb-use-on-small-touchscreen-devices/
100. Chart.js, "Legend" (read). https://www.chartjs.org/docs/latest/configuration/legend.html
101. Nielsen Norman Group, "Designing Effective Contextual Menus: 10 Guidelines" (read). https://www.nngroup.com/articles/contextual-menus-guidelines/
102. Nielsen Norman Group, "Icon Usability" (read). https://www.nngroup.com/articles/icon-usability/
103. Findlater and McGrenere, "A Comparison of Static, Adaptive, and Adaptable Menus", 2004 (read). https://www.cs.ubc.ca/labs/edapt/papers/findlater2004.pdf
104. Nielsen Norman Group, "Proximity Principle in Visual Design" and "Spatial Memory: Why It Matters for UX Design" (read). https://www.nngroup.com/articles/gestalt-proximity/ and https://www.nngroup.com/articles/spatial-memory/
105. Android developers, "Navigation bar" (read). https://developer.android.com/develop/ui/compose/components/navigation-bar
106. Webex, "Innovation Behind Webex Mute", 2022 (read: what a maker says of its own product). https://blog.webex.com/collaboration/video-conferencing/webex-audio-mute/

Muting at mixers

107. Soundcraft, Ui24R User Manual (read twice: a dealer's copy). https://www.markertek.com/Attachments/Manuals/Soundcraft/5076585-Manual.pdf
108. Yamaha, MonitorMix V2.4 User Guide (read twice). https://data.yamaha.com/files/download/other_assets/2/3236462/MonitorMix_v24_User_Guide_En_G0.pdf
109. Yamaha, StageMix User Guides for CL and TF (read). https://usa.yamaha.com/files/download/other_assets/8/1238368/cl_stagemix_en_ug_v8_a0.pdf and https://usa.yamaha.com/files/download/other_assets/7/392777/tf_stagemix_en_ug_v45_g0.pdf
110. Mackie, Master Fader 5 Reference Guide (read: a distributor's copy). https://www.ambertech.com.au/Documents/Master%20Fader_V5_0_RG-compressed.pdf
111. Allen & Heath, CQ User Guide (read: a dealer's copy). https://www.canford.co.uk/ProductResources/resources/A/Allen%20&%20Heath/Allen%20and%20Heath%20CQ%20User_Guide_V1_2_0_iss4.pdf
112. Behringer, the X AIR manuals for Android and iPad (read: a copy that is not the maker's). https://redtide.github.io/wiki-x-air/en/06_-_x-air_for_android
113. Mixing Station, its documentation (read). https://mixingstation.app/ms-docs/ui-controls
114. PreSonus, UC Surface and QMix-UC manuals (read: shops' copies). https://images.thomann.de/pics/atg/atgdata/document/manual/studiolivesoftware_referencemanual_en_v6_210220171.pdf and https://www.adorama.com/col/productManuals/PR2779200310.pdf
115. RME, Babyface Pro FS manual, on TotalMix FX (read). https://www.rme-audio.de/downloads/bface_pro_fs_e.pdf
116. Apple, Logic Remote and Logic Pro guides, on muting (read). https://support.apple.com/guide/logicremote-logicpro-ipad/chsbd58e2a9c/ipados and https://support.apple.com/guide/logicpro/lgcpbc21a09d/mac
117. Apple, GarageBand for iPhone guide (read). https://support.apple.com/guide/garageband-iphone/chsb34b9a7c/ios
118. Ableton, Live 12 manual, "Mixing", and the manual of Note (read). https://www.ableton.com/en/live-manual/12/mixing/ and https://www.ableton.com/en/note/manual/
119. Image-Line, FL Studio manual, "Mixer" (read). https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/mixer.htm
120. Ardour manual, "Muting and Soloing" (read). https://manual.ardour.org/mixing/muting-and-soloing/
121. OBS Studio, "Audio Mixer Guide" (read). https://obsproject.com/kb/audio-mixer-guide
122. Garmin, GMA 345 Pilot's Guide (read). https://static.garmin.com/pumac/190-01878-01_d.pdf
123. Allen & Heath's forum, on mutes touched by mistake and on "Mute enable" taken for a fault (second hand). https://forums.allen-heath.com/forums/topic/any-way-to-disable-mute-and-channel-onoff and https://forums.allen-heath.com/t/mute-issue-after-app-update/27974
124. Sound On Sound, on Avid's Pro Tools Control (second hand). https://www.soundonsound.com/reviews/avid-pro-tools-control
125. Mycroft, Stockman and Reiss, "Audio Mixing Displays: The Influence of Overviews on Information Search and Critical Listening", 2015 (read). https://joshreiss.github.io/documents/2015/Mycroft%20Stockman%20Reiss%20-%20CMMR2015.pdf

Silencing one of many, in scanners and their programs

126. Uniden, SDS100 Owner's Manual (read: a copy that is not the maker's). https://www.rigpix.com/bearcat/sds100_manual.pdf
127. Uniden, HomePatrol-II Owner's Manual (read). https://cdn.shopify.com/s/files/1/0570/0177/1148/files/HOMEPATROL-2om.pdf
128. Uniden, BCD436HP and BC785D manuals, as manual sites have them (read). https://manualslib.com/manual/620407/Uniden-Bcd436hp.html?page=28 and https://office.manualsonline.com/manuals/mfg/uniden/bc785d_1.html?p=37
129. Whistler, WS1040 and TRX-1 manuals (read: copies that are not the maker's). https://www.rigpix.com/whistler/ws1040_manual.pdf and https://rigpix.com/whistler/trx1_manual.pdf
130. Motorola Solutions, APX 6000XE Model 2 User Guide (read). https://www.motorolasolutions.com/content/dam/msi/docs/products/apx/apx6000-xemodel2-userguide.pdf
131. Motorola, MCC 7500 operator guide, as a manual site has it (read). https://manualslib.com/manual/1963751/Motorola-Mcc-7500.html?page=12
132. Rdio Scanner, its source, its guide and its discussion 218 (read). https://github.com/chuot/rdio-scanner and https://github.com/chuot/rdio-scanner/discussions/218
133. SDRTrunk, its wiki and its source (read). https://github.com/DSheirer/sdrtrunk/wiki/Aliases
134. OP25, `trunking.py` and its web page (read). https://github.com/boatbod/op25
135. ham2mon, README (read). https://github.com/madengr/ham2mon
136. trunk-player, `trunkplayer.js` and its stylesheet (read). https://github.com/ScanOC/trunk-player
137. OpenMHz, its source (read). https://github.com/openmhz/trunk-server
138. RadioReference, its wiki and its forums, on avoids and on lockouts that were forgotten (second hand). https://wiki.radioreference.com/index.php/Avoids

How wide the band is

139. SoapySDR, `Device.hpp`; librtlsdr and rtl_sdr (read). https://github.com/pothosware/SoapySDR/blob/master/include/SoapySDR/Device.hpp and https://github.com/osmocom/rtl-sdr
140. SDR++, Gqrx, CubicSDR, SDRangel, RF Analyzer and KiwiSDR, their sources and manuals on the sample rate and the filter, and the analysers tinySA and Anritsu on span (read). https://github.com/AlexandreRouma/SDRPlusPlus , https://github.com/gqrx-sdr/gqrx , https://github.com/cjcliffe/CubicSDR , https://github.com/f4exb/sdrangel , https://github.com/demantz/RFAnalyzer , https://tinysa.org/wiki/pmwiki.php?n=Main.FREQ
141. HDSDR, its questions and answers (read), and SDR Console's forum (second hand). https://www.hdsdr.de/faq.html and https://forum.sdr-radio.com/viewtopic.php?p=5788
142. rtl-sdr.com, "SDRSharp Users Guide" (second hand: not Airspy's own). https://www.rtl-sdr.com/sdrsharp-users-guide/
143. SDR++, its manual (read). https://www.sdrpp.org/manual.pdf
144. Airspy, SpyServer quick start (read). https://airspy.com/quickstart/
145. Great Scott Gadgets, HackRF, "Sampling Rate and Baseband Filters", and `hackrf_transfer.c` (read). https://github.com/greatscottgadgets/hackrf/blob/main/docs/source/sampling_rate.rst

How wide a channel is

146. Title 47 of the Code of Federal Regulations, sections 95.1773, 95.1775, 95.573, 95.575, 95.2773, 95.2775, 95.973, 95.975, 90.209, 90.203, 90.213, 2.202, 80.205, 87.137, 73.44 and 73.317, as reproduced by Cornell's Legal Information Institute (read). https://www.law.cornell.edu/cfr/text/47/95.1773
147. Nautel, NG300 data sheet, and Contelec, weather radio transmitters (read). https://nautelnav.com/content/user_files/2023/05/NG300_ss_1.3.pdf and https://contelec.com/weather-radio
148. IARU Region 1, VHF Managers Handbook, version 10.03, February 2026 (read). https://www.iaru-r1.org/wp-content/uploads/2026/02/VHF_Handbook_V10_03_final.pdf
149. SDR++ `decoder_modules/radio/src/demodulators`, Gqrx `src/qtgui/dockrxopt.cpp`, SDRangel `plugins/channelrx/demodnfm/nfmdemodsettings.cpp`, CubicSDR `src/modules/modem/analog`, KiwiSDR `web/openwebrx/openwebrx.js` (read, 2026-12-09). https://github.com/AlexandreRouma/SDRPlusPlus , https://github.com/gqrx-sdr/gqrx , https://github.com/f4exb/sdrangel , https://github.com/cjcliffe/CubicSDR , https://github.com/jks-prv/Beagle_SDR_GPS
150. Uniden, SDS100 owner's manual, band defaults (read, on a host of manuals), and Uniden's wiki on modulation (read). https://www.manualslib.com/manual/1380973/Uniden-Sds100.html?page=52 and https://info.uniden.com/twiki/bin/view/UnidenMan4/SetModulation

Where the buttons of the zoom zoom

151. SDR++, `core/src/gui/main_window.cpp` (read). https://github.com/AlexandreRouma/SDRPlusPlus/blob/master/core/src/gui/main_window.cpp
152. Gqrx, `src/qtgui/plotter.cpp` and `src/qtgui/dockfft.ui` (read). https://github.com/gqrx-sdr/gqrx/blob/master/src/qtgui/plotter.cpp
153. KiwiSDR, `web/openwebrx/openwebrx.js` (`zoom_step`) and `web/extensions/ext.js` (read). https://github.com/jks-prv/Beagle_SDR_GPS/blob/master/web/openwebrx/openwebrx.js
154. Audacity, manual, "View Menu: Zoom" (read). https://manual.audacityteam.org/man/view_menu_zoom.html

What follows a pointer, where there is no pointer

155. MDN, the media feature `any-hover` (second hand: from search results, the page not opened). https://developer.mozilla.org/en-US/docs/Web/CSS/@media/any-hover
156. Mozilla, bug 1747942, a Surface Laptop 4 with a touch screen and a trackpad answering `hover: none` and `any-hover: none` (second hand: from search results; closed, the fix not checked). https://bugzilla.mozilla.org/show_bug.cgi?id=1747942
157. W3C CSS working group, "[css-mediaqueries-4] any-hover:none is slightly pointless in current implementation?" (second hand: from search results). https://lists.w3.org/Archives/Public/public-css-archive/2024Sep/0580.html

Tags on bookmarks

158. Gqrx, release notes, 2.17: "Only show bookmarks for active tag groups in the panadapter" (second hand: from search results, the file not opened). https://sources.debian.org/src/gqrx-sdr/2.17.6-2/resources/news.txt
159. rtl-sdr.com, "Fork of SDR# with Added Features", which lists a group per entry, scanning a group, and the chosen group being remembered (second hand: from search results). https://www.rtl-sdr.com/fork-sdr-added-features/
160. RadioReference, "sdr sharp freq manager show spectrum", on names from the frequency manager being drawn on the spectrum or not (second hand: from search results). https://forums.radioreference.com/software-defined-radio/366224-sdr-sharp-freq-manager-show-spectrum.html
