"""Local server for the office view: serves the static files and lets the team talk to Claude.

Two ways to reach Claude (pick per request in the UI, default from office/.env):
  subscription - your Claude Pro/Max plan, through the logged-in Claude Code CLI (`claude -p`)
  api          - an Anthropic API key (ANTHROPIC_API_KEY), through the official `anthropic` SDK

Run:  python3 office/server.py   then open http://localhost:8011/
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent

MODES = ["subscription", "api"]
MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2"]
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
# Claude Code CLI aliases: always resolve to the latest model of that family your plan allows.
CLI_ALIAS = {"claude-opus-5-5": "opus", "claude-sonnet-5-5": "sonnet", "claude-haiku-5-5": "haiku", "claude-fable-5-2": "fable"}


def load_env(path: Path) -> None:
    """Read KEY=VALUE lines from office/.env; real environment variables win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env(HERE / ".env")


def defaults() -> dict:
    pick = lambda key, allowed, fallback: os.getenv(key) if os.getenv(key) in allowed else fallback
    return {
        "mode": pick("CLAUDE_MODE", MODES, "subscription"),
        "model": pick("CLAUDE_MODEL", MODELS, "claude-opus-5-5"),
        "effort": pick("CLAUDE_EFFORT", EFFORTS, "medium"),
    }


def ask_subscription(prompt: str, model: str, effort: str) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code CLI not found. Install it and run `claude` once to log in with your plan.")
    env = dict(os.environ)
    # Without this, Claude Code would bill the API key instead of your subscription.
    env.pop("ANTHROPIC_API_KEY", None)
    out = subprocess.run(
        [exe, "-p", "--model", CLI_ALIAS[model], "--effort", effort, "--output-format", "text"],
        input=prompt, capture_output=True, text=True, timeout=300, env=env,
    )
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout or "claude exited with an error").strip()[:500])
    return out.stdout.strip()


def ask_api(prompt: str, model: str, effort: str) -> str:
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set (put it in office/.env).")
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("API mode needs the SDK: python3 -m pip install anthropic")
    client = anthropic.Anthropic()
    kwargs = dict(
        model=model,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        messages=[{"role": "user", "content": prompt}],
    )
    if model == "claude-haiku-5-5":  # Haiku has no server-side refusal fallback
        resp = client.messages.create(**kwargs)
    else:  # on a safety refusal, the API re-runs the request on a fallback model
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request.")
    return "".join(b.text for b in resp.content if b.type == "text").strip()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(HERE), **kw)

    def _json(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/claude/config":
            return self._json(200, {"defaults": defaults(), "modes": MODES, "models": MODELS, "efforts": EFFORTS,
                                    "api_key_set": bool(os.getenv("ANTHROPIC_API_KEY")),
                                    "cli_found": bool(shutil.which("claude"))})
        name = Path(self.translate_path(self.path)).name
        if name.startswith(".") or name.endswith(".py"):
            return self.send_error(404)  # never serve .env or server code
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/claude":
            return self.send_error(404)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except json.JSONDecodeError:
            return self._json(400, {"error": "invalid JSON"})
        d = defaults()
        mode, model, effort = body.get("mode") or d["mode"], body.get("model") or d["model"], body.get("effort") or d["effort"]
        prompt = str(body.get("prompt") or "").strip()
        if mode not in MODES or model not in MODELS or effort not in EFFORTS or not prompt:
            return self._json(400, {"error": "need prompt and a valid mode/model/effort"})
        try:
            fn = ask_subscription if mode == "subscription" else ask_api
            return self._json(200, {"reply": fn(prompt[:8000], model, effort), "mode": mode, "model": model, "effort": effort})
        except Exception as exc:  # report any backend failure to the UI instead of dropping the connection
            return self._json(502, {"error": str(exc)})


def main() -> None:
    port = int(os.getenv("OFFICE_PORT", "8011"))
    d = defaults()
    print("Office: http://localhost:{}/  (Claude default: {mode} · {model} · effort {effort})".format(port, **d))
    # Localhost only: this server can spend your plan / API key.
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
