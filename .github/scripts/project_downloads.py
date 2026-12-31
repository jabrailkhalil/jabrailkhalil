"""Refresh release file counts without regenerating the hand-drawn project cards."""
from http.client import HTTPException
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET

from update_upstream import USER, github

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = (
    "clicknwin", "Softbeam", "clickntranslate", "clicknsearch", "clicknclean", "shifrus",
    "xynapse", "clickngoal",
    "MeshGridStudio", "jax-reliability-notes",
)
START, END = "<!-- DOWNLOADS:START -->", "<!-- DOWNLOADS:END -->"


def pages(path):
    page = 1
    while True:
        for attempt in range(3):
            try:
                items = github(f"{path}?per_page=100&page={page}")
                break
            except (OSError, HTTPException, json.JSONDecodeError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        if not isinstance(items, list):
            raise ValueError(f"Unexpected response for {path}")
        yield from items
        if len(items) < 100:
            return
        page += 1


def downloads(repo):
    """Match the all-assets, all-public-releases badge, including prereleases."""
    base = f"repos/{USER}/{repo}/releases"
    counts = {}
    for release in pages(base):
        if release["draft"]:
            continue
        files = release["assets"]
        if len(files) >= 30:
            files = pages(f"{base}/{release['id']}/assets")
        for asset in files:
            if asset["state"] != "uploaded":
                continue
            count = asset["download_count"]
            if type(count) is not int or count < 0:
                raise ValueError(f"Invalid download count for {repo}")
            counts[asset["id"]] = count
    return sum(counts.values()) if counts else None


def footer(count):
    if count is None:
        icon = "M0 1h7l1 1 1-1h7v13H9l-1 1-1-1H0ZM2 3v9h5V3ZM9 3v9h5V3Z"
        caption = "View repository"
    else:
        icon = "M7 0h2v8h2V6h2v3h-2v2H9v2H7v-2H5V9H3V6h2v2h2ZM0 12h2v3h12v-3h2v5H0Z"
        unit = "download" if count == 1 else "downloads"
        caption = f'<tspan font-weight="700">{count:,}</tspan> {unit}'
    return f'''  <path class="arrow" opacity=".23" d="M22 150h234v1H22z"/>
  <g class="arrow">
    <path transform="translate(22 163)" fill-rule="evenodd" d="{icon}"/>
    <text id="reach" x="47" y="177" font-size="14" font-weight="500">{caption}</text>
  </g>'''


def render(svg, count):
    if svg.count(START) != 1 or svg.count(END) != 1:
        raise ValueError("Missing or repeated card footer markers")
    before, rest = svg.split(START)
    _, after = rest.split(END)
    updated = before + START + "\n" + footer(count) + "\n  " + END + after
    ET.fromstring(updated)
    return updated


def main():
    report = [
        "# GitHub release downloads", "",
        "These totals count downloads of files attached to public releases and prereleases, "
        "including checksums and other supporting files. One person can download several files. "
        "GitHub's automatically generated source archives are excluded.", "",
        "| Project | File downloads |", "| --- | ---: |",
    ]
    outputs = {}
    for repo in PROJECTS:
        path = ROOT / "assets/projects" / (repo.lower() + ".svg")
        svg = path.read_text(encoding="utf-8")
        name = ET.fromstring(svg).findtext("{http://www.w3.org/2000/svg}title")
        count = downloads(repo)
        outputs[path] = render(svg, count)
        link = f"https://github.com/{USER}/{repo}"
        if count is not None:
            link += "/releases"
        label = f"{count:,}" if count is not None else "No release files"
        report.append(f"| [{name}]({link}) | {label} |")
        print(repo, label)
    report.extend(["", "[Update history](https://github.com/jabrailkhalil/jabrailkhalil/actions/workflows/project-downloads.yml)"])
    outputs[ROOT / "metrics/downloads.md"] = "\n".join(report) + "\n"
    # Changes are written only after every project has been fetched and validated.
    for path, content in outputs.items():
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
