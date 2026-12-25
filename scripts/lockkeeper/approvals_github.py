"""The only door from the approvals desk to GitHub.

Everything the desk does on GitHub goes through `Client.request`, which has a fixed list of allowed calls:
  reads    GET on one repository's pull requests, files, check runs, Actions runs and commit statuses, plus one
           fixed GraphQL query (review threads and reviews)
  merge    PUT   /repos/{repo}/pulls/{n}/merge    squash only, always with the head sha that was shown
  close    PATCH /repos/{repo}/pulls/{n}          body is exactly {"state": "closed"}
There is no call that deletes a branch, edits a file, comments, approves, or touches settings. Writes are also
refused here unless the caller says they are allowed, so a practice (dry run) can never write by mistake.

The token comes from the process environment and is removed from it at start. It is never logged, returned or
put in an error text.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Callable

API = "https://api.github.com"
REPO_NAME = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
OWNER = "AtlasReaper311"

THREADS_QUERY = (
    "query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){"
    "reviewThreads(first:100){totalCount pageInfo{hasNextPage} nodes{isResolved}}"
    "latestReviews(first:50){nodes{state}}}}}"
)

# transport(method, url, headers, body_bytes_or_None) -> (status, parsed_json_or_None)
Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, Any]]


class Refused(Exception):
    """The call is not on the allowed list. Raised before anything is sent."""


def urllib_transport(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, Any]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 (https only, fixed host)
            raw = resp.read(4_000_000)
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read(200_000) or b"null")
        except (ValueError, OSError):
            return err.code, None
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return -1, None


class Client:
    def __init__(self, token: str, transport: Transport = urllib_transport, writes_allowed: Callable[[], bool] = lambda: False) -> None:
        self._token = token
        self._transport = transport
        self._writes_allowed = writes_allowed
        self.write_count = 0

    def __repr__(self) -> str:  # never show the token
        return "Client(token=<hidden>)"

    # ---- the allow list -------------------------------------------------
    @staticmethod
    def _allowed(method: str, path: str, body: Any) -> str | None:
        """Return "read" or "write" for an allowed call, or None."""
        if method == "GET" and re.fullmatch(
            rf"/repos/{OWNER}/[A-Za-z0-9._-]{{1,100}}/(pulls(/\d{{1,7}}(/files)?)?|commits/[0-9a-f]{{40}}/(check-runs|status)|actions/runs)", path
        ):
            return "read"
        if method == "POST" and path == "/graphql":
            return "read" if isinstance(body, dict) and body.get("query") == THREADS_QUERY else None
        if method == "PUT" and re.fullmatch(rf"/repos/{OWNER}/[A-Za-z0-9._-]{{1,100}}/pulls/\d{{1,7}}/merge", path):
            ok = isinstance(body, dict) and set(body) == {"sha", "merge_method"} and body.get("merge_method") == "squash" and re.fullmatch(r"[0-9a-f]{40}", str(body.get("sha")))
            return "write" if ok else None
        if method == "PATCH" and re.fullmatch(rf"/repos/{OWNER}/[A-Za-z0-9._-]{{1,100}}/pulls/\d{{1,7}}", path):
            return "write" if body == {"state": "closed"} else None
        return None

    def request(self, method: str, path: str, query: dict[str, Any] | None = None, body: Any = None) -> tuple[int, Any]:
        kind = self._allowed(method, path, body)
        if kind is None:
            raise Refused(f"{method} {path} is not an allowed call")
        if kind == "write":
            if not self._writes_allowed():
                raise Refused("writes are switched off")
            self.write_count += 1
        url = API + path
        if query:
            url += "?" + "&".join(f"{k}={v}" for k, v in sorted(query.items()))
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "lockkeeper-approvals",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        return self._transport(method, url, headers, data)

    # ---- reading the facts about one change -----------------------------
    def list_open(self, repo: str, limit: int) -> list[dict[str, Any]] | None:
        status, data = self.request("GET", f"/repos/{OWNER}/{repo}/pulls", {"state": "open", "per_page": min(limit, 100)})
        return data if status == 200 and isinstance(data, list) else None

    def facts(self, repo: str, number: int) -> dict[str, Any] | None:
        """Everything the rules need about one change, or None when GitHub could not be read at all.

        A field that could not be read is None (never a guess), and the rules treat None as a failure.
        """
        if not REPO_NAME.match(repo):
            return None
        base = f"/repos/{OWNER}/{repo}"
        status, pr = self.request("GET", f"{base}/pulls/{int(number)}")
        if status != 200 or not isinstance(pr, dict):
            return None
        head = pr.get("head") or {}
        head_repo = (head.get("repo") or {}).get("full_name")
        base_repo = ((pr.get("base") or {}).get("repo") or {}).get("full_name")
        sha = str(head.get("sha") or "")
        out: dict[str, Any] = {
            "repo": repo, "number": int(number), "title": " ".join(str(pr.get("title") or "").split())[:90],
            "url": f"https://github.com/{OWNER}/{repo}/pull/{int(number)}",
            "author": str((pr.get("user") or {}).get("login") or ""), "state": pr.get("state"), "merged": bool(pr.get("merged")),
            "draft": bool(pr.get("draft")), "base": str((pr.get("base") or {}).get("ref") or ""),
            "default_branch": str(((pr.get("base") or {}).get("repo") or {}).get("default_branch") or ""),
            "is_fork": (head_repo != base_repo) if head_repo and base_repo else None,
            "head_sha": sha, "mergeable_state": pr.get("mergeable_state"),
            "changed_files": pr.get("changed_files") if isinstance(pr.get("changed_files"), int) else None,
            "additions": pr.get("additions") if isinstance(pr.get("additions"), int) else None,
            "deletions": pr.get("deletions") if isinstance(pr.get("deletions"), int) else None,
            "files": None, "files_complete": False, "check_runs": None, "workflow_runs": None, "statuses": None,
            "threads_open": None, "changes_requested": None,
        }
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            return out
        files: list[dict[str, Any]] = []
        complete = True
        for page in range(1, 5):
            st, chunk = self.request("GET", f"{base}/pulls/{int(number)}/files", {"per_page": 100, "page": page})
            if st != 200 or not isinstance(chunk, list):
                complete = False
                break
            files.extend({"filename": f.get("filename"), "previous_filename": f.get("previous_filename"), "status": f.get("status")} for f in chunk if isinstance(f, dict))
            if len(chunk) < 100:
                break
        else:
            complete = False  # more than 400 files: far too many to judge
        if complete:
            out["files"], out["files_complete"] = files, True
        st, runs = self.request("GET", f"{base}/commits/{sha}/check-runs", {"per_page": 100})
        if st == 200 and isinstance(runs, dict) and runs.get("total_count", 0) <= 100:
            out["check_runs"] = [{"status": r.get("status"), "conclusion": r.get("conclusion")} for r in runs.get("check_runs") or [] if isinstance(r, dict)]
        st, wf = self.request("GET", f"{base}/actions/runs", {"head_sha": sha, "per_page": 100})
        if st == 200 and isinstance(wf, dict) and wf.get("total_count", 0) <= 100:
            out["workflow_runs"] = [{"status": r.get("status"), "conclusion": r.get("conclusion")} for r in wf.get("workflow_runs") or [] if isinstance(r, dict)]
        st, comb = self.request("GET", f"{base}/commits/{sha}/status")
        if st == 200 and isinstance(comb, dict):
            out["statuses"] = [{"state": s.get("state")} for s in comb.get("statuses") or [] if isinstance(s, dict)]
        st, gql = self.request("POST", "/graphql", body={"query": THREADS_QUERY, "variables": {"o": OWNER, "r": repo, "n": int(number)}})
        node = (((gql or {}).get("data") or {}).get("repository") or {}).get("pullRequest") if st == 200 and isinstance(gql, dict) and not gql.get("errors") else None
        if isinstance(node, dict):
            threads = node.get("reviewThreads") or {}
            if not (threads.get("pageInfo") or {}).get("hasNextPage") and isinstance(threads.get("nodes"), list):
                out["threads_open"] = sum(1 for t in threads["nodes"] if not t.get("isResolved"))
            out["changes_requested"] = any(r.get("state") == "CHANGES_REQUESTED" for r in (node.get("latestReviews") or {}).get("nodes") or [])
        return out

    # ---- the two writes --------------------------------------------------
    def merge(self, repo: str, number: int, sha: str) -> tuple[bool, str]:
        status, data = self.request("PUT", f"/repos/{OWNER}/{repo}/pulls/{int(number)}/merge", body={"sha": sha, "merge_method": "squash"})
        if status == 200 and isinstance(data, dict) and data.get("merged") is True:
            return True, "merged"
        return False, {409: "moved", 405: "not_mergeable", 403: "github_refused", 401: "token_rejected", -1: "unreachable"}.get(status, f"github_{status}")

    def close(self, repo: str, number: int) -> tuple[bool, str]:
        status, data = self.request("PATCH", f"/repos/{OWNER}/{repo}/pulls/{int(number)}", body={"state": "closed"})
        if status == 200 and isinstance(data, dict) and data.get("state") == "closed":
            return True, "closed"
        return False, {403: "github_refused", 401: "token_rejected", -1: "unreachable"}.get(status, f"github_{status}")
