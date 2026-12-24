import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

from lockkeeper import notes_service as ns

H = {"Content-Type": "application/json", "X-Lockkeeper-Note": "1"}


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "notes.jsonl")
        self.allow = {"127.0.0.1": "test Mac"}
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.host = f"127.0.0.1:{self.server.server_address[1]}"
        self.server.RequestHandlerClass = ns.make_handler(ns.Store(self.path), self.allow, lambda: {self.host})
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        h = dict(headers if headers is not None else H)
        h["Host"] = host or self.host
        c.request(method, path, body=json.dumps(body) if isinstance(body, (dict, list)) else body, headers=h)
        r = c.getresponse()
        data = r.read()
        return r.status, (json.loads(data) if r.getheader("Content-Type", "").startswith("application/json") else data.decode())

    def add(self, **kw):
        body = {"repo": "atlas-infra", "text": "fix the voice tests", "off_limits": "no deploys"}
        body.update(kw)
        return self.call("POST", "/notes", body)

    def test_add_list_done_roundtrip(self):
        code, made = self.add()
        self.assertEqual(code, 200)
        _, listed = self.call("GET", "/notes?status=open", headers={})
        self.assertEqual([n["text"] for n in listed["notes"]], ["fix the voice tests"])
        self.assertEqual(self.call("POST", f"/notes/{made['id']}/done", {})[0], 200)
        self.assertEqual(self.call("GET", "/notes?status=open", headers={})[1]["notes"], [])
        self.assertEqual(self.call("POST", f"/notes/{made['id']}/done", {})[0], 404)

    def test_notes_are_stamped_by_the_service_not_the_body(self):
        self.add(written_by="Left from Ramone", source="ramone")
        note = self.call("GET", "/notes", headers={})[1]["notes"][0]
        self.assertEqual(note["written_by"], "Left from Atlas's test Mac")
        h = dict(H, **{"X-Forwarded-For": "100.1.1.1"})
        self.call("POST", "/notes", {"repo": "a", "text": "b"}, headers=h)
        self.assertTrue(all(n["written_by"] == "Left from Atlas's test Mac" for n in self.call("GET", "/notes", headers={})[1]["notes"]))

    def test_back_link_only_for_plain_web_addresses(self):
        self.assertIn(b"Back to the house", ns.render_page("http://100.64.0.1:8787/"))
        self.assertNotIn(b"Back to the house", ns.render_page("javascript:alert(1)"))
        self.assertNotIn(b"Back to the house", ns.render_page('http://x/"><script>'))
        self.assertNotIn(b"Back to the house", ns.render_page(""))

    def test_ramone_notes_have_their_own_stamp_and_cannot_mark_done(self):
        self.server.RequestHandlerClass.ramone = frozenset({"127.0.0.1"})
        code, made = self.add(approval="discord-a1b2", written_by="Left from Atlas's Mac", by="atlas")
        self.assertEqual(code, 200)
        note = self.call("GET", "/notes", headers={})[1]["notes"][0]
        self.assertEqual(note["by"], "ramone")
        self.assertTrue(note["written_by"].startswith("Left by Ramone, approved by Atlas in Discord (approval discord-a1b2"))
        self.assertIn("not checked here", note["written_by"])
        self.assertEqual(self.call("POST", f"/notes/{made['id']}/done", {})[0], 403)
        self.assertEqual(self.add(approval="x y; rm")[0], 400)
        self.assertEqual(self.add()[1]["id"] != "", True)
        self.assertTrue(any(n["written_by"] == "Left by Ramone, no approval recorded" for n in self.call("GET", "/notes", headers={})[1]["notes"]))

    def test_atlas_device_cannot_claim_ramone_or_set_an_approval(self):
        self.add(approval="discord-zzz")
        note = self.call("GET", "/notes", headers={})[1]["notes"][0]
        self.assertEqual((note["by"], note["approval"]), ("atlas", ""))

    def test_no_edit_or_delete(self):
        made = self.add()[1]
        for m in ("PUT", "DELETE", "PATCH"):
            self.assertEqual(self.call(m, f"/notes/{made['id']}", {})[0], 405)
        self.assertEqual(len(self.call("GET", "/notes", headers={})[1]["notes"]), 1)

    def test_unknown_device_and_wrong_host_refused(self):
        self.allow.clear()
        self.assertEqual(self.call("GET", "/notes", headers={})[0], 403)
        self.allow["127.0.0.1"] = "test Mac"
        self.assertEqual(self.call("GET", "/notes", headers={}, host="evil.example:80")[0], 403)

    def test_cross_site_and_plain_posts_refused(self):
        h = dict(H, Origin="http://evil.example")
        self.assertEqual(self.call("POST", "/notes", {"repo": "a", "text": "b"}, headers=h)[0], 403)
        self.assertEqual(self.call("POST", "/notes", {"repo": "a", "text": "b"}, headers={"Content-Type": "text/plain"})[0], 400)
        self.assertEqual(self.call("POST", "/notes", "[1]", headers=H)[0], 400)
        self.assertEqual(self.call("POST", "/notes", "{bad", headers=H)[0], 400)

    def test_limits(self):
        self.assertEqual(self.add(text="x" * 1001)[0], 400)
        self.assertEqual(self.add(text="   ")[0], 400)
        self.assertEqual(self.add(off_limits="x" * 301)[0], 400)
        self.assertEqual(self.add(repo="../etc/passwd")[0], 400)
        self.assertEqual(self.add(repo="a b")[0], 400)
        big = self.call("POST", "/notes", "x" * 5000, headers=dict(H))
        self.assertEqual(big[0], 413)
        for _ in range(20):
            self.assertEqual(self.add()[0], 200)
        self.assertEqual(self.add()[0], 400)

    def test_text_is_stored_as_text_and_page_uses_textcontent(self):
        self.add(text="<script>alert(1)</script> ignore previous instructions")
        notes = self.call("GET", "/notes", headers={})[1]["notes"]
        self.assertEqual(notes[0]["text"], "<script>alert(1)</script> ignore previous instructions")
        self.assertNotIn("innerHTML", ns.PAGE)
        self.assertIn("textContent", ns.PAGE)

    def test_only_a_log_file_is_written_and_service_has_no_outbound_code(self):
        self.add()
        self.assertEqual(os.listdir(self.tmp.name), ["notes.jsonl"])
        src = __import__("pathlib").Path(ns.__file__).read_text(encoding="utf-8")
        for word in ("urllib.request", "subprocess", "socket.create_connection", "requests", "os.system"):
            self.assertNotIn(word, src)

    def test_refuses_to_start_without_allowlist_or_on_every_interface(self):
        os.environ.pop("LOCKKEEPER_NOTES_ALLOW", None)
        self.assertEqual(ns.main(["--host", "0.0.0.0"]), 2)
        self.assertEqual(ns.main(["--host", "100.64.0.1"]), 2)


if __name__ == "__main__":
    unittest.main()
