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
- **A label is a word or two, and the word the trade uses.** A switch is named for what is there when it
  is on, and reads right with "on" or "off" after it. Words made up for the occasion are skipped by
  readers [23][24][25][26][27][28].
- From the owner, not from reading: **few words on a page of controls**, and a caution stands where
  something is allowed, not where it is used. **What belongs to something looks it**: set in under its
  switch, or enclosed with its line. **Motion is fast** (150 ms) and only shows what opened. **Nothing
  imitates a piece of equipment.**

## Decisions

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

## Not known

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
