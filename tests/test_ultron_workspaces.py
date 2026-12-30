import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock

import pytest

from ultron import codex_cli, first_run, pilot_pill, windows_sandbox
from ultron.server import pilot_mode, ultron_brain
from ultron.server import windows_native as windows


def test_sandbox_has_one_read_only_mapping_and_no_profile(tmp_path):
    share = tmp_path / "A & B"
    share.mkdir()
    (share / windows_sandbox.SETUP).touch()
    (tmp_path / "cloud-keys.env").write_text("private")
    root = ET.fromstring(windows_sandbox.configuration(share))
    assert len(root.findall("MappedFolders/MappedFolder")) == 1
    assert root.findtext(".//HostFolder") == str(share)
    assert root.findtext(".//ReadOnly") == "true"
    assert root.findtext(".//Command") == r"C:\UltronSetup\OpenUltron.exe --guest"
    for item in (
        "ClipboardRedirection",
        "VideoInput",
        "AudioInput",
        "PrinterRedirection",
    ):
        assert root.findtext(item) == "Disable"
    (share / "notes.txt").touch()
    with pytest.raises(ValueError):
        windows_sandbox.configuration(share)


def test_sandbox_wont_map_link_or_relative_folder(tmp_path):
    with pytest.raises(ValueError):
        windows_sandbox.configuration(Path("."))
    if sys.platform != "win32":
        original = tmp_path / "source"
        original.touch()
        (tmp_path / windows_sandbox.SETUP).symlink_to(original)
        with pytest.raises(ValueError):
            windows_sandbox.configuration(tmp_path)


def test_codex_catalog_filters_unknown_entries(monkeypatch):
    rows = [
        {"slug": "test-a", "visibility": "list"},
        {"slug": "test-b", "visibility": "hide"},
        {"slug": "test&more", "visibility": "list"},
    ]
    monkeypatch.setattr(
        codex_cli,
        "_run",
        lambda *a, **k: subprocess.CompletedProcess(
            a, 0, json.dumps({"models": rows}), ""
        ),
    )
    assert codex_cli.models() == ["test-a"]


def test_codex_planning_needs_separate_opt_in(monkeypatch):
    monkeypatch.setenv("ULTRON_PROVIDER", "codex")
    monkeypatch.setenv("ULTRON_CODEX_MODEL", "test-a")
    monkeypatch.delenv("ULTRON_CODEX_PILOT", raising=False)

    def fake(*args, **kwargs):
        assert args[args.index("--model") + 1] == "test-a"
        assert "read-only" in args and "shell_tool" in args
        assert "Do not execute" in kwargs["input"]
        Path(args[args.index("--output-last-message") + 1]).write_text('done "ok"')
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(codex_cli, "_run", fake)
    with pytest.raises(RuntimeError, match="disabled"):
        codex_cli.answer([], planning=True)
    monkeypatch.setenv("ULTRON_CODEX_PILOT", "1")
    assert list(pilot_mode._stream([])) == ['done "ok"']
    monkeypatch.setenv("ULTRON_CODEX_MODEL", "bad & command")
    with pytest.raises(RuntimeError, match="Invalid"):
        codex_cli.answer([])


def test_chat_does_not_prefetch_or_execute_text(monkeypatch):
    monkeypatch.setenv("ULTRON_PROVIDER", "codex")
    monkeypatch.setattr(ultron_brain, "_instant", lambda *_: None)
    monkeypatch.setattr(pilot_mode, "active", lambda: False)
    monkeypatch.setattr(ultron_brain, "_prefetch", lambda *_: pytest.fail("prefetched"))
    monkeypatch.setattr(ultron_brain, "_run_tool", lambda *_: pytest.fail("tool"))
    reply = 'desktop_click {"name":"Send"}'
    monkeypatch.setattr(codex_cli, "answer", lambda *_: {"content": reply})
    assert list(
        ultron_brain.reply_events("test", [{"role": "user", "content": "example"}])
    ) == [reply]


def test_provider_catalog_only_shows_filtered_ids(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "data": [
                    {"id": "test/model:free"},
                    {"id": "test/paid"},
                    {"id": "bad\ncommand"},
                ]
            }

    def get(url, **kw):
        assert url == "https://example.com/v1/models"
        assert kw["follow_redirects"] is False
        return Response()

    monkeypatch.setattr(first_run.httpx, "get", get)
    answers = iter(["?free", "1"])
    printed = []
    model = first_run._model_choice(
        lambda _: next(answers),
        printed.append,
        "Model",
        "",
        lambda: first_run._catalog("https://example.com/v1", "private"),
    )
    assert model == "test/model:free"
    assert all("private" not in s and "paid" not in s for s in printed)


def test_choice_clears_previous_model_and_pilot_permission(monkeypatch):
    values = {
        "ULTRON_PROVIDER": "codex",
        "ULTRON_CODEX_PILOT": "1",
        "ULTRON_BRAIN_MODEL": "old",
    }
    monkeypatch.setattr(first_run, "_pick", lambda *_: first_run.Choice("Groq", "groq"))
    first_run._ai(lambda _: "", lambda _: "", lambda _: None, values)
    assert values["ULTRON_BRAIN_MODEL"] == ""
    assert "ULTRON_CODEX_PILOT" not in values


def test_toolbar_animation_and_theme():
    a = pilot_pill.render("listening", 0, 0, 0, 1)
    b = pilot_pill.render("listening", 0, 0, 7, 1)
    assert a.crop((0, 0, 44, 44)).tobytes() != b.crop((0, 0, 44, 44)).tobytes()
    assert pilot_pill.mood("paused") == "halt"
    assert a.getpixel((0, 0)) == pilot_pill.KEY


def test_pair_waits_for_new_window_and_launches_once(monkeypatch):
    left = windows.Target(1, 2, 3, "A")
    right = windows.Target(4, 5, 6, "B")
    desk = Mock()
    desk.windows.side_effect = [
        [(left, "notepad")],
        [(left, "notepad")],
        [(left, "notepad"), (right, "calculatorapp")],
    ]
    request = "open notepad and calculator side by side"
    assert windows.parse(request) == ("open_pair", "notepad|calculator")
    launch = Mock(return_value="Opened calculator.")
    monkeypatch.setattr(ultron_brain, "_run_tool", launch)
    monkeypatch.setattr(windows.time, "sleep", lambda _: None)
    pair = Mock(return_value=True)
    monkeypatch.setattr(windows, "_pair", pair)
    assert "Verified" in windows.arrange(desk, "notepad|calculator", True, request)
    pair.assert_called_once_with(desk, left, right)
    launch.assert_called_once()


def test_pair_failure_rolls_back_only_unchanged_identities():
    desk = Mock()
    left = windows.Target(1, 2, 3, "A")
    right = windows.Target(4, 5, 6, "B")
    desk.identify.side_effect = [left, right, None, left]
    desk.gui.GetWindowPlacement.side_effect = ["before-a", "before-b"]
    desk.apply.side_effect = [True, False]
    assert not windows._pair(desk, left, right)
    desk.gui.SetWindowPlacement.assert_called_once_with(1, "before-a")
