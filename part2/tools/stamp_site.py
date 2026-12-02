"""Copy the static site to an artifact directory and insert its release tag."""

import argparse
from html import escape
from pathlib import Path
from shutil import copytree


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    copytree(args.source, args.destination)
    page = args.destination / "index.html"
    html = page.read_text(encoding="utf-8")
    placeholder = '<p id="version">__VERSION__</p>'
    if html.count(placeholder) != 1:
        parser.error("expected exactly one version element with __VERSION__")
    page.write_text(
        html.replace(placeholder, f'<p id="version">{escape(args.version)}</p>'),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
