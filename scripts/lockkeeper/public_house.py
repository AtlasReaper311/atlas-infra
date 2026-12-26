#!/usr/bin/env python3
"""Build the PUBLIC demo of the lock house from the real page code.

The public page is the same drawing code on made-up data. It ships none of the owner's private pages
(home, secrets, focus, morning replay, memories, the private drawing), makes no network request, and
replaces every private repository name and machine word with a public one. It is built, not hand-copied,
so the art stays in step with the live house.

    python3 scripts/lockkeeper/public_house.py --out build/public-house            # folder of static files
    python3 scripts/lockkeeper/public_house.py --out build/public-house --single   # one self-contained index.html

Safety design:
  * Every script named in static/index.html must be classified below. A new script the build has not seen fails
    the build, so a new private module cannot slip into the public page by default.
  * Every text patch must match, so a change upstream that moves a private string out of reach fails loudly.
  * scripts/tests/test_lockkeeper_public_house.py scans the built files and fails on any private word.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
PUBLIC = HERE / "public"

# Shipped as they are (after the patches below).
SHARED = {
    "core", "data", "sky", "layout", "characters", "crew", "ramone", "cast", "posters", "house", "weather", "art",
    "scene", "words", "next", "estate", "ask", "days", "waiting", "sheets", "tv", "boot",
}
# Never shipped. public/stubs.js stands in for what other scripts call.
PRIVATE = {"home", "secrets", "focus", "morning", "memories", "atlas"}

# Private repositories and the public ones that stand in for them in the example data.
REPO_SWAP = {
    "ramone-voice": "atlas-corpus",
    "atlas-notify": "atlas-api-public",
    "atlas-twin": "atlas-dora",
    "atlas-watch": "site-pulse",
    "atlas-scheduler": "atlas-gardener",
    "atlas-eval-harness": "atlas-model-lab",
    "ramone-memory": "atlas-corpus",
    "ramone-neural-core": "atlas-corpus",
    "ramone-uptime-witness": "status",
    "atlas-article-gen": "atlas-systems",
}

REPO_AREA_PUBLIC = '{"atlas-systems":"web","atlas-dora":"web","atlas-doc-viewer":"web","status":"watch","site-pulse":"watch","github-pulse":"watch","atlas-quota-watch":"watch","atlas-journey-watch":"watch"}'

# Neutral wording for the crew's "why" lines and a few room names. Same ids and positions as the live crew.
CREW_PUBLIC = """const CREW=[
 {id:"coreb",name:"Claude on the main computer",job:"A Claude session on the main computer",kind:"coder",home:"workshop",hx:296,hy:889,src:"reader",why:"In the real house a small reader reports only busy or idle and a repo folder name. In this demo it is made up."},
 {id:"coreb2",name:"Second Claude on the main computer",job:"Another Claude session on the main computer",kind:"coder2",home:"workshop",hx:350,hy:889,src:"reader",why:"One worker per live session, up to four. Made up here."},
 {id:"bumper",name:"Bumper",job:"Brings routine updates (Dependabot)",kind:"bumper",home:"parcels",hx:1112,hy:889,src:"real",why:"Open Dependabot pull requests and routine version bumps. Example data here."},
 {id:"cloudb",name:"Claude in the cloud",job:"A Claude thread in the cloud",kind:"cloud",home:"workshop",hx:112,hy:520,src:"guess",why:"Cloud threads cannot be seen live, so this one only sleeps above the house. It is drawn dashed so it is never mistaken for a live signal."},
 {id:"sparks",name:"Sparks",job:"Runs the automatic checks",kind:"sparks",home:"testing",hx:618,hy:889,src:"real",why:"GitHub's automatic checks (running, passed, failed, or waiting for approval). Example data here."},
 {id:"ramone",name:"Ramone",job:"The assistant. Looks at the house alarm",kind:"ramone",home:"ramone",hx:1586,hy:889,src:"reader",why:"The assistant, in his own place by the water. The small lamp on his windowsill is the house alarm. In this demo it shows nothing real."},
 {id:"clock",name:"Tick",job:"Runs the scheduled jobs",kind:"tick",home:"night",hx:1086,hy:549,src:"reader",why:"Lists which scheduled jobs are running or failed. Example data here."},
 {id:"quill",name:"Quill",job:"Writes the canal report",kind:"quill",home:"report",hx:1086,hy:719,src:"reader",why:"The reporter. Rests until it is switched on."}];"""

# (file, regex, replacement). Each must match at least once, or the build fails.
PATCHES: list[tuple[str, str, str]] = [
    ("data.js", r"const REPO_AREA=\{.*?\};", "const REPO_AREA=" + REPO_AREA_PUBLIC + ";"),
    ("data.js", r"const CREW=\[.*?\}\];", CREW_PUBLIC.replace("\\", "\\\\")),
    ("data.js", r'ROOMS=\[(.*?)Atlas\\u2019s office', r'ROOMS=[\1The office'),
    ("data.js", r'at:"in your office"', 'at:"in the office"'),
    ("data.js", r"Show the moon phase in Ramone's window", "Show the moon phase in the lookout"),
    ("data.js", r'"Playlist by voice"', '"Add a request trace view"'),
    ("data.js", r'"Add a rain sound to the kitchen"', '"Add a soft sound to the kitchen"'),
    # Ramone's Gaming Mode is his owner's private state. The public page never asks about it or shows it.
    ("data.js", r'if\(ra\.gaming===true\)d\.ramone=\[[^\]]*\];\s*else if', 'if'),
    ("scene.js", r'/Gaming/\.test\(p\.line\)\?"keeping quiet":', ''),
    ("ask.js", r' ramone:\[\{q:"Are you in Gaming Mode\?".*?\}\}\],\n', ''),
    # Example changes do not link to pull requests that do not exist.
    ("data.js", r'url:"https://github\.com/AtlasReaper311/"\+repo\+"/pull/"\+\(100\+id\),', 'url:null,'),
    ("house.js", r"\[404, -94, 'your PC'\], \[386, -62, 'Forge'\]", "[404, -94, 'main'], [386, -62, 'backup']"),
    # No network in the public page. Anything that would ask a server fails at once and is handled as "cannot see".
    ("*", r'fetch\("api/[a-z]+"\)', 'Promise.reject(new Error("public demo: no network"))'),
    # The demo runs on made-up data only.
    ("boot.js", r'if\(h\.startsWith\("demo"\)\)', 'if(true)'),
    ("boot.js", r'else\{live\(\);setInterval\(live,60000\);focusInit\(\);\}', ''),
    ("boot.js", r'\(location\.hash\|\|""\)\.includes\("crew"\)', 'false'),
    ("boot.js", r'const CREWDEMO=\{.*?\};', 'const CREWDEMO=null;'),
    # No birthday or private-day lookups in the shared art.
    ("art.js", r'typeof birthday==="function"&&birthday\(\)', 'false'),
]
# Plain wording swaps in every shipped script (word-level, so the page reads well to a stranger).
WORDS = [
    ("your PC", "the main computer"),
    ("Your PC", "The main computer"),
    ("on your PC", "on the main computer"),
    ("Forge", "the backup computer"),
]


class BuildError(RuntimeError):
    pass


def script_names(index_html: str) -> list[str]:
    return re.findall(r'<script src="static/js/([a-z0-9-]+)\.js"></script>', index_html)


def classify(index_html: str) -> list[str]:
    names = script_names(index_html)
    unknown = [n for n in names if n not in SHARED and n not in PRIVATE]
    if unknown:
        raise BuildError(
            "scripts in static/index.html the public build has not classified: " + ", ".join(unknown)
            + ". Add each to SHARED (safe to show) or PRIVATE (never shipped) in public_house.py."
        )
    return [n for n in names if n in SHARED]


def patch(name: str, text: str, used: set[int]) -> str:
    for i, (f, rx, rep) in enumerate(PATCHES):
        if f not in (name, "*"):
            continue
        text, n = re.subn(rx, rep, text, flags=re.S)
        if n:
            used.add(i)
    for a, b in WORDS:
        text = text.replace(a, b)
    for old, new in REPO_SWAP.items():
        text = text.replace(old, new)
    return text


def build(out: Path, single: bool = False) -> dict[str, str]:
    index_html = (STATIC / "index.html").read_text(encoding="utf-8")
    names = classify(index_html)
    used: set[int] = set()
    scripts: dict[str, str] = {}
    for n in names:
        scripts[n] = patch(f"{n}.js", (STATIC / "js" / f"{n}.js").read_text(encoding="utf-8"), used)
    missing = [PATCHES[i][0] + ": " + PATCHES[i][1][:50] for i in range(len(PATCHES)) if i not in used]
    if missing:
        raise BuildError("patches that matched nothing (upstream code moved): " + "; ".join(missing))
    stubs = (PUBLIC / "stubs.js").read_text(encoding="utf-8")
    order = [n for n in names if n != "boot"] + ["stubs", "boot"]
    scripts["stubs"] = stubs
    css = (STATIC / "house.css").read_text(encoding="utf-8")
    pcss = (PUBLIC / "public.css").read_text(encoding="utf-8")
    tpl = (PUBLIC / "template.html").read_text(encoding="utf-8")
    files: dict[str, str] = {}
    if single:
        tags = "\n".join(f"<script>/* {n}.js */\n{scripts[n].replace('</script', '<\\/script')}\n</script>" for n in order)
        page = tpl.replace('<link rel="stylesheet" href="house.css">', f"<style>\n{css}\n</style>")
        page = page.replace('<link rel="stylesheet" href="public.css">', f"<style>\n{pcss}\n</style>")
        files["index.html"] = page.replace("<!--SCRIPTS-->", tags)
    else:
        tags = "\n".join(f'<script src="js/{n}.js"></script>' for n in order)
        files["index.html"] = tpl.replace("<!--SCRIPTS-->", tags)
        files["house.css"] = css
        files["public.css"] = pcss
        for n in order:
            files[f"js/{n}.js"] = scripts[n]
    if out:
        if out.exists():
            shutil.rmtree(out)
        for rel, text in files.items():
            p = out / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--single", action="store_true", help="write one self-contained index.html")
    a = ap.parse_args(argv)
    try:
        files = build(a.out, a.single)
    except BuildError as e:
        print(f"public house build failed: {e}", file=sys.stderr)
        return 1
    print(f"wrote {len(files)} file(s) to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
