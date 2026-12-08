import os
import re
import unittest

try:
    from owrx.waterfall import WaterfallOptions
except ImportError:
    # needs more of the receiver than is installed here
    WaterfallOptions = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def label(theme):
    """
    What a phosphor theme is called wherever a user gets to see it: "phosphor-green" is "Phosphor Green".
    """
    return " ".join(word.capitalize() for word in theme.split("-"))


class PhosphorThemesTest(unittest.TestCase):
    """
    A phosphor theme is made of parts that live in different files, and in two languages. This checks that
    every one of them has all of its parts, and that the parts agree. If this fails after a theme has been
    added, the message says what is missing where.
    """

    @classmethod
    def setUpClass(cls):
        css = read("htdocs", "css", "themes.css")
        # body.theme-phosphor-green { --phosphor: #00FF41; }
        cls.themes = dict(re.findall(r"body\.theme-(phosphor-[a-z]+)\s*\{[^}]*--phosphor:\s*(#[0-9A-Fa-f]{6})", css))

        html = read("htdocs", "index.html")
        cls.themeList = cls.options(html, "openwebrx-themes-listbox")
        cls.waterfallList = cls.options(html, "openwebrx-wf-themes-listbox")

        script = read("htdocs", "lib", "UI.js")
        block = re.search(r"UI\.themeWfColors = \{(.*?)\};", script, re.S).group(1)
        cls.pageColors = {
            name: [int(c, 16) for c in re.findall(r"0x([0-9A-Fa-f]{6})", colors)]
            for name, colors in re.findall(r"'([a-z-]+)'\s*:\s*\[([^\]]*)\]", block)
        }
        cls.waterfallThemes = re.search(r"UI\.wfThemes = \{(.*?)\n\};", script, re.S).group(1)

        cls.settings = dict(re.findall(r'Option\("(phosphor-[a-z]+)", "([^"]*)"\)', read("owrx", "controllers", "settings", "general.py")))
        cls.defaults = read("owrx", "config", "defaults.py")

    @staticmethod
    def options(html, listId):
        select = re.search(r'<select[^>]*id="{0}"[^>]*>(.*?)</select>'.format(listId), html, re.S).group(1)
        return dict(re.findall(r'<option value="([^"]*)">([^<]*)</option>', select))

    def testThereAreThemes(self):
        for theme in ["phosphor-green", "phosphor-red", "phosphor-yellow", "phosphor-blue", "phosphor-white"]:
            self.assertIn(theme, self.themes)

    def testEveryThemeIsInTheListOfThemes(self):
        for theme in self.themes:
            self.assertEqual(label(theme), self.themeList.get(theme), "{0} in the list of themes of the page".format(theme))

    def testEveryThemeIsInTheListOfWaterfallThemes(self):
        for theme in self.themes:
            self.assertEqual(
                label(theme), self.waterfallList.get(theme), "{0} in the list of waterfall themes of the page".format(theme)
            )

    def testEveryThemeCanBeTheDefaultThemeOfAReceiver(self):
        for theme in self.themes:
            self.assertEqual(label(theme), self.settings.get(theme), "{0} among the themes in the settings".format(theme))

    def testEveryThemeHasWaterfallColorsOnThePage(self):
        for theme, color in self.themes.items():
            self.assertIn(theme, self.pageColors, "waterfall colors of {0} in UI.themeWfColors".format(theme))
            colors = self.pageColors[theme]
            self.assertEqual(0x000000, colors[0], "the waterfall of {0} starts out black".format(theme))
            self.assertIn(int(color[1:], 16), colors, "the waterfall of {0} gets to the color of the theme".format(theme))
            # ...and it can be picked as a waterfall theme by itself
            self.assertIn("'{0}'".format(theme), self.waterfallThemes, "{0} in UI.wfThemes".format(theme))

    def testNoWaterfallColorsWithoutTheme(self):
        self.assertEqual(sorted(self.themes), sorted(self.pageColors))

    @unittest.skipIf(WaterfallOptions is None, "owrx.waterfall needs modules that are not installed here")
    def testEveryThemeIsAWaterfallThemeInTheSettingsWithTheSameColors(self):
        byName = {str(option): option for option in WaterfallOptions}
        for theme in self.themes:
            self.assertIn(label(theme), byName, "{0} among the waterfall themes in the settings".format(theme))
            self.assertEqual(
                self.pageColors[theme],
                byName[label(theme)].instantiate().getColors(),
                "waterfall colors of {0} on the page and on the server".format(theme),
            )

    def testDefaultThemeOfAReceiver(self):
        theme = re.search(r'ui_theme="([^"]*)"', self.defaults).group(1)
        self.assertEqual("black", theme)
        # a receiver can only start out with a theme that its page has, and that its settings can show
        self.assertEqual("Black", self.themeList.get(theme), "{0} in the list of themes of the page".format(theme))
        self.assertIn("body.theme-{0} ".format(theme), read("htdocs", "css", "themes.css"))
        self.assertIn(
            'Option("{0}", "Black")'.format(theme),
            read("owrx", "controllers", "settings", "general.py"),
            "{0} among the themes in the settings".format(theme),
        )

    @unittest.skipIf(WaterfallOptions is None, "owrx.waterfall needs modules that are not installed here")
    def testDefaultWaterfallOfAReceiver(self):
        scheme = re.search(r'waterfall_scheme="([^"]*)"', self.defaults).group(1)
        # this fails if there is no such waterfall
        self.assertIs(WaterfallOptions.ECLIPSE, WaterfallOptions(scheme))
        # the default theme has no waterfall colours of its own, so what the receiver sends is what is seen:
        # the same colours that the page has under the name
        theme = re.search(r'ui_theme="([^"]*)"', self.defaults).group(1)
        self.assertNotIn(theme, self.pageColors)
        eclipse = re.search(r"'eclipse'\s*:\s*\[([^\]]*)\]", self.waterfallThemes).group(1)
        self.assertEqual(
            [int(c, 16) for c in re.findall(r"0x([0-9A-Fa-f]{6})", eclipse)],
            WaterfallOptions(scheme).instantiate().getColors(),
            "colours of the default waterfall on the page and on the server",
        )
