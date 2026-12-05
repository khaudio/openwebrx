from owrx.controllers.template import WebpageController
from owrx.controllers.admin import AuthorizationMixin
from owrx.controllers.settings import SettingsBreadcrumb
from owrx.breadcrumb import Breadcrumb, BreadcrumbItem, BreadcrumbMixin
from owrx.feature import FeatureDetector
from owrx.zones import Zones, MODES, BUDGET, clean, importText, exportCsv
from datetime import datetime
import html
import json

import logging

logger = logging.getLogger(__name__)


class ZonesController(AuthorizationMixin, BreadcrumbMixin, WebpageController):
    """
    The page on which zones are made: lists of channels, each channel with the mode it is listened to
    in. The page keeps what is being worked on and sends all of it to be stored at once, so that what
    is stored is always something somebody meant to store.
    """

    # more than anybody types or any program for radios writes
    MOST_TEXT = 4 * 1024 * 1024

    def get_breadcrumb(self) -> Breadcrumb:
        return SettingsBreadcrumb().append(BreadcrumbItem("Zones", "settings/zones"))

    def template_variables(self):
        variables = super().template_variables()
        decodes = FeatureDetector().is_available("digital_voice_dsdfme")
        variables["zones"] = html.escape(json.dumps({
            "zones": Zones.getSharedInstance().getZones(),
            "modes": [
                {"key": key, "name": mode.name, "digital": mode.decoder is not None, "cost": mode.cost,
                 "available": mode.decoder is None or decodes}
                for key, mode in MODES.items()
            ],
            "budget": BUDGET,
        }), quote=True)
        return variables

    def indexAction(self):
        self.serve_template("settings/zones.html", **self.template_variables())

    def _json(self, content, code=200):
        self.send_response(json.dumps(content), content_type="application/json", code=code)

    def _sent(self):
        try:
            data = json.loads(self.get_body(self.MOST_TEXT).decode("utf-8"))
        except Exception:
            # nothing sent, too much sent, or not what it should be
            return None
        return data if isinstance(data, dict) else None

    def save(self):
        """Stores the zones the page sends, all of them, if there is nothing wrong with any."""
        data = self._sent()
        if data is None:
            return self._json({"errors": [{"zone": None, "channel": None, "field": None,
                                           "message": "What was sent is not zones."}]}, 400)
        zones, errors = clean(data.get("zones"))
        if errors:
            return self._json({"errors": errors}, 400)
        try:
            Zones.getSharedInstance().setZones(zones)
        except OSError as e:
            logger.error("could not store the zones: %s", e)
            return self._json({"errors": [{"zone": None, "channel": None, "field": None,
                                           "message": "The zones could not be stored: {}".format(e)}]}, 500)
        self._json({"zones": zones})

    def read(self):
        """Says what channels are in a file or in what somebody has pasted. Stores nothing."""
        data = self._sent()
        if data is None or not isinstance(data.get("text"), str):
            return self._json({"errors": [{"message": "There is nothing to read."}]}, 400)
        self._json(importText(data["text"], data.get("mode")))

    def export(self):
        """The zones as a table, all of them or the one that is asked for."""
        zones = Zones.getSharedInstance().getZones()
        wanted = self.request.query.get("zone")
        if wanted:
            zones = [zone for zone in zones if zone["id"] in wanted]
        name = zones[0]["id"] if wanted and len(zones) == 1 else "zones"
        self.send_response(
            exportCsv(zones),
            content_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="{}-{}.csv"'.format(
                name, datetime.now().strftime("%Y-%m-%d"))},
        )
