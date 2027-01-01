"""Read-only attribution review. Never print source text or private session URLs."""
import argparse
import difflib
import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

AI = r"(?:Claude(?: Code)?|ChatGPT|Codex|Cursor|Gemini|Copilot|Anthropic|OpenAI|Kimi|Grok|Windsurf|Aider)"
PROMO = re.compile(r"\b(?:generated|made|built|created|written|powered)\s+(?:with|by|using)\s*\[?" + AI + r"\b|claude-projects-attribution", re.I)
SESSION = re.compile(r"https?://(?:www\.)?(?:claude\.ai/(?:code/session[_/]|chat/|project/)|chatgpt\.com/(?:c/|share/)|cursor\.com/(?:agents?/|sessions?/)|(?:www\.)?gemini\.google\.com/(?:app|share)/)", re.I)
TRAILER = re.compile(r"^\s*co-authored-by\s*:\s*(?:" + AI + r"\b|[^\n]*@(?:anthropic\.com|openai\.com|cursor\.com))", re.I)
CREDIT = re.compile(
    r"\b(?:used|using|with|by|thanks to|credit(?:s|ed)?(?: to)?|assisted by|in collaboration with|co-authored with)\s+(?:the\s+)?" + AI
    + r"\b|\b" + AI + r"\s+(?:helped|wrote|built|created|designed|generated|authored|assisted|suggested|contributed|implemented|developed|and I)\b"
    + r"|\b(?:author|creator|photographer|copyright|credit)\s*[\"']?\s*[:=]\s*[\"']?\s*" + AI + r"\b", re.I)
META = re.compile(r"<meta\b(?=[^>]*(?:name|property)\s*=\s*[\"'](?:author|creator|article:author|og:author)[\"'])(?=[^>]*content\s*=\s*[\"']\s*" + AI + r"\b)[^>]*>", re.I)

def git(repo, *args, missing=False):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if result.returncode:
        if missing and result.returncode == 128:
            return None
        raise ValueError(f"Git {args[0]} failed (exit {result.returncode})")
    return result.stdout.decode("utf-8", errors="strict")

def normalized(line):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", line)).split())

def digest(line):
    return hashlib.sha256(line.strip().encode("utf-8")).hexdigest()

def classify(line, source):
    if SESSION.search(line):
        return "private-session-link"
    if "claude-projects-attribution" in line.lower():
        return "automated-signature"
    if not source:
        if TRAILER.search(line):
            return "ai-coauthor-review"
        if PROMO.search(line):
            return "automated-signature"
        return None
    if META.search(line) or CREDIT.search(line) or CREDIT.search(normalized(line)) or PROMO.search(line):
        return "public-attribution-review"
    return None

def ledger(raw):
    if raw is None:
        return set()
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("approvals"), list):
        raise ValueError("Invalid attribution approvals schema")
    result = set()
    for entry in data["approvals"]:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256", "owner_reference"}:
            raise ValueError("Invalid attribution approval entry")
        path, sha, reference = (entry[k] for k in ("path", "sha256", "owner_reference"))
        if not all(isinstance(value, str) for value in (path, sha, reference)):
            raise ValueError("Approval values must be strings")
        if not path or not re.fullmatch(r"[a-f0-9]{64}", sha) or not reference.strip():
            raise ValueError("Incomplete attribution approval entry")
        if (path, sha) in result:
            raise ValueError("Duplicate attribution approval entry")
        result.add((path, sha))
    return result

def selected(path, scope):
    p = Path(path)
    if scope == "site":
        return p.suffix.lower() in {".html", ".htm"} and (len(p.parts) == 1 or p.parts[0] in {"about", "ai", "lab", "systems", "work", "writing", "site-snippet"})
    if scope == "articles":
        return p.parts[0] == "articles" and p.suffix.lower() == ".md"
    if scope == "queue":
        return p.parts[0] == "scheduled" and p.name in {"index.html", "meta.toml"}
    return False

STAGED_PATTERNS = {
    "regenerate": (re.compile(r"drafts/scheduled/[^/]+/(?:index\.html|meta\.toml)"),),
    "sync": (
        re.compile(r"scheduled/[^/]+/(?:index\.html|meta\.toml)"),
        re.compile(r"rollouts/published-article-refresh/bundles/[^/]+/[^/]+/(?:index\.html|meta\.toml|provenance\.json)"),
    ),
    "consume": (re.compile(r"scheduled/[^/]+/(?:index\.html|meta\.toml)"),),
    "receipt": (re.compile(r"rollouts/published-article-refresh/receipts/[^/]+\.json"),),
}


