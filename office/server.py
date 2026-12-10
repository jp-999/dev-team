"""Local server for the office view: serves the static files and lets the team talk to real models.

Three ways to get a reply (pick per request in the UI, defaults from office/.env):
  subscription - your Claude Pro/Max plan, through the logged-in Claude Code CLI (`claude -p`)
  api          - an Anthropic API key (ANTHROPIC_API_KEY), through the official `anthropic` SDK
  hermes       - Hermes Agent (`hermes -z`): ChatGPT, Grok, Gemini, OpenRouter, ... by plan login or API key

If the main choice fails (plan limit, not signed in, outage, refusal), the OFFICE_FALLBACKS chain is tried in order.

Run:  python3 office/server.py   then open http://localhost:8011/
"""
from __future__ import annotations

import atexit
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent

MODES = ["subscription", "api", "hermes"]
MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2"]
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
# Claude Code CLI aliases: always resolve to the latest model of that family your plan allows.
CLI_ALIAS = {"claude-opus-5-5": "opus", "claude-sonnet-5-5": "sonnet", "claude-haiku-5-5": "haiku", "claude-fable-5-2": "fable"}

# Hermes providers offered in the UI: id -> (label, default model). Ids and models are from the Hermes docs.
# "default" uses whatever you picked in `hermes model` (e.g. Gemini via Google AI Ultra sign-in, Nous Portal).
# Any other Hermes provider id can still be used through OFFICE_HERMES_PROVIDER or OFFICE_FALLBACKS.
HERMES_PROVIDERS = {
    "default": ("Hermes default", ""),
    "openai-codex": ("ChatGPT plan", "gpt-6-sol"),
    "openai-api": ("OpenAI API key", "gpt-6.2-sol"),
    "xai-oauth": ("Grok plan", "grok-4.6"),
    "xai": ("Grok API key", "grok-4.6"),
    "gemini": ("Gemini API key", "gemini-3.8-flash"),
    "openrouter": ("OpenRouter", "openai/gpt-5.5"),
}
DEFAULT_FALLBACKS = "hermes:openai-codex:gpt-6-sol,hermes:xai-oauth:grok-4.6,hermes:gemini:gemini-3.8-flash"
# Provider/model ids end up on a command line: no spaces, and no leading "-" that could pass for a flag.
SAFE_ID = re.compile(r"^[A-Za-z0-9][\w.:/@-]{0,99}$")
# Run the CLIs in a fresh private (0700) folder outside the repo: a reply must not load AGENTS.md/CLAUDE.md and
# start the whole pipeline, nor a .claude/settings.json another local user planted in a shared /tmp.
NEUTRAL_DIR = tempfile.mkdtemp(prefix="devteam-office-")
atexit.register(shutil.rmtree, NEUTRAL_DIR, True)  # True: ignore_errors
TIMEOUT = 300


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


def safe(value: str) -> bool:
    return not value or bool(SAFE_ID.match(value))


def defaults() -> dict:
    pick = lambda key, allowed, fallback: os.getenv(key) if os.getenv(key) in allowed else fallback
    provider = os.getenv("OFFICE_HERMES_PROVIDER") or "openai-codex"
    provider = provider if safe(provider) else "openai-codex"
    hermes_model = os.getenv("OFFICE_HERMES_MODEL") or HERMES_PROVIDERS.get(provider, ("", ""))[1]
    return {
        "mode": pick("OFFICE_MODE", MODES, "subscription"),
        "model": pick("OFFICE_CLAUDE_MODEL", MODELS, "claude-opus-5-5"),
        "effort": pick("OFFICE_EFFORT", EFFORTS, "medium"),
        "provider": provider,
        "hermesModel": hermes_model if safe(hermes_model) else "",
    }


def parse_route(entry: str):
    """'subscription' | 'api' | 'hermes' | 'hermes:<provider>' | 'hermes:<provider>:<model>' -> (mode, provider, model)."""
    mode, _, rest = entry.strip().partition(":")
    provider, _, model = rest.partition(":")
    if mode in ("subscription", "api") and not rest:
        return (mode, "", "")
    if mode == "hermes":
        provider = provider or "default"
        model = model or HERMES_PROVIDERS.get(provider, ("", ""))[1]
        if safe(provider) and safe(model):
            return ("hermes", provider, model)
    return None


def fallbacks() -> list:
    raw = os.getenv("OFFICE_FALLBACKS")
    entries = (DEFAULT_FALLBACKS if raw is None else raw).split(",")  # OFFICE_FALLBACKS= (empty) turns them off
    return [r for r in (parse_route(e) for e in entries if e.strip()) if r]


def label(route, model: str, effort: str) -> str:
    mode, provider, hermes_model = route
    if mode == "hermes":
        return "hermes · {} · {}".format(provider, hermes_model or "its default model")
    return "{} · {} · {}".format(model, effort, "Claude plan" if mode == "subscription" else "Claude API")


def short(route) -> str:
    """Name for the UI's fallback line, e.g. 'ChatGPT plan'."""
    mode, provider, _ = route
    if mode == "hermes":
        return HERMES_PROVIDERS.get(provider, (provider,))[0]
    return "Claude plan" if mode == "subscription" else "Claude API"


def run_cli(cmd: list, name: str, **kw) -> str:
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT, cwd=NEUTRAL_DIR, **kw)
    if out.returncode != 0 or not out.stdout.strip():
        detail = out.stderr or out.stdout or "{} exited with code {}".format(name, out.returncode)
        raise RuntimeError(detail.strip()[:500])
    return out.stdout.strip()


