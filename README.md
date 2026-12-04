# 👨‍💻 Marc Angers - Professional Portfolio

https://marcangers.net/
[![Cloudflare Pages](https://img.shields.io/badge/Deploy-Cloudflare%20Pages-f38020?style=flat&logo=cloudflare)](https://pages.cloudflare.com/)
[![Status](https://img.shields.io/badge/Status-Live-success)]()

This repository contains the source code for my personal/professional website. It serves as a central hub to showcase my work experience in software development, my technical projects and some of my personal interests.

The site is built with a responsive HTML/CSS framework and is currently hosted via **Cloudflare Pages**.

## 🛠️ Tech Stack

* **Frontend:** HTML5, CSS3, JavaScript
* **Framework:** Bootstrap 4
* **Icons:** FontAwesome 6 (Brands & Solid)
* **Hosting:** Cloudflare Pages
* **Multimedia:** YouTube Embedded API

## ✨ Key Features

* **Responsive Design:** Fully adaptive layout that works on mobile, tablet, and desktop.
* **Interactive UI:** Custom CSS hover effects for (Zoom & Fade).
* **Embedded Media:** Integrated responsive YouTube player for piano recordings using the Embed API.
* **And So Much More!**

## 🔄 Updating the site

Card content lives in [`data/projects.json`](data/projects.json) — **not** in `index.html`.
`index.html` is generated and should never be edited by hand.

```
data/projects.json  ──┐
                      ├──> python build/generate.py ──> index.html
build/template.html ──┘
```

**To add or change a card:**

1. Open `tools/editor.html` in a browser and click **Open projects.json**.
   Edit the title, description, thumbnail or links and watch the card redraw
   exactly as it renders on the site. **Save** writes straight back to the file.
   (Editing `data/projects.json` in a text editor works just as well.)
2. Run `python build/generate.py` to rebuild `index.html`.
3. Commit both the data file and the regenerated `index.html`.

A card appears in **Quick Links** if it has a `liveUrl`, and in **Projects** if it
has a `repoUrl`. Set `"quickLink": false` to keep a live project out of Quick Links.
The order in the file is the order on the page.

`python build/generate.py --check` exits non-zero if `index.html` is out of date —
useful as a pre-commit or CI check.

Everything else on the page (About, Work Experience, Piano) lives in
[`build/template.html`](build/template.html); edit it there and re-run the build.

## 🔔 Weekly project check

`build/check_repos.py` compares every public repo on the GitHub account against
the cards in `data/projects.json` and a recorded snapshot in
`data/repo-state.json`, and reports three things:

| | |
|---|---|
| `NEW` | a public repo with no card on the site |
| `UPDATED` | a repo with a card, pushed to since the last recorded check |
| `RETIRED` | a card whose repo is gone or has gone private |

```
python build/check_repos.py            # report; exits 1 if anything is found
python build/check_repos.py --json     # same, as JSON
python build/check_repos.py --record   # report, then save the new baseline
```

Reporting and recording are deliberately separate: a run that reports a change
does not mark it as handled. Record the baseline once the change is actually
live, so an unmerged change gets reported again rather than silently dropped.

Two sets at the top of the script control what it reports:

* `IGNORED` - repos that will never get a card. Silent.
* `DEFERRED` - repos that should get a card eventually, but not yet. Quiet
  while the repo sits still: listed as a one-line reminder, never drafted into
  a PR, and they do not make the script exit non-zero.

  **A deferred repo wakes up the next time it is pushed to.** It is then
  reported under `NEW` with a `WOKEN:` line and the reason it was deferred, and
  the weekly task opens a *draft* PR rather than a normal one, since a commit is
  not the same as a project being finished. If it still is not ready, run
  `--record` and it goes quiet again until the next push. Delete the line from
  `DEFERRED` when the project is genuinely done.

A scheduled task named **Weekly site project check** runs this every Monday
morning, drafts a card for anything it finds, and opens a PR with the
Cloudflare preview link at the top. It never pushes to `main` and never merges.
