"""Write a replay as one self-contained HTML file. The viewer has no dependencies and makes no requests."""
import json
from pathlib import Path

VIEWER = Path(__file__).with_name("viewer")
SLOT = "/*REPLAY_DATA*/null"


def page(doc=None):
    """The viewer, with a replay embedded, or empty and waiting for a file."""
    html = (VIEWER / "index.html").read_text()
    for name, tag in (("style.css", "style"), ("app.js", "script")):
        marker = f"<{tag} data-inline=\"{name}\"></{tag}>"
        if html.count(marker) != 1:
            raise RuntimeError(f"viewer template lost its {name} slot")
        html = html.replace(marker, f"<{tag}>\n{(VIEWER / name).read_text()}</{tag}>")
    if html.count(SLOT) != 1:
        raise RuntimeError("viewer template lost its data slot")
    # Agent text is untrusted: no "<" may survive inside the script element.
    data = json.dumps(doc, sort_keys=True).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return html.replace(SLOT, data)


def write(doc, path):
    path.write_text(page(doc))
    return path
