"""The public lock house must not contain or reveal anything private.

Builds the public demo from the real page code and scans every shipped byte. Fails on a private repository name,
a machine or network word, the owner's private pages, anything that could reach a server, or any page that is not
on the allow-list of public repositories in the estate policy.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from lockkeeper import public_house  # noqa: E402

POLICY = ROOT / "policy" / "public-repository-classifications.json"

# Words that must never appear in the shipped public page (case-insensitive, whole word unless noted).
DENY_WORDS = [
    "birthday", "gaming", "xbox", "spotify", "jellyfin", "honcho", "hindsight", "discord", "home assistant",
    "tailscale", "tailnet", "localhost", "specular", "dpapi", "open-meteo", "latitude", "longitude", "vera",
    "webhook", "password", "api key", "bearer", "hermes", "obsidian",
    # Poster inspirations: the posters stay original art with no names, logos or likenesses.
    "red dead", "lorn", "assassin", "childish", "gambino", "rockstar", "ubisoft",
]
DENY_PATTERNS = {
    "an IPv4 address": r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
    "a tailnet or local host name": r"\.ts\.net|\.local\b|\.lan\b",
    "a Windows or home path": r"\b[A-Za-z]:\\[A-Za-z0-9_ ]+\\|/home/|/Users/",
    "an email address": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "a long key-like string": r"\b[A-Za-z0-9_\-]{40,}\b",
    "an environment variable": r"\bLOCKKEEPER_[A-Z_]+\b",
}
# Anything that could talk to a server, or load code or pictures from elsewhere.
DENY_NETWORK = ["fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "importScripts", "import(", "navigator.geolocation"]
ALLOWED_URLS = {"http://www.w3.org/2000/svg", "https://github.com/AtlasReaper311/atlas-infra/tree/main/scripts/lockkeeper"}
PRIVATE_FILES = {"home", "secrets", "focus", "morning", "memories", "atlas"}


def public_repos() -> set[str]:
    data = json.loads(POLICY.read_text(encoding="utf-8"))
    return {r["repository"].split("/", 1)[1] for r in data["repositories"] if r["scope"] == "public"}


REPO_NAME_RX = re.compile(r"\b(?:atlas|ramone|specular|site|github|worker|ollama|status)-[a-z0-9][a-z0-9-]*")
LINK_SRC_HREF_RX = re.compile(r"""\b(?:src|href)\s*=\s*["'](?://|http:)""")


def check_private_words(name: str, text: str) -> list[str]:
    low = text.lower()
    hits: list[str] = []
    for word in DENY_WORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", low):
            hits.append(f"{name} contains '{word}'")
    return hits


def check_private_patterns(name: str, text: str) -> list[str]:
    hits: list[str] = []
    for what, rx in DENY_PATTERNS.items():
        m = re.search(rx, text)
        if m:
            hits.append(f"{name} contains {what}: {m.group(0)[:60]}")
    return hits


def check_public_repositories(name: str, text: str, allowed: set[str]) -> list[str]:
    permitted = allowed | {"status-page"}
    hits: list[str] = []
    for m in REPO_NAME_RX.finditer(text):
        token = m.group(0).rstrip("-")
        # the longest prefix that is a public repository is enough (atlas-infra-xyz would not pass)
        if token not in permitted:
            hits.append(f"{name} names a repository that is not public: {token}")
    return hits


def check_network_and_links(name: str, text: str) -> list[str]:
    hits: list[str] = []
    for banned in DENY_NETWORK:
        if banned in text:
            hits.append(f"{name} contains {banned}")
    for url in re.findall(r"https?://[^\s\"'<>)\\]+", text):
        if url not in ALLOWED_URLS:
            hits.append(f"{name} links to {url}")
    # https links are held to ALLOWED_URLS above. What that loop cannot see is a
    # protocol-relative link (//host/x) or a plain http one in src or href, so
    # forbid those outright. The SVG namespace lives in xmlns, not src or href.
    if LINK_SRC_HREF_RX.search(text):
        hits.append(f"{name} has a protocol-relative or http src or href")
    return hits


class PublicHouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = Path(tempfile.mkdtemp(prefix="public-house-"))
        cls.files = public_house.build(cls.out / "site")
        cls.single = public_house.build(cls.out / "one", single=True)
        cls.all_text = {**{f"site/{k}": v for k, v in cls.files.items()}, **{f"one/{k}": v for k, v in cls.single.items()}}

    def test_private_pages_are_not_shipped(self) -> None:
        shipped = {Path(k).stem for k in self.files if k.endswith(".js")}
        self.assertFalse(shipped & PRIVATE_FILES, shipped & PRIVATE_FILES)
        self.assertNotIn("<!--PRIVATE-ART-->", self.files["index.html"])
        for name in PRIVATE_FILES:
            self.assertNotIn(f"{name}.js", self.files["index.html"])

    def test_every_script_in_the_live_page_is_classified(self) -> None:
        live = (ROOT / "scripts/lockkeeper/static/index.html").read_text(encoding="utf-8")
        for name in public_house.script_names(live):
            self.assertTrue(name in public_house.SHARED or name in public_house.PRIVATE, name)
        self.assertFalse(public_house.SHARED & public_house.PRIVATE)

    def test_unknown_script_fails_the_build(self) -> None:
        fake = '<script src="static/js/core.js"></script><script src="static/js/brand-new.js"></script>'
        with self.assertRaises(public_house.BuildError):
            public_house.classify(fake)

    def test_no_private_word_anywhere(self) -> None:
        for name, text in self.all_text.items():
            self.assertEqual([], check_private_words(name, text))

    def test_no_private_pattern_anywhere(self) -> None:
        for name, text in self.all_text.items():
            self.assertEqual([], check_private_patterns(name, text))

    def test_only_public_repositories_are_named(self) -> None:
        allowed = public_repos()
        for name, text in self.all_text.items():
            self.assertEqual([], check_public_repositories(name, text, allowed))

    def test_the_page_can_not_reach_a_network(self) -> None:
        for name, text in self.all_text.items():
            self.assertEqual([], check_network_and_links(name, text))

    def test_the_demo_is_forced_and_labelled(self) -> None:
        boot = self.files["js/boot.js"]
        self.assertIn("if(true)", boot)
        self.assertNotIn("live()", boot.split("function init")[1])
        page = self.files["index.html"]
        self.assertIn("EXAMPLE DATA, not live", page)
        self.assertIn("made-up example data", page)
        self.assertIn("PUBLIC_DEMO", self.files["js/stubs.js"])

    def test_no_example_boat_names_a_private_repo(self) -> None:
        data = self.files["js/data.js"]
        repos = set(re.findall(r'mk\("([a-z0-9-]+)"', data)) | set(re.findall(r"const repos=\[(.*?)\]", data)[0].replace('"', "").split(","))
        self.assertLessEqual({r for r in repos if r}, public_repos())

    def test_a_patch_that_matches_nothing_fails_the_build(self) -> None:
        saved = list(public_house.PATCHES)
        try:
            public_house.PATCHES.append(("data.js", r"THIS_WILL_NEVER_MATCH_1234", "x"))
            with self.assertRaises(public_house.BuildError):
                public_house.build(self.out / "bad")
        finally:
            public_house.PATCHES[:] = saved


class PublicHouseLeakCanaries(unittest.TestCase):
    """Feed one made-up violation into each leak check and prove the check fails."""

    def test_private_word_canary_fails(self) -> None:
        self.assertEqual([], check_private_words("clean.html", "<div>Example house</div>"))
        hits = check_private_words("bad.html", "<div>Connected via Tailscale</div>")
        self.assertTrue(hits, "expected private word check to fail on a deliberate deny-word")

    def test_every_private_pattern_canary_fails(self) -> None:
        samples = {
            "an IPv4 address": "host = 198.51.100.42;",
            "a tailnet or local host name": "host = example-box.ts.net;",
            "a Windows or home path": "dir = /Users/example/work/file.txt",
            "an email address": "contact person@example.invalid",
            "a long key-like string": "token = " + ("a" * 44),
            "an environment variable": "flag = LOCKKEEPER_EXAMPLE_FLAG",
        }
        self.assertEqual(set(DENY_PATTERNS), set(samples), "add a canary sample for any new DENY_PATTERNS entry")
        for label, sample in samples.items():
            with self.subTest(pattern=label):
                hits = check_private_patterns("bad.js", sample)
                self.assertTrue(any(label in h for h in hits), f"expected {label} canary to fail, got {hits}")

    def test_unlisted_repository_canary_fails(self) -> None:
        allowed = public_repos()
        self.assertEqual([], check_public_repositories("clean.js", 'const r = "atlas-infra";', allowed))
        hits = check_public_repositories("bad.js", 'const r = "atlas-example-unlisted-repo";', allowed)
        self.assertTrue(hits, "expected unlisted repository check to fail on a made-up private repo name")

    def test_network_and_link_canaries_fail_even_with_svg_namespace(self) -> None:
        svg_prefix = (
            '<svg xmlns="http://www.w3.org/2000/svg"></svg>'
            '<a href="https://github.com/AtlasReaper311/atlas-infra/tree/main/scripts/lockkeeper">src</a>'
        )
        self.assertEqual([], check_network_and_links("clean.html", svg_prefix))

        for banned in DENY_NETWORK:
            with self.subTest(network_call=banned):
                hits = check_network_and_links("bad.js", f"{svg_prefix}<script>{banned}('/x')</script>")
                self.assertTrue(hits, f"expected {banned} canary to fail")

        for label, snippet in [
            ("disallowed https URL", '<a href="https://unlisted.example.invalid/data.json">x</a>'),
            ("protocol-relative src alongside w3.org", '<script src="//cdn.example.invalid/x.js"></script>'),
            ("protocol-relative href alongside w3.org", '<link href="//cdn.example.invalid/x.css">'),
            ("plain http src alongside w3.org", '<img src="http://cdn.example.invalid/x.png">'),
            ("plain http href alongside w3.org", '<a href="http://cdn.example.invalid/x">x</a>'),
        ]:
            with self.subTest(link=label):
                hits = check_network_and_links("bad.html", svg_prefix + snippet)
                self.assertTrue(hits, f"expected {label} canary to fail even when w3.org is present")


if __name__ == "__main__":
    unittest.main()
