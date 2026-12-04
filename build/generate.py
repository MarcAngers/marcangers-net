#!/usr/bin/env python3
"""Generate index.html from build/template.html + data/projects.json.

Run from anywhere:

    python build/generate.py            # write index.html
    python build/generate.py --check    # exit 1 if index.html is stale

index.html is a build artifact. Never edit it by hand: edit data/projects.json
(or use tools/editor.html) for card content, build/template.html for anything
else on the page, then re-run this script and commit both.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "build" / "template.html"
DATA = ROOT / "data" / "projects.json"
OUTPUT = ROOT / "index.html"

BANNER = (
    "    <!-- GENERATED FILE - DO NOT EDIT.\n"
    "         Built from build/template.html + data/projects.json\n"
    "         by `python build/generate.py`. Edit those, not this. -->"
)

CARD = """            <div class="col-sm-4 portfolio-item">
                <a class="portfolio-link" href="{url}">
                    <div class="caption-port">
                        <div class="caption-port-content">
                            <h2 class="m-5">{title_text}</h2>
                        </div>
                    </div>
                    <img class="img-fluid" src="{thumbnail}" alt="{title_attr}">
                </a>
                <p class="mt-2 text-center">{description}</p>
            </div>"""

FOOTER_LINK = """            <li class="list-inline-item">
              <a href="{url}" target="_blank" title="{title}" aria-label="{title}">
                <span class="fa-stack fa-lg">
                  <i class="fas fa-circle fa-stack-2x"></i>
                  <i class="{icon} fa-stack-1x fa-inverse"></i>
                </span>
              </a>
            </li>"""

REQUIRED_FIELDS = ("id", "title", "description", "thumbnail")


def esc_text(value: str) -> str:
    """Escape a data value for use as HTML text content."""
    return html.escape(str(value), quote=False)


def esc_attr(value: str) -> str:
    """Escape a data value for use inside a double-quoted HTML attribute.

    Apostrophes are left alone: the attributes here are all double-quoted, and
    escaping them turns readable copy into &#x27; soup in the output.
    """
    return html.escape(str(value), quote=False).replace('"', "&quot;")


def load_data() -> dict:
    with DATA.open(encoding="utf-8") as handle:
        return json.load(handle)


def validate(data: dict) -> list[str]:
    """Return a list of problems with the data file; empty means it is fine."""
    problems: list[str] = []
    seen_ids: set[str] = set()

    projects = data.get("projects")
    if not isinstance(projects, list):
        return ["'projects' is missing or is not a list"]

    for index, project in enumerate(projects):
        label = project.get("id") or f"projects[{index}]"

        for field in REQUIRED_FIELDS:
            if not project.get(field):
                problems.append(f"{label}: missing required field '{field}'")

        project_id = project.get("id")
        if project_id:
            if project_id in seen_ids:
                problems.append(f"{label}: duplicate id")
            seen_ids.add(project_id)

        if not project.get("liveUrl") and not project.get("repoUrl"):
            problems.append(
                f"{label}: has neither liveUrl nor repoUrl, so it would not "
                f"appear in either section"
            )

        thumbnail = project.get("thumbnail")
        if thumbnail and not (ROOT / thumbnail).exists():
            problems.append(f"{label}: thumbnail not found at '{thumbnail}'")

    for index, link in enumerate(data.get("footerLinks", [])):
        label = link.get("id") or f"footerLinks[{index}]"
        for field in ("title", "url", "icon"):
            if not link.get(field):
                problems.append(f"{label}: missing required field '{field}'")
        url = link.get("url", "")
        if url and "://" not in url and not (ROOT / url).exists():
            problems.append(f"{label}: local file not found at '{url}'")

    return problems


def render_card(project: dict, url: str) -> str:
    return CARD.format(
        url=esc_attr(url),
        title_text=esc_text(project["title"]),
        title_attr=esc_attr(project["title"]),
        thumbnail=esc_attr(project["thumbnail"]),
        description=esc_text(project["description"]),
    )


def render_quick_links(projects: list[dict]) -> str:
    cards = [
        render_card(p, p["liveUrl"])
        for p in projects
        if p.get("liveUrl") and p.get("quickLink", True)
    ]
    return "\n\n".join(cards)


def render_projects(projects: list[dict]) -> str:
    cards = [render_card(p, p["repoUrl"]) for p in projects if p.get("repoUrl")]
    return "\n\n".join(cards)


def render_footer_links(links: list[dict]) -> str:
    if not links:
        return ""
    rendered = [
        FOOTER_LINK.format(
            url=esc_attr(link["url"]),
            title=esc_attr(link["title"]),
            icon=esc_attr(link["icon"]),
        )
        for link in links
    ]
    return "\n" + "\n".join(rendered)


def build() -> str:
    data = load_data()

    problems = validate(data)
    if problems:
        print("data/projects.json has problems:\n", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        sys.exit(1)

    projects = data["projects"]
    template = TEMPLATE.read_text(encoding="utf-8")

    for placeholder in ("{{QUICK_LINKS}}", "{{PROJECTS}}", "{{FOOTER_LINKS}}"):
        if placeholder not in template:
            print(
                f"build/template.html is missing the {placeholder} placeholder",
                file=sys.stderr,
            )
            sys.exit(1)

    page = template.replace("{{QUICK_LINKS}}", render_quick_links(projects))
    page = page.replace("{{PROJECTS}}", render_projects(projects))
    page = page.replace("{{FOOTER_LINKS}}", render_footer_links(data.get("footerLinks", [])))
    page = page.replace("<body id=\"page-top\">", "<body id=\"page-top\">\n" + BANNER, 1)
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify index.html matches the data without writing it",
    )
    args = parser.parse_args()

    page = build()

    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != page:
            print(
                "index.html is out of date. Run: python build/generate.py",
                file=sys.stderr,
            )
            sys.exit(1)
        print("index.html is up to date.")
        return

    OUTPUT.write_text(page, encoding="utf-8", newline="\n")

    data = load_data()
    projects = data["projects"]
    quick = sum(1 for p in projects if p.get("liveUrl") and p.get("quickLink", True))
    repos = sum(1 for p in projects if p.get("repoUrl"))
    footer = len(data.get("footerLinks", []))
    print(
        f"Wrote index.html - {quick} quick link(s), {repos} project(s), "
        f"{footer} footer link(s)."
    )


if __name__ == "__main__":
    main()
