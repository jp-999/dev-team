"""Self-check for office/server.py: fallback chain + request checks, with stub `claude` / `hermes` CLIs.

Run:  python3 office/test_server.py
"""
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

BIN = Path(tempfile.mkdtemp())
STUBS = {
    "claude": '#!/bin/sh\necho "Not logged in ($*)" >&2\nexit 1\n',
    # ChatGPT plan is "rate limited"; any other provider answers with the args it got.
    "hermes": '#!/bin/sh\ncase "$*" in *openai-codex*) echo "429 rate limited" >&2; exit 2;; esac\necho "reply: $*"\n',
}
for name, body in STUBS.items():
    (BIN / name).write_text(body)
    (BIN / name).chmod(stat.S_IRWXU)
os.environ["PATH"] = str(BIN) + os.pathsep + os.environ["PATH"]
os.environ["ANTHROPIC_API_KEY"] = ""  # empty, not unset: server.load_env (setdefault) would refill it from office/.env
for k in [k for k in os.environ if k.startswith("OFFICE_")]:
    del os.environ[k]
# Set every office setting, so a developer's office/.env can't change the outcome.
os.environ.update(OFFICE_MODE="subscription", OFFICE_CLAUDE_MODEL="claude-opus-5-5", OFFICE_EFFORT="medium",
                  OFFICE_HERMES_PROVIDER="openai-codex", OFFICE_HERMES_MODEL="gpt-6-sol",
                  OFFICE_FALLBACKS="api,hermes:openai-codex,hermes:xai-oauth")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server  # noqa: E402


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.host = "127.0.0.1:{}".format(cls.httpd.server_address[1])
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def post(self, body, origin=None):
        origin = origin or "http://" + self.host
        req = urllib.request.Request("http://" + self.host + "/api/claude", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Origin": origin})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def test_parse_route(self):
        self.assertEqual(server.parse_route("api"), ("api", "", ""))
        self.assertEqual(server.parse_route("hermes"), ("hermes", "default", ""))
        self.assertEqual(server.parse_route("hermes:gemini"), ("hermes", "gemini", "gemini-3.8-flash"))
        self.assertEqual(server.parse_route("hermes:openrouter:meta/llama:8b"), ("hermes", "openrouter", "meta/llama:8b"))
        self.assertIsNone(server.parse_route("hermes:--yolo"))
        self.assertIsNone(server.parse_route("api:x"))

    def test_falls_back_in_order(self):
        status, res = self.post({"prompt": "You are Ana. Hi", "mode": "subscription"})
        self.assertEqual(status, 200)
        self.assertIn("hermes · xai-oauth · grok-4.6", res["served_by"])
        self.assertIn("--provider xai-oauth -m grok-4.6", res["reply"])
        self.assertEqual([f.split(":")[0] for f in res["failed"]],
                         ["claude-opus-5-5 · medium · Claude plan", "claude-opus-5-5 · medium · Claude API",
                          "hermes · openai-codex · gpt-6-sol"])

    def test_no_fallback_reports_error(self):
        status, res = self.post({"prompt": "You are Ana. Hi", "mode": "subscription", "fallback": False})
        self.assertEqual(status, 502)
        self.assertIn("Not logged in (-p --safe-mode --tools  --strict-mcp-config --no-session-persistence --model opus",
                      res["error"])
        self.assertNotEqual(server.NEUTRAL_DIR, tempfile.gettempdir())  # never the shared /tmp
        self.assertEqual(stat.S_IMODE(os.stat(server.NEUTRAL_DIR).st_mode), 0o700)

    def test_hermes_default_provider_passes_no_flags(self):
        status, res = self.post({"prompt": "You are Ana. Hi", "mode": "hermes", "provider": "default", "fallback": False})
        self.assertEqual((status, res["reply"]), (200, "reply: -z You are Ana. Hi"))

    def test_rejects_other_sites_and_bad_input(self):
        self.assertEqual(self.post({"prompt": "You are Ana"}, origin="http://evil.example")[0], 403)
        self.assertEqual(self.post({"prompt": "--help"})[0], 400)
        self.assertEqual(self.post({"prompt": "Hi", "mode": "hermes", "provider": "-x"})[0], 400)


if __name__ == "__main__":
    unittest.main()
