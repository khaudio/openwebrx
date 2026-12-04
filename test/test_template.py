import os
import tempfile
import time
import unittest

try:
    from owrx.controllers.template import AssetVersion, versionAssets
except ImportError:
    # the controllers pull in the receiver's configuration, and with it modules that need the csdr bindings
    versionAssets = None


@unittest.skipIf(versionAssets is None, "owrx.controllers.template needs modules that are not installed here")
class AssetVersionTest(unittest.TestCase):
    def testScriptsAndStylesheetsGetVersion(self):
        html = (
            '<script src="compiled/receiver.js"></script>'
            '<link rel="stylesheet" type="text/css" href="static/css/openwebrx.css" />'
        )
        self.assertEqual(
            '<script src="compiled/receiver.js?v=42"></script>'
            '<link rel="stylesheet" type="text/css" href="static/css/openwebrx.css?v=42" />',
            versionAssets(html, 42),
        )

    def testPagesBelowDocumentRoot(self):
        self.assertEqual(
            '<script src="../../compiled/settings.js?v=42"></script>',
            versionAssets('<script src="../../compiled/settings.js"></script>', 42),
        )

    def testVersionGoesBeforeFragment(self):
        self.assertEqual(
            '<use xlink:href="static/gfx/svg-defs.svg?v=42#play-button"></use>',
            versionAssets('<use xlink:href="static/gfx/svg-defs.svg#play-button"></use>', 42),
        )

    def testVersionIsAddedToExistingQuery(self):
        self.assertEqual(
            '<img src="static/gfx/openwebrx-avatar.png?mapped=false&v=42" />',
            versionAssets('<img src="static/gfx/openwebrx-avatar.png?mapped=false" />', 42),
        )

    def testOtherLinksAreLeftAlone(self):
        html = (
            '<a href="https://www.openwebrx.de/static/page">x</a>'
            '<a href="map">Map</a>'
            '<a href="settings/general">Settings</a>'
            '<form action="static/whatever"></form>'
            '<p>static/css/openwebrx.css</p>'
        )
        self.assertEqual(html, versionAssets(html, 42))

    def testLatestChange(self):
        with tempfile.TemporaryDirectory() as directory:
            os.mkdir(os.path.join(directory, "lib"))
            old = os.path.join(directory, "old.js")
            new = os.path.join(directory, "lib", "new.js")
            for file in (old, new):
                with open(file, "w") as f:
                    f.write("//")
            now = int(time.time())
            os.utime(old, (now - 1000, now - 1000))
            os.utime(new, (now - 10, now - 10))
            self.assertEqual(now - 10, AssetVersion.latestChange(directory))

            # a change to any of the files changes the version
            os.utime(old, (now, now))
            self.assertEqual(now, AssetVersion.latestChange(directory))

    def testVersionOfRealFiles(self):
        version = AssetVersion.get()
        self.assertGreater(version, 0)
        self.assertEqual(version, AssetVersion.get())
