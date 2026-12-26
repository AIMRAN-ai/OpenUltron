"""Desktop Codex integration, with no real account or network access."""

import subprocess
from pathlib import Path

import pytest

from ultron import codex_cli, first_run, launcher
from ultron.server import ultron_brain as brain


def test_sign_in_then_verify(monkeypatch):
    calls = []

    def run(*args, **kwargs):
        calls.append(args)
        if len(calls) == 1:
            return subprocess.CompletedProcess(
                args, 0, "", "Logged in using an API key"
            )
        return subprocess.CompletedProcess(args, 0, "", "Logged in using ChatGPT")

    monkeypatch.setattr(codex_cli, "_run", run)
    codex_cli.connect()
    assert calls == [("login", "status"), ("login",), ("login", "status")]


def test_failed_setup_preserves_settings(monkeypatch, tmp_path):
    path = tmp_path / "keys.env"
    monkeypatch.setattr(first_run, "keys_file", lambda: path)
    path.write_text("ULTRON_PROVIDER=custom")
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _: None)
    assert launcher.main(["--codex", "--no-start"]) == 1
    assert path.read_text() == "ULTRON_PROVIDER=custom"


def test_chat_uses_stdin_and_final_message(monkeypatch):
    monkeypatch.setenv("ULTRON_PROVIDER", "codex")
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _: "codex.exe")

    def run(cmd, **kwargs):
        assert "hello" in kwargs["input"] and "hello" not in str(cmd)
        assert "OPENAI_API_KEY" not in kwargs["env"]
        assert "--ephemeral" in cmd and "read-only" in cmd
        Path(cmd[cmd.index("--output-last-message") + 1]).write_text("Hi!")
        return subprocess.CompletedProcess(cmd, 0, "progress", "")

    monkeypatch.setattr(subprocess, "run", run)
    messages = [{"role": "user", "content": "hello"}]
    assert brain._chat(messages, False)["content"] == "Hi!"
    stream = brain._chat_stream(messages)
    assert next(stream) == "Hi!"
    with pytest.raises(StopIteration) as end:
        next(stream)
    assert end.value.value["content"] == "Hi!"


def test_reopen_skips_checks(monkeypatch):
    monkeypatch.setattr(first_run, "ensure", lambda **kwargs: None)
    monkeypatch.setattr(launcher, "desktop_processes", lambda: [12])
    monkeypatch.setattr(launcher, "server_up", lambda: True)
    monkeypatch.setattr(
        launcher, "check_local", lambda _: pytest.fail("unexpected probe")
    )
    opened = []
    monkeypatch.setattr(launcher, "start_app", lambda: opened.append(True))
    assert launcher.main([]) == 0
    assert opened == [True]


def test_dashboard_shares_status_and_refreshes(monkeypatch):
    from tests.clock_fakes import own_clock

    now = [10.0]
    own_clock(monkeypatch, codex_cli, monotonic=lambda: now[0])
    monkeypatch.setattr(codex_cli, "_status_until", 0)
    monkeypatch.setattr(codex_cli, "_connected", False)
    checks = iter(["", codex_cli.LOGIN])
    monkeypatch.setattr(codex_cli, "status", lambda: next(checks))
    assert codex_cli.connected()
    assert codex_cli.connected()
    now[0] += 6
    assert not codex_cli.connected()
