import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from check import added_lines, classify, collect, digest, ledger

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.write("writing/existing/index.html", "<p>I used Claude to help.</p>\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def write(self, path, text):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self, message="test change"):
        self.git("add", ".")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def event(self, base, head, body="", title="Review"):
        f = self.repo / ".git" / "event.json"
        f.write_text(json.dumps({"pull_request":{"base":{"sha":base},"head":{"sha":head},"body":body,"title":title}}))
        return f

    def pr(self, base, head, body=""):
        return collect(self.repo, "pr", "site", ".atlas/attribution-approvals.json", self.event(base,head,body))

    def test_signatures(self):
        for value in ["Generated with [Claude Code]", "Made with Cursor", "Co-Authored-By: Claude <example@anthropic.com>", "https://claude.ai/code/session_example", "<!-- claude-projects-attribution -->"]:
            with self.subTest(value=value):
                self.assertIsNotNone(classify(value,False))
        self.assertIsNone(classify("Compare Claude and Gemini model latency.",False))

    def test_public_attribution(self):
        for value in ["I used Claude to explain how each next step worked.", "written by code that Claude and I wrote", '<meta name="author" content="Claude">', 'Created with <b>ChatGPT</b>']:
            with self.subTest(value=value):
                self.assertIsNotNone(classify(value,True))

    def test_unchanged_existing_credits(self):
        self.write("writing/existing/index.html", "<p>I used Claude to help.</p>\n<p>New ordinary text.</p>\n")
        self.assertEqual(self.pr(self.base,self.commit()), [])

    def test_pr_body_commit_and_new_source(self):
        self.write("writing/new/index.html", "<p>Claude and I wrote this.</p>")
        head = self.commit("Co-Authored-By: Codex <example@example.invalid>")
        findings = self.pr(self.base,head,"Generated with Claude Code")
        self.assertEqual({f[2] for f in findings}, {"public-attribution-review","automated-signature","ai-coauthor-review"})

    def test_pr_cannot_self_approve(self):
        line = "<p>Claude and I wrote this.</p>"
        path = "writing/new/index.html"
        approval = {"version":1,"approvals":[{"path":path,"sha256":digest(line),"owner_reference":"owner review record"}]}
        self.write(".atlas/attribution-approvals.json",json.dumps(approval))
        self.write(path,line)
        self.assertEqual(len(self.pr(self.base,self.commit())),1)

    def test_prior_exact_approval(self):
        line = "<p>Claude and I wrote this.</p>"
        path = "writing/new/index.html"
        self.write(".atlas/attribution-approvals.json",json.dumps({"version":1,"approvals":[{"path":path,"sha256":digest(line),"owner_reference":"owner review record"}]}))
        base = self.commit("approval")
        self.write(path,line)
        self.assertEqual(self.pr(base,self.commit()),[])

    def test_publication_candidate_untracked_and_modified(self):
        self.write("writing/new/index.html", "<p>I used Claude to explain.</p>")
        self.write("writing/existing/index.html", "<p>I used Claude to help.</p>\n<p>Claude and I wrote another section.</p>")
        result = collect(self.repo,"candidate","site",str(self.repo/"absent.json"),None)
        self.assertEqual(len(result),2)
        self.assertEqual({f[0] for f in result},{"writing/new/index.html","writing/existing/index.html"})

    def staged(self, operation, head, base=None):
        self.git("update-ref", "refs/remotes/origin/main", base or self.base)
        return collect(self.repo, "staged", operation, ".atlas/attribution-approvals.json", None, head)

    def test_staged_regenerate_checks_new_credit_and_commit(self):
        self.write("drafts/scheduled/example/index.html", "<p>Claude and I wrote this.</p>")
        head = self.commit("Co-Authored-By: Codex <example@example.invalid>")
        self.assertEqual({f[2] for f in self.staged("regenerate", head)}, {"public-attribution-review", "ai-coauthor-review"})

    def test_staged_clean_sync(self):
        self.write("scheduled/example/index.html", "<p>Engineering article.</p>")
        self.write("rollouts/published-article-refresh/bundles/request/example/provenance.json", "{}")
        self.assertEqual(self.staged("sync", self.commit()), [])

    def test_staged_outside_generated_paths_fails(self):
        self.write(".github/workflows/attribution-review.yml", "name: Unsafe")
        with self.assertRaises(ValueError):
            self.staged("sync", self.commit())

    def test_staged_stale_parent_fails(self):
        self.write("scheduled/example/meta.toml", 'title = "Example"')
        head = self.commit()
        with self.assertRaises(ValueError):
            self.staged("sync", head, base=head)

    def test_staged_wrong_head_fails(self):
        self.write("scheduled/example/meta.toml", 'title = "Example"')
        self.commit()
        with self.assertRaises(ValueError):
            self.staged("sync", self.base)

    def test_consume_rejects_addition(self):
        self.write("scheduled/example/meta.toml", 'title = "Example"')
        with self.assertRaises(ValueError):
            self.staged("consume", self.commit())

    def test_receipt_requires_exactly_one_new_file(self):
        self.write("rollouts/published-article-refresh/receipts/one.json", "{}")
        self.write("rollouts/published-article-refresh/receipts/two.json", "{}")
        with self.assertRaises(ValueError):
            self.staged("receipt", self.commit())

    def test_ledger_rejects_invalid(self):
        for value in ["", "{}", '{"version":1,"approvals":[{}]}']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                ledger(value)

    def test_private_link_cannot_be_approved(self):
        self.assertEqual(classify("https://claude.ai/chat/example",True),"private-session-link")

    def test_diff_ignores_removal(self):
        self.assertEqual(list(added_lines("credit\noriginal","original")),[])

if __name__ == "__main__":
    unittest.main()
