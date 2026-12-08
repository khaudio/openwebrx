import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class PanelsAtTheStartTest(unittest.TestCase):
    """
    Which panels of the receiver page are open when it starts is decided by their markup: a panel that says
    "display: none" is closed until something opens it (toggle_panel in htdocs/openwebrx.js).
    """

    @classmethod
    def setUpClass(cls):
        html = read("htdocs", "index.html")
        # <div class="openwebrx-panel" id="openwebrx-panel-status" ... style="display: none; width: 100%;" ...>
        cls.panels = {
            re.search(r'id="([^"]*)"', tag).group(1): re.search(r'style="([^"]*)"', tag)
            for tag in re.findall(r'<div class="openwebrx-panel[^>]*>', html)
            if 'id="' in tag
        }
        cls.header = read("htdocs", "include", "header.include.html")

    def closed(self, panel):
        self.assertIn(panel, self.panels)
        style = self.panels[panel]
        return style is not None and re.search(r"display:\s*none", style.group(1)) is not None

    def testChatAndStatusAreClosed(self):
        self.assertTrue(self.closed("openwebrx-panel-log"), "the chat is closed as the page starts")
        self.assertTrue(self.closed("openwebrx-panel-status"), "the status is closed as the page starts")

    def testWhatIsClosedCanBeOpened(self):
        # a panel that starts out closed and has no button is one that nobody gets to see
        for panel in ["openwebrx-panel-log", "openwebrx-panel-status"]:
            self.assertIn('data-toggle-panel="{0}"'.format(panel), self.header)

    def testTheReceiverPanelIsOpen(self):
        self.assertFalse(self.closed("openwebrx-panel-receiver"))
