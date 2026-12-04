from owrx.controllers import Controller
from owrx.details import ReceiverDetails
from owrx.config import Config
from string import Template
import importlib.resources
import os
import re
import threading
import time


class AssetVersion(object):
    """
    A number that changes whenever one of the files we serve to the browser changes.

    Browsers are told to keep scripts and stylesheets for an hour, and they do, reload or not. With this number as
    part of the URLs, changed files have new URLs, so that a page that is loaded now also runs the code of now.
    """

    # looking through the files takes a moment, so don't do it for every single page
    checkInterval = 10

    lock = threading.Lock()
    version = None
    checked = 0

    @staticmethod
    def get() -> int:
        with AssetVersion.lock:
            now = time.monotonic()
            if AssetVersion.version is None or now - AssetVersion.checked >= AssetVersion.checkInterval:
                AssetVersion.version = AssetVersion.latestChange(str(importlib.resources.files("htdocs")))
                AssetVersion.checked = now
            return AssetVersion.version

    @staticmethod
    def latestChange(directory: str) -> int:
        latest = 0
        for path, _, files in os.walk(directory):
            for file in files:
                try:
                    latest = max(latest, int(os.path.getmtime(os.path.join(path, file))))
                except OSError:
                    # gone in the meantime
                    pass
        return latest


# references to our own scripts, stylesheets and images, as they appear in the pages: an attribute that starts with
# the way back to the document root, if there is one, followed by one of the two directories they are served from.
assetReference = re.compile(r'((?:src|href)=")((?:\.\./)*(?:static|compiled)/[^"?#]*)(\?[^"#]*)?(#[^"]*)?(")')


def versionAssets(html: str, version) -> str:
    """
    Adds the version to the URLs of all the assets a page refers to.
    """

    def addVersion(match):
        start, path, query, fragment, end = match.groups()
        query = "{0}&v={1}".format(query, version) if query else "?v={0}".format(version)
        return start + path + query + (fragment or "") + end

    return assetReference.sub(addVersion, html)


class TemplateController(Controller):
    def render_template(self, file, **vars):
        file_content = importlib.resources.files("htdocs").joinpath(file).read_text(encoding="utf-8")
        template = Template(file_content)

        return template.safe_substitute(**vars)

    def serve_template(self, file, **vars):
        page = versionAssets(self.render_template(file, **vars), AssetVersion.get())
        self.send_response(page, content_type="text/html")

    def default_variables(self):
        return {}


class WebpageController(TemplateController):
    def get_document_root(self):
        path_parts = [part for part in self.request.path[1:].split("/")]
        levels = max(0, len(path_parts) - 1)
        return "../" * levels

    def header_variables(self):
        variables = { "document_root": self.get_document_root(), "map_type": "" }
        variables.update(ReceiverDetails().__dict__())
        return variables

    def template_variables(self):
        header = self.render_template("include/header.include.html", **self.header_variables())
        return {"header": header, "document_root": self.get_document_root()}


class IndexController(WebpageController):
    def indexAction(self):
        self.serve_template("index.html", **self.template_variables())


class MapController(WebpageController):
    def indexAction(self):
        # TODO check if we have a google maps api key first?
        self.serve_template("map-{}.html".format(self.map_type()), **self.template_variables())

    def header_variables(self):
        # Invert map type for the "map" toolbar icon
        variables = super().header_variables();
        type = self.map_type()
        if type == "google":
            variables.update({ "map_type" : "?type=leaflet" })
        elif type == "leaflet":
            variables.update({ "map_type" : "?type=google" })
        return variables

    def map_type(self):
        pm = Config.get()
        if "type" not in self.request.query:
            type = pm["map_type"]
        else:
            type = self.request.query["type"][0]
            if type not in ["google", "leaflet"]:
                type = pm["map_type"]
        return type


class PolicyController(WebpageController):
    def indexAction(self):
        self.serve_template("policy.html", **self.template_variables())

