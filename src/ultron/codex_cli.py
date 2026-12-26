"""Keyless desktop chat. Authentication and renewal belong to the Codex CLI."""

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

INSTALL = "Install with npm install -g @openai/codex, then reopen Ultron."
LOGIN = "Run codex login and choose Sign in with ChatGPT."


def selected() -> bool:
    return os.getenv("ULTRON_PROVIDER", "").strip().lower() == "codex"


def _run(
    *args: str, interactive: bool = False, **kwargs: Any
) -> subprocess.CompletedProcess:
    exe = shutil.which("codex")
    if not exe:
        raise RuntimeError(INSTALL)
    # The desktop process also holds email passwords and other provider keys.
    allowed = {
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "APPDATA",
        "LOCALAPPDATA",
        "USERPROFILE",
        "HOME",
        "HOMEDRIVE",
        "HOMEPATH",
        "TEMP",
        "TMP",
        "TMPDIR",
        "PROGRAMFILES",
        "PROGRAMDATA",
        "USERNAME",
        "LANG",
        "LC_ALL",
        "CODEX_HOME",
        "BROWSER",
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "XDG_RUNTIME_DIR",
        "DBUS_SESSION_BUS_ADDRESS",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "SSL_CERT_FILE",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    try:
        return subprocess.run(
            [exe, *args],
            env=env,
            capture_output=not interactive,
            encoding="utf-8",
            errors="replace",
            creationflags=0
            if interactive
            else getattr(subprocess, "CREATE_NO_WINDOW", 0),
            **kwargs,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(
            "Codex could not finish. Check codex login status and your connection."
        ) from exc


def status() -> str:
    """Empty when authenticated. Never relay CLI output containing account details."""
    try:
        result = _run("login", "status", timeout=5)
    except RuntimeError as exc:
        return str(exc)
    if result.returncode == 0 and "chatgpt" in (result.stdout + result.stderr).lower():
        return ""
    return LOGIN


_STATUS_LOCK = threading.Lock()
_status_until = 0.0
_connected = False


def connected() -> bool:
    """Coalesce dashboard probes only. Login and actual turns always use the CLI."""
    global _status_until, _connected
    with _STATUS_LOCK:
        if time.monotonic() >= _status_until:
            _connected = not status()
            _status_until = time.monotonic() + 5
        return _connected


def connect() -> None:
    error = status()
    if error == LOGIN:
        _run("login", interactive=True, timeout=300)
        error = status()
    global _status_until
    with _STATUS_LOCK:
        _status_until = 0.0
    if error:
        raise RuntimeError(error)


def answer(messages: list[dict[str, Any]]) -> dict[str, str]:
    """Run a single text turn in an empty directory with no shell or project tools."""
    prompt = (
        "Answer the last user message in this conversation. Reply in text. "
        "Do not invoke tools or claim to have performed actions.\n"
        + json.dumps(messages, ensure_ascii=False)
    )
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "answer.txt"
        result = _run(
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--disable",
            "shell_tool",
            "--disable",
            "unified_exec",
            "-c",
            'forced_login_method="chatgpt"',
            "-c",
            'web_search="disabled"',
            "-c",
            'model_reasoning_effort="low"',
            "--output-last-message",
            str(output),
            "-",
            cwd=folder,
            input=prompt,
            timeout=90,
        )
        if result.returncode or not output.is_file():
            raise RuntimeError(
                "Codex did not answer. Check your CLI version, login and usage limits."
            )
        text = output.read_text(encoding="utf-8").strip()
        if not text:
            raise RuntimeError("Codex returned an empty reply.")
        return {"role": "assistant", "content": text}