def staged_review(repo, scope, approval_file, expected_head):
    """Review exactly one generated commit on the current main tip."""
    if scope not in STAGED_PATTERNS or not re.fullmatch(r"[a-f0-9]{40}", expected_head or ""):
        raise ValueError("Invalid staged review scope or SHA")
    base = git(repo, "rev-parse", "refs/remotes/origin/main").strip()
    head = git(repo, "rev-parse", "HEAD").strip()
    parents = git(repo, "rev-list", "--parents", "-n", "1", head).split()
    if head != expected_head or parents != [head, base]:
        raise ValueError("Staged commit is not exactly one commit on current main")
    if git(repo, "status", "--porcelain"):
        raise ValueError("Staged review requires a clean checkout")
    approvals = ledger(blob(repo, base, approval_file) if git(repo, "ls-tree", "-z", base, "--", approval_file) else None)
    message = git(repo, "show", "-s", "--format=%B", head)
    results = list(findings("@commit", enumerate(message.splitlines(), 1), False, approvals))
    entries = git(repo, "diff", "--name-status", "--no-renames", "-z", base, head).split("\0")
    if not entries or entries[-1] != "" or len(entries) < 3 or len(entries[:-1]) % 2:
        raise ValueError("Missing or invalid staged diff")
    for status, path in zip(entries[:-1:2], entries[1:-1:2]):
        if not any(pattern.fullmatch(path) for pattern in STAGED_PATTERNS[scope]):
            raise ValueError("Staged change outside permitted generated paths")
        if status not in {"A", "M", "D"} or (scope == "consume" and status != "D") or (scope == "receipt" and status != "A"):
            raise ValueError("Invalid staged change type")
        for ref in (base, head):
            entry = git(repo, "ls-tree", "-z", ref, "--", path)
            if entry and not entry.startswith("100644 blob "):
                raise ValueError("Staged path must be a regular non-executable file")
        results.extend(findings(path, added_lines(blob(repo, base, path), blob(repo, head, path)), True, approvals))
    if scope == "receipt" and len(entries) != 3:
        raise ValueError("Only one append-only receipt may be staged")
    return results


def added_lines(before, after):
    a, b = before.splitlines(), after.splitlines()
    for kind, _, _, start, end in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if kind in {"insert", "replace"}:
            for index in range(start, end):
                yield index + 1, b[index]

def findings(path, lines, source, approvals):
    for number, line in lines:
        kind = classify(line, source)
        if kind and (kind in {"private-session-link", "automated-signature"} or (path, digest(line)) not in approvals):
            yield (path, number, kind, digest(line))

def blob(repo, ref, path):
    # A missing path is normal for a new file; other failures are not.
    if git(repo, "ls-tree", "-z", ref, "--", path) == "":
        return ""
    return git(repo, "show", f"{ref}:{path}")

def working_file(repo, path):
    target = repo / path
    if target.is_symlink() or not target.resolve().is_relative_to(repo.resolve()):
        raise ValueError("Refusing symlink or out-of-repository candidate")
    return target.read_text(encoding="utf-8") if target.is_file() else ""

def collect(repo, mode, scope, approval_file, event_file, expected_head=None):
    if mode == "staged":
        return staged_review(repo, scope, approval_file, expected_head)
    results = []
    if mode == "pr":
        event = json.loads(event_file.read_text(encoding="utf-8"))["pull_request"]
        base, head = (event[key]["sha"] for key in ("base", "head"))
        if not all(re.fullmatch(r"[a-f0-9]{40}", s) for s in (base, head)):
            raise ValueError("Invalid event SHA")
        if git(repo, "rev-parse", "HEAD").strip() != head:
            raise ValueError("Checkout does not match PR head")
        merge_base = git(repo, "merge-base", base, head).strip()
        approvals = ledger(blob(repo, base, approval_file) if git(repo, "ls-tree", "-z", base, "--", approval_file) else None)
        results.extend(findings("@pr-body", enumerate((event.get("body") or "").splitlines(), 1), False, approvals))
        results.extend(findings("@pr-title", [(1, event["title"])], False, approvals))
        commits = git(repo, "log", "--format=%H", f"{base}..{head}").splitlines()
        for commit in commits:
            message = git(repo, "show", "-s", "--format=%B", commit)
            results.extend(findings("@commit", enumerate(message.splitlines(), 1), False, approvals))
        paths = git(repo, "diff", "--name-only", "--no-renames", "-z", merge_base, head).split("\0")
        for path in paths:
            if path and selected(path, scope):
                results.extend(findings(path, added_lines(blob(repo, merge_base, path), blob(repo, head, path)), True, approvals))
    else:
        approval_path = Path(approval_file)
        approvals = ledger(approval_path.read_text(encoding="utf-8") if approval_path.is_file() else None)
        paths = set(git(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD").split("\0"))
        paths.update(git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0"))
        for path in sorted(paths):
            if path and selected(path, scope):
                results.extend(findings(path, added_lines(blob(repo, "HEAD", path), working_file(repo, path)), True, approvals))
    return results

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["pr", "candidate", "staged"], required=True)
    parser.add_argument("--scope", choices=["none", "site", "articles", "queue", *STAGED_PATTERNS], required=True)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--approvals", required=True)
    parser.add_argument("--event", type=Path)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    try:
        results = collect(args.repository.resolve(), args.mode, args.scope, args.approvals, args.event, args.expected_head)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        print(f"Attribution check could not establish review evidence: {type(error).__name__}", file=sys.stderr)
        return 2
    for path, line, kind, sha in results:
        # repr escapes control characters; no PR/commit/source contents are logged.
        print(f"{kind}: {path!r}:{line} sha256={sha}")
    print(f"Attribution review: {len(results)} finding(s).")
    return int(bool(results))

if __name__ == "__main__":
    sys.exit(main())
