import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def bundle(name):
    """
    The files a bundle of scripts is made of, in their order (owrx/controllers/assets.py).
    """
    source = read("owrx", "controllers", "assets.py")
    files = re.search(r'"{0}":\s*\[(.*?)\]'.format(re.escape(name)), source, re.S).group(1)
    return re.findall(r'"([^"]+)"', files)


class PhoneLayoutTest(unittest.TestCase):
    """
    The layout for phones (htdocs/lib/Phone.js, Fader.js, htdocs/css/phone.css) lays the receiver's own page
    out anew. It leans on that page in ways nothing else would notice when they break: on functions it runs
    after, on elements it moves, on the colours of the themes. This checks those. What the layout does in
    a page is checked by devtools/phone_check.js.
    """

    @classmethod
    def setUpClass(cls):
        cls.phone = read("htdocs", "lib", "Phone.js")
        cls.css = read("htdocs", "css", "phone.css")
        cls.html = read("htdocs", "index.html")
        cls.scripts = bundle("receiver.js")
        cls.page = "\n".join(read("htdocs", f) for f in cls.scripts if f not in ("lib/Phone.js", "lib/Fader.js"))

    def testItIsPartOfThePage(self):
        self.assertIn("lib/Fader.js", self.scripts)
        # after the others: they say what they do when the page is ready, and the layout comes after that
        self.assertEqual("lib/Phone.js", self.scripts[-1])
        self.assertIn('href="static/css/phone.css"', self.html)

    def testThePageAsksItWhatAPhoneChanges(self):
        # after the stylesheets and what the page says about the screen, which is what it changes
        head = self.html[: self.html.index("</head>")]
        ask = head.index("Phone.head()")
        for before in ['id="openwebrx-css-themes"', 'name="viewport"', 'name="theme-color"']:
            self.assertIn(before, head)
            self.assertLess(head.index(before), ask, "{0} has to come before Phone.head()".format(before))
        # an older bundle, as a browser may still have it, has no layout: the page must not stop at that
        self.assertIn("if (window.Phone) Phone.head();", head)

    def testEveryFunctionItFollowsIsThere(self):
        followed = re.findall(r"after\(([\w.]+), '(\w+)'", self.phone)
        self.assertGreater(len(followed), 10)
        for owner, name in followed:
            if owner == "window":
                defined = re.search(r"^function {0}\(".format(name), self.page, re.M)
            elif owner.endswith(".prototype"):
                defined = re.search(r"{0}\.{1}\s*=\s*function".format(re.escape(owner), name), self.page)
            else:
                # UI.toggleNR = function, or Mixer = { available: function
                defined = re.search(
                    r"{0}\.{1}\s*=\s*function|\b{1}\s*:\s*function".format(re.escape(owner), name), self.page
                )
            self.assertIsNotNone(defined, "Phone.js runs after {0}.{1}, which is not in the page".format(owner, name))

    def testEveryFunctionItReplacesIsThere(self):
        for name in re.findall(r"window\.(\w+) = function", self.phone):
            self.assertRegex(self.page, r"(?m)^function {0}\(".format(name))

    def testWhatItMovesIsOnThePage(self):
        # found by their names, wherever on the page they are
        moved = set(re.findall(r"\$\('#(openwebrx-[\w-]+)'\)", self.phone))
        moved |= set(re.findall(r"getElementById\('(openwebrx-[\w-]+)'\)", self.phone))
        self.assertGreater(len(moved), 15)
        made_by_script = {"openwebrx-message-bubble"}
        for name in sorted(moved - made_by_script):
            self.assertIn('id="{0}"'.format(name), self.html, "Phone.js looks for #{0}".format(name))

    def testNothingOfItReachesThePageOfADesk(self):
        # every rule hangs on html.ph, which is set on a phone and nowhere else
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        css = re.sub(r"@(media|supports)[^{]*\{", "", css)
        for selectors in re.findall(r"(?:^|\})\s*([^{}@]+?)\s*\{", css):
            for selector in selectors.split(","):
                selector = selector.strip()
                if not selector:
                    continue
                self.assertTrue(selector.startswith("html.ph"), "a rule for everybody in phone.css: {0}".format(selector))

    def testEveryThemeIsOneHere(self):
        # themes.css is out of the way in this layout, so what a theme is has to be said twice
        themes = re.findall(r'<option value="([a-z-]+)">', self.html[self.html.index('id="openwebrx-themes-listbox"'):].split("</select>")[0])
        for theme in themes:
            if theme == "default":
                # no theme at all, which is the grey the page has without one
                self.assertIn("body:not(.has-theme)", self.css)
            else:
                self.assertIn("body.theme-{0} ".format(theme), self.css, "the theme {0} is not in phone.css".format(theme))

    def testTheColoursOfTheThemesAgree(self):
        themes = read("htdocs", "css", "themes.css")
        phosphor = dict(re.findall(r"body\.theme-(phosphor-[a-z]+)\s*\{[^}]*--phosphor:\s*(#[0-9A-Fa-f]{6})", themes))
        here = dict(re.findall(r"body\.theme-(phosphor-[a-z]+)\s*\{[^}]*--phosphor:\s*(#[0-9A-Fa-f]{6})", self.css))
        self.assertEqual({k: v.upper() for k, v in phosphor.items()}, {k: v.upper() for k, v in here.items()})
        # the themes of one hue: the two colours each is made of
        plain = {
            name: (one.upper(), two.upper())
            for name, one, two in re.findall(
                r"body\.theme-([a-z]+)\s*\{\s*--theme-color1:\s*(#[0-9A-Fa-f]{6});\s*--theme-color2:\s*(#[0-9A-Fa-f]{6})", themes
            )
        }
        ours = {
            name: (one.upper(), two.upper())
            for name, one, two in re.findall(r"body\.theme-([a-z]+)\s*\{\s*--t1:\s*(#[0-9A-Fa-f]{6});\s*--t2:\s*(#[0-9A-Fa-f]{6})", self.css)
        }
        self.assertGreater(len(ours), 5)
        for name, colours in ours.items():
            if name == "night":
                # its first colour is a bright one, which is no ground to read on: here it starts from its dark one
                self.assertEqual(plain[name][1], colours[0])
                continue
            self.assertEqual(plain[name], colours, "the theme {0} has other colours in phone.css".format(name))

    def testTheWaterfallAndTheSpectrumStandUnderOneSwitch(self):
        # one switch over both, and the two set in under it, on the page of a desk; the layout for
        # phones moves the three, so they have to be there by these names
        lines = re.findall(r'<div class="(openwebrx-panel-line[^"]*)">\s*<label[^>]*>\s*<input id="openwebrx-(\w+)-checkbox"[^>]*onchange="([^"]*)"', self.html)
        found = {name: (classes, does) for classes, name, does in lines}
        self.assertEqual("UI.toggleVisualization(this.checked);", found["visualization"][1])
        self.assertNotIn("openwebrx-panel-subline", found["visualization"][0])
        for name, does in (("waterfall", "UI.toggleWaterfall(this.checked);"), ("spectrum", "UI.toggleSpectrum(this.checked);")):
            self.assertEqual(does, found[name][1])
            self.assertIn("openwebrx-panel-subline", found[name][0], "{0} is not set in under the switch over both".format(name))
        order = [name for _, name, _ in lines]
        self.assertEqual(["visualization", "waterfall", "spectrum"], order[order.index("visualization"):][:3])
        for name in ("visualization", "waterfall", "spectrum"):
            self.assertIn("$('#openwebrx-{0}-checkbox')".format(name), self.phone)
        # both are set at once as the page starts: one after the other, the first stores the second as it is not yet
        ui = read("htdocs", "lib", "UI.js")
        loading = ui[ui.index("UI.loadSettings = function"):ui.index("UI.loadAudioSettings")]
        self.assertIn("this.loadVisualization();", loading)
        self.assertNotIn("toggleSpectrum", loading)
        self.assertNotIn("toggleWaterfall", loading)

    def testItsScriptsAreWrittenInAscii(self):
        # a character outside of ASCII is written by its code: how one arrives in a browser depends on
        # what the file was written and served as, and an editor may put the character where a code was meant
        for name in ("Phone.js", "Fader.js"):
            source = read("htdocs", "lib", name)
            found = sorted(set(re.findall(r"[^\x00-\x7f]", source)))
            self.assertEqual([], ["U+{0:04X}".format(ord(c)) for c in found], "characters outside of ASCII in {0}".format(name))

    def testTheBarForAllOfTheBandIsThereByItsSwitch(self):
        # one switch says whether it is there, whatever is shown of the band: no rule shows it for
        # another reason, which would have it on the page with its switch off
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        shown = re.findall(r"([^{}]*\.ph-overview-row[^{}]*)\{[^}]*display:\s*flex", css)
        self.assertEqual(1, len(shown))
        self.assertIn('body[data-ph-overview="1"]', shown[0])
        self.assertNotIn("visualization-off", shown[0])
        self.assertIn("ph-overview-checkbox", self.phone)
        # on unless somebody has switched it off
        self.assertIn("Phone.store.get('overview', true)", self.phone)

    def testTheKeysForAFrequencyComeUpForTuning(self):
        # what moves the band for everybody is chosen each time, never left over from the last time:
        # nothing keeps what the keys were for
        keypad = self.phone[self.phone.index("Phone.keypad = {"):self.phone.index("// ------------------------------------------------------------------ what a finger does")]
        opening = keypad[keypad.index("    open: function(what) {"):keypad.index("    close: function() {")]
        self.assertIn("this.set(what === 'center' && UI.bandMoves ? 'center' : 'tune');", opening)
        self.assertNotIn("Phone.store", keypad)
        self.assertNotIn("localStorage", keypad)
        # a frequency outside of the band is offered a move of the band, and asks nothing of the receiver by itself
        going = keypad[keypad.index("    go: function(unit) {"):keypad.index("    around: function(hz) {")]
        self.assertIn("this.offered = hz;", going)
        self.assertNotIn("ws.send", going)
        self.assertNotIn("this.ask(", going)

    def testABandThatWasMovedIsNoProfiles(self):
        # the page of either layout shows no profile for a band that is not where its profile has it,
        # and goes by what the receiver says about that, not by what it remembers
        page = read("htdocs", "openwebrx.js")
        self.assertIn("if ('profile_center_freq' in config)", page)
        self.assertRegex(page, r"(?m)^function profile_show\(")
        self.assertRegex(page, r"(?m)^function band_moved\(")
        # wherever the list of profiles is given a value, it is by that one function
        self.assertEqual(1, len(re.findall(r"val\(currentprofile\.toString\(\)\)", page)))
        # no profile is nothing to ask the receiver for
        changed = page[page.index("function sdr_profile_changed()"):]
        self.assertLess(changed.index("if (!value) return;"), changed.index("selectprofile"))
        # the layout for phones leaves the place of the name empty then
        self.assertIn("hasClass('openwebrx-no-profile')", self.phone)

    def testTheFlagsOverTheScaleAreThePagesOwn(self):
        # Flags that would lie over each other are shown as one, which is ours. The flags themselves stay
        # what the page makes and where it puts them: it is asked where they are, by the class it gives
        # them and by where it positions them, and both have to be as they are leaned on here.
        bar = read("htdocs", "lib", "BookmarkBar.js")
        self.assertIn('<div class="bookmark"', bar)
        self.assertIn("$(this).css('left', scale_px_from_freq($(this).data('frequency'), range));", bar)
        # the page clears out its own flags only, so ours stay
        self.assertIn("this.$container.find('.bookmark').remove();", bar)
        self.assertIn("after(BookmarkBar.prototype, 'position'", self.phone)
        self.assertIn("after(BookmarkBar.prototype, 'render'", self.phone)
        # one of ours is not one of the page's: a touch on it must not be taken for a touch on a bookmark
        self.assertNotRegex(self.phone, r"className = '[^']*\bbookmark\b")

    def testWhatIsOnAChannelShowsInTwoColumnsToo(self):
        # The page of a desk has a rule of its own for a line of a zone of more than ten channels, which
        # are in two columns. What a line is like here has to outweigh that, and must not outweigh what
        # follows it here: a rule that names the two columns is heavier than the rules for a channel
        # that somebody is on, which then did not show there.
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        self.assertNotRegex(css, r"\.openwebrx-channels\.many\s+\.openwebrx-channel\b")
        self.assertIn("html.ph .openwebrx-channels .openwebrx-channel {", css)
        base = css.index("html.ph .openwebrx-channels .openwebrx-channel {")
        for state in ("signal", "active", "picked"):
            rule = "html.ph .openwebrx-channel.{0} {{".format(state)
            self.assertIn(rule, css)
            self.assertLess(base, css.index(rule), "what a line is like has to come before what {0} makes of it".format(state))

    def testTheMixerStandsNextToTheChannels(self):
        # both are about the channels of the zones: the one is a step from the other
        tabs = self.phone[self.phone.index('<nav class="ph-tabs">'):self.phone.index("</nav>")]
        self.assertEqual(["tune", "channels", "mixer", "gain", "display"], re.findall(r'data-page="(\w+)"', tabs))

    def testAChannelIsMutedTheSameWayWhereverItIsDone(self):
        # At the mixer and in the list of its zone, muting is one thing, kept in one place: what is
        # muted in the one is muted in the other.
        mixer = read("htdocs", "lib", "Mixer.js")
        zones = read("htdocs", "lib", "Zones.js")
        meta = read("htdocs", "lib", "MetaPanel.js")
        self.assertRegex(mixer, r"on\('click', '\.openwebrx-mixer-mute', function\(\) \{\s*Zones\.mute\(")
        self.assertRegex(zones, r"on\('click', '\.openwebrx-channel-mute', function\(\) \{[^}]*self\.mute\(")
        self.assertEqual(1, len(re.findall(r"\bmutes\[frequency\] = true", zones + mixer + meta)))
        # both show the same loudspeaker, so that the one in the list is known by the word at the mixer
        self.assertIn("Zones.SPEAKER", mixer)
        self.assertIn("Zones.SPEAKER", meta)
        self.assertIn('<span class="word">Mute</span>', mixer)
        # what mutes a channel is a button of its own: the line it stands in must not take a touch on it
        # for a touch that picks
        self.assertIn("if ($(e.target).closest('.openwebrx-channel-mute').length) return;", zones)
        # A line that is muted steps back in what is read, never as a whole: what gets the channel back
        # is in it. Neither stylesheet dims the line itself.
        for name in ("openwebrx.css", "phone.css"):
            css = re.sub(r"/\*.*?\*/", "", read("htdocs", "css", name), flags=re.S)
            for selectors, rules in re.findall(r"([^{}]+)\{([^}]*)\}", css):
                for selector in selectors.split(","):
                    if re.search(r"\.openwebrx-(mixer-)?channel\.muted(\.\w+)*\s*$", selector.strip()):
                        self.assertNotRegex(rules, r"(?<![\w-])opacity\s*:", "{0} dims all of a muted line: {1}".format(name, selector.strip()))

    def testHowWideTheBandIsIsThePagesOwnList(self):
        # The list that says how wide the band of the receiver is, and takes another width, is the
        # page's own on both layouts: the layout for phones moves it to where the band is moved.
        self.assertIn('id="openwebrx-samp-rate-listbox"', self.html)
        self.assertIn("$('#openwebrx-samp-rate-listbox')", self.phone)
        self.assertIn("after(window, 'sample_rate_show'", self.phone)
        page = read("htdocs", "openwebrx.js")
        self.assertRegex(page, r"(?m)^function sample_rate_show\(")
        # What the page of a desk says of the list, it says by the line the list stands in there.
        # Said by the list's own name, it would go before what is said of it where it stands on a
        # phone: that is how a list came to be 27 pixels tall under a finger.
        desk = re.sub(r"/\*.*?\*/", "", read("htdocs", "css", "openwebrx.css"), flags=re.S)
        self.assertNotIn("#openwebrx-samp-rate-listbox", desk)
        # a band that is not as wide as its profile has it is no profile's, like one that was moved
        moved = page[page.index("function band_moved()"):page.index("function sample_rate_text(")]
        self.assertIn("profile_samp_rate !== bandwidth", moved)
        self.assertIn("return moved || resized;", moved)
        # nothing is asked of the receiver but by the list
        self.assertEqual(1, len(re.findall(r"'setsamplerate'", page + self.phone)))

    def testTheLayoutCanBeChosen(self):
        options = re.findall(r'<option value="(\w+)"', self.html[self.html.index('id="openwebrx-layout-listbox"'):].split("</select>")[0])
        self.assertEqual(["auto", "mobile", "desktop"], options)
        self.assertIn('onchange="Phone.choose(this.value);"', self.html)
        # what they are called on the page, and what the two of them were called before: a browser
        # that chose one then, and an address that asks for one by the old name, mean the same
        said = re.findall(r'data-short="(\w+)"', self.html[self.html.index('id="openwebrx-layout-listbox"'):].split("</select>")[0])
        self.assertEqual(["Automatic", "Mobile", "Desktop"], said)
        names = re.search(r"NAMES: \{([^}]*)\}", self.phone).group(1)
        for old, now in (("mobile", "mobile"), ("phone", "mobile"), ("desktop", "desktop"), ("desk", "desktop")):
            self.assertIn("{0}: '{1}'".format(old, now), names)

    def testTagsAreSwitchedTheSameWayOnBothLayouts(self):
        # Which sets of bookmarks are drawn is one thing, decided in one place: the flags over the
        # scale and the list beside them both ask UI.bookmarkShown, so a tag that is switched off
        # is off wherever bookmarks are read.
        ui = read("htdocs", "lib", "UI.js")
        bar = read("htdocs", "lib", "BookmarkBar.js")
        self.assertIn("UI.bookmarkShown = function(b)", ui)
        # drawn while any of its tags is drawn: one disappears only when nothing on the page wants it
        self.assertRegex(ui, r"bookmarkShown = function\(b\) \{[^}]*some\(")
        self.assertIn("return UI.bookmarkShown(b);", bar)
        self.assertIn("if (!UI.bookmarkShown(b)) return false;", self.phone)
        # how many are not drawn is said on both, away from the switch that did it
        self.assertIn('class="openwebrx-tags-hidden"', self.html)
        self.assertIn("ph-bm-hidden", self.phone)
        # and there is a way back to all of them
        self.assertIn("UI.showAllTags();", self.html)
        self.assertIn("ph-bm-all", self.phone)
        # What is switched off is struck through and steps back; it is not dimmed, since it is what
        # is touched to get the bookmarks back.
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        rule = re.search(r"html\.ph \.ph-chip\.off\s*\{([^}]*)\}", css)
        self.assertIsNotNone(rule, "no rule for a tag that is switched off")
        self.assertIn("line-through", rule.group(1))
        self.assertNotRegex(rule.group(1), r"(?<![\w-])opacity\s*:")
