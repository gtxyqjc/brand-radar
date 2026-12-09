"""Extract table rows and source citations from a reviewed public wiki timeline."""
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


class WikiTimeline(HTMLParser):
    def __init__(self, origin):
        super().__init__()
        self.origin = origin
        self.in_row = False
        self.in_cell = False
        self.cells = []
        self.cell = []
        self.refs = []
        self.rows = []
        self.navigation = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr":
            self.in_row = True
            self.cells = []
            self.refs = []
        if tag in ("td", "th") and self.in_row:
            self.in_cell = True
            self.cell = []
        if tag == "a" and attrs.get("href"):
            path = attrs["href"]
            url = urljoin(self.origin, path)
            if any(term in path.lower() for term in ("license", "creativecommons", "copyright", "terms", "privacy")):
                self.navigation.add(url)
            if self.in_cell and urlsplit(url).scheme == "https" and not path.startswith("#"):
                self.refs.append(url)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.in_cell:
            self.in_cell = False
            self.cells.append(" ".join(self.cell))
        if tag == "tr" and self.in_row:
            self.in_row = False
            if self.cells:
                self.rows.append((self.cells, list(dict.fromkeys(self.refs))))

    def handle_data(self, data):
        if self.in_cell and data.strip():
            self.cell.append(" ".join(data.split()))