def ask_subscription(prompt: str, model: str, effort: str) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code CLI not found. Install it and run `claude` once to log in with your plan.")
    env = dict(os.environ)
    # Without this, Claude Code would bill the API key instead of your subscription.
    env.pop("ANTHROPIC_API_KEY", None)
    # Text only: --safe-mode loads no CLAUDE.md (not even from parent folders like /tmp), hooks, plugins, skills or
    # MCP (plan auth still works); --tools "" disables every tool; --no-session-persistence saves no transcript.
    return run_cli([exe, "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
                    "--model", CLI_ALIAS[model], "--effort", effort, "--output-format", "text"],
                   "claude", input=prompt, env=env)


def ask_api(prompt: str, model: str, effort: str) -> str:
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set (put it in office/.env).")
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("API mode needs the SDK: python3 -m venv .venv && .venv/bin/python -m pip install anthropic,"
                           " then run .venv/bin/python office/server.py")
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


def ask_hermes(prompt: str, provider: str, model: str) -> str:
    exe = shutil.which("hermes")
    if not exe:
        raise RuntimeError("Hermes Agent not found. Install it and sign in with `hermes model` (see README).")
    cmd = [exe, "-z", prompt]
    if provider != "default":
        cmd += ["--provider", provider]
    if model:
        cmd += ["-m", model]
    # stdin closed: `hermes -z` also reads piped stdin, and must never wait on the server's terminal.
    return run_cli(cmd, "hermes", stdin=subprocess.DEVNULL)


def run_route(route, prompt: str, model: str, effort: str) -> str:
    mode, provider, hermes_model = route
    if mode == "subscription":
        return ask_subscription(prompt, model, effort)
    if mode == "api":
        return ask_api(prompt, model, effort)
    return ask_hermes(prompt, provider, hermes_model)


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

    def _from_this_page(self) -> bool:
        """Blocks other websites (CSRF) and DNS rebinding. Local programs that send no Origin still get in (see README)."""
        host = self.headers.get("Host") or ""
        origin = self.headers.get("Origin")
        return urlsplit("//" + host).hostname in ("localhost", "127.0.0.1") and (origin is None or urlsplit(origin).netloc == host)

    def do_GET(self):
        if self.path == "/api/claude/config":
            return self._json(200, {
                "defaults": defaults(), "modes": MODES, "models": MODELS, "efforts": EFFORTS,
                "hermes_providers": {k: {"label": v[0], "model": v[1]} for k, v in HERMES_PROVIDERS.items()},
                "fallbacks": [short(r) for r in fallbacks()],
                "api_key_set": bool(os.getenv("ANTHROPIC_API_KEY")), "api_sdk": importlib.util.find_spec("anthropic") is not None,
                "cli_found": bool(shutil.which("claude")), "hermes_found": bool(shutil.which("hermes")),
            })
        name = Path(self.translate_path(self.path)).name
        if name.startswith(".") or name.endswith(".py"):
            return self.send_error(404)  # never serve .env or server code
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/claude":
            return self.send_error(404)
        if not self._from_this_page():
            return self._json(403, {"error": "requests must come from the office page on localhost"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except json.JSONDecodeError:
            return self._json(400, {"error": "invalid JSON"})
        d = defaults()
        get = lambda k: str(body.get(k) or d[k])
        mode, model, effort, provider = get("mode"), get("model"), get("effort"), get("provider")
        # An empty model field means the provider's default (OFFICE_HERMES_MODEL for the default provider).
        hermes_model = str(body.get("hermesModel") or (d["hermesModel"] if provider == d["provider"] else HERMES_PROVIDERS.get(provider, ("", ""))[1]))
        prompt = str(body.get("prompt") or "").strip()
        if (mode not in MODES or model not in MODELS or effort not in EFFORTS or not safe(provider) or not safe(hermes_model)
                or not prompt or prompt.startswith("-") or len(prompt) > 8000):
            return self._json(400, {"error": "need a prompt (max 8000 chars, not starting with '-') and a valid mode/model/effort/provider"})

        primary = ("hermes", provider, hermes_model) if mode == "hermes" else (mode, "", "")
        chain = [primary] + ([r for r in fallbacks() if r != primary] if body.get("fallback", True) else [])
        failed = []
        for route in chain:
            try:
                reply = run_route(route, prompt, model, effort)
                return self._json(200, {"reply": reply, "served_by": label(route, model, effort), "failed": failed})
            except Exception as exc:  # any backend failure moves on to the next fallback
                failed.append("{}: {}".format(label(route, model, effort), exc))
        return self._json(502, {"error": " | ".join(failed)})


def main() -> None:
    port = int(os.getenv("OFFICE_PORT", "8011"))
    d = defaults()
    print("Office: http://localhost:{}/  (default: {mode} · {model} · effort {effort})".format(port, **d))
    bad = [e for e in (os.getenv("OFFICE_FALLBACKS") or "").split(",") if e.strip() and not parse_route(e)]
    if bad:
        print("Ignoring invalid OFFICE_FALLBACKS entries: {}".format(", ".join(bad)))
    print("Fallbacks: {}".format(" -> ".join(label(r, d["model"], d["effort"]) for r in fallbacks()) or "off"))
    # Localhost only: this server can spend your plans and API keys.
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
