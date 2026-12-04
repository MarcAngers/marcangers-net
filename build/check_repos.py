#!/usr/bin/env python3
"""Check GitHub for projects the site does not know about yet.

Compares every public repo under the GitHub account against the entries in
data/projects.json and against a recorded snapshot in data/repo-state.json,
then reports:

  NEW      a public repo with no card on the site
  UPDATED  a repo with a card, pushed to since the last recorded check
  RETIRED  a card whose repo has gone away or gone private

    python build/check_repos.py            # report; exit 1 if anything found
    python build/check_repos.py --json     # same, as JSON on stdout
    python build/check_repos.py --record   # report, then save the snapshot

Reporting and recording are separate on purpose: a run that reports a change
should not quietly mark it as handled. Record once the change is actually on
the site, or to accept the current state as the new baseline.

Needs the gh CLI, authenticated (`gh auth status`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "projects.json"
STATE = ROOT / "data" / "repo-state.json"

ACCOUNT = "MarcAngers"

# Repos that will never get a card. Add to this rather than re-dismissing the
# same repo every week.
IGNORED = {
    "marcangers-net",      # the site itself
    "hello-world",
    "Shopify-Internship-Challenge",
    "PepperDeckPlanning",
}

# Repos that should get a card eventually, but not yet. These are reported as a
# quiet one-line reminder and never drafted into a PR, so an unfinished project
# does not get nagged about every week. Delete the line when it is ready and the
# next run will pick it up as NEW.
DEFERRED = {
    "Castle-Defense-Game-2":
        "Marc's next big project; he'll do the site changes when it's finished.",
}


def gh_repos() -> list[dict]:
    """Every public, non-fork repo on the account, newest push first."""
    result = subprocess.run(
        [
            "gh", "repo", "list", ACCOUNT,
            "--limit", "200",
            "--no-archived",
            "--source",
            "--visibility", "public",
            "--json", "name,description,pushedAt,url,homepageUrl",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"gh failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    repos = json.loads(result.stdout)
    return sorted(repos, key=lambda r: r["pushedAt"], reverse=True)


def site_repos() -> dict[str, str]:
    """Map lowercased repo name -> project id, for every card with a repoUrl."""
    data = json.loads(DATA.read_text(encoding="utf-8"))
    mapping: dict[str, str] = {}
    for project in data["projects"]:
        url = project.get("repoUrl")
        if url:
            mapping[url.rstrip("/").rsplit("/", 1)[-1].lower()] = project["id"]
    return mapping


def load_state() -> dict:
    if not STATE.exists():
        return {"lastChecked": None, "repos": {}}
    return json.loads(STATE.read_text(encoding="utf-8"))


def classify(repos: list[dict], on_site: dict[str, str], state: dict) -> dict:
    seen = state.get("repos", {})
    deferred = []
    # With no baseline yet, every repo would look "updated". That is noise, not
    # news: on a first run only genuinely missing cards are worth reporting.
    first_run = state.get("lastChecked") is None
    new, updated = [], []

    for repo in repos:
        name = repo["name"]
        if name in IGNORED:
            continue
        key = name.lower()
        entry = {
            "name": name,
            "url": repo["url"],
            "description": repo.get("description") or "",
            "homepageUrl": repo.get("homepageUrl") or "",
            "pushedAt": repo["pushedAt"],
        }
        if name in DEFERRED:
            entry["why"] = DEFERRED[name]
            # Deferred means "not yet", not "never": once the repo is pushed to
            # again it wakes up and is reported like any other card-less repo.
            # Waking needs a recorded push time to compare against, so a repo
            # deferred before it was ever recorded stays quiet until the next
            # --record gives it a baseline.
            previously = seen.get(name)
            if not first_run and previously and repo["pushedAt"] > previously:
                entry["wasDeferred"] = True
                entry["previousPush"] = previously
                new.append(entry)
            else:
                deferred.append(entry)
        elif key not in on_site:
            new.append(entry)
        elif not first_run and repo["pushedAt"] > seen.get(name, ""):
            entry["projectId"] = on_site[key]
            entry["previousPush"] = seen.get(name) or "not previously recorded"
            updated.append(entry)

    live = {r["name"].lower() for r in repos}
    retired = [
        {"repo": name, "projectId": pid}
        for name, pid in on_site.items()
        if name not in live
    ]

    return {
        "checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "lastChecked": state.get("lastChecked"),
        "new": new,
        "updated": updated,
        "retired": retired,
        "deferred": deferred,
    }


def report(found: dict) -> None:
    total = len(found["new"]) + len(found["updated"]) + len(found["retired"])
    since = found["lastChecked"] or "never (first run)"
    print(f"Checked {ACCOUNT} at {found['checkedAt']}; last check: {since}\n")

    if not total:
        print("Nothing to do: every public repo has a card, and none have "
              "been pushed to since the last check.")
        deferred_note(found)
        return

    if found["new"]:
        print(f"NEW - {len(found['new'])} repo(s) with no card on the site:")
        for repo in found["new"]:
            print(f"  - {repo['name']}  (pushed {repo['pushedAt'][:10]})")
            print(f"      {repo['url']}")
            if repo["description"]:
                print(f"      {repo['description']}")
            if repo["homepageUrl"]:
                print(f"      live: {repo['homepageUrl']}")
            if repo.get("wasDeferred"):
                print(f"      WOKEN: was deferred, pushed to since "
                      f"{repo['previousPush'][:10]}")
                print(f"      deferred because: {repo['why']}")
                print(f"      if it is still not ready, run --record to defer "
                      f"it again until the next push")
        print()

    if found["updated"]:
        print(f"UPDATED - {len(found['updated'])} card(s) whose repo moved on:")
        for repo in found["updated"]:
            previous = repo["previousPush"]
            if previous and previous[:1].isdigit():
                previous = previous[:10]
            print(f"  - {repo['name']} -> card '{repo['projectId']}'")
            print(f"      pushed {repo['pushedAt'][:10]}, "
                  f"last recorded {previous}")
        print()

    if found["retired"]:
        print(f"RETIRED - {len(found['retired'])} card(s) whose repo is gone "
              f"or private:")
        for item in found["retired"]:
            print(f"  - card '{item['projectId']}' -> {item['repo']}")
        print()

    print("To act on these: edit data/projects.json (tools/editor.html gives a")
    print("live preview), run python build/generate.py, and commit both.")
    print("Then run this with --record to update the baseline.")
    deferred_note(found)


def deferred_note(found: dict) -> None:
    if not found.get("deferred"):
        return
    print("\nDeferred - not reported as work, listed so they are not "
          "forgotten:")
    for repo in found["deferred"]:
        print(f"  - {repo['name']}: {repo['why']}")
    print("  (remove it from DEFERRED in build/check_repos.py when it is ready)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument(
        "--record",
        action="store_true",
        help="save the current push times as the new baseline",
    )
    args = parser.parse_args()

    repos = gh_repos()
    found = classify(repos, site_repos(), load_state())

    if args.json:
        print(json.dumps(found, indent=2))
    else:
        report(found)

    if args.record:
        STATE.write_text(
            json.dumps(
                {
                    "lastChecked": found["checkedAt"],
                    "repos": {r["name"]: r["pushedAt"] for r in repos},
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        if not args.json:
            print(f"\nBaseline recorded in {STATE.relative_to(ROOT)}.")

    changed = len(found["new"]) + len(found["updated"]) + len(found["retired"])
    sys.exit(1 if changed else 0)


if __name__ == "__main__":
    main()
