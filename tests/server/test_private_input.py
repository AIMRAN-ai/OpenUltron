"""Privacy regressions. Fixtures contain synthetic data only."""

import sys
from types import SimpleNamespace as NS

import pytest

from ultron import first_run, keyfile
from ultron.server import browser_control, pilot_mode, screen_text
from ultron.server import ultron_brain as brain
from ultron.server.private_input import HANDOFF, clipboard_shortcut, sensitive


@pytest.mark.parametrize(
    "text",
    [
        "My password is temporary123",
        "PIN 3456",
        "CVV: 678",
        "OTP 123456",
        "API_KEY=example-value",
        "4111-1111-1111-1111",
        "postgres://alice:example@localhost",
        "recovery phrase: words go here",
        "sk-" + "z" * 24,
    ],
)
def test_private_turn_stops_before_model_and_tools(monkeypatch, text):
    monkeypatch.setattr(brain, "_instant", lambda *a: pytest.fail("called a tool"))
    monkeypatch.setattr(brain, "_chat_stream", lambda *a: pytest.fail("called a model"))
    monkeypatch.setattr(brain, "_DRAFTS", {"private": {"action": "keys"}})
    assert brain.reply("private", [{"role": "user", "content": text}]) == (
        HANDOFF,
        False,
    )


def test_private_input_never_reaches_camera_or_tool_log(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ultron.server import vision_mode

    monkeypatch.setattr(brain, "_check", lambda *a, **kw: None)
    monkeypatch.setattr(vision_mode, "look", lambda *a: pytest.fail("vision called"))
    monkeypatch.setattr(brain, "log_action", lambda *a: pytest.fail("tool log written"))
    app = FastAPI()
    app.include_router(brain.ultron_router)
    secret = "card number 4111 1111 1111 1111"
    response = TestClient(app).post(
        "/v1/ultron/reply/stream",
        json={"image": "unused", "messages": [{"role": "user", "content": secret}]},
    )
    assert response.text == HANDOFF
    assert brain._run_tool("test", "desktop_type", {"text": secret}) == HANDOFF


def test_history_skips_sensitive_entries(monkeypatch, tmp_path):
    monkeypatch.setattr(brain, "_check", lambda *a, **kw: None)
    monkeypatch.setattr(brain, "_history_file", lambda: tmp_path / "history")
    brain.ultron_history_add(
        None,
        {
            "entries": [
                {"role": "user", "id": "a", "text": "my password is private"},
                {"role": "user", "id": "b", "text": "open calculator"},
            ]
        },
    )
    assert [e["id"] for e in brain._history_tail(10)] == ["b"]


def test_form_check_includes_payment_frames():
    def frame(count):
        return NS(locator=lambda selector: NS(count=lambda: count))

    assert browser_control._private_form(NS(frames=[frame(0), frame(1)]))
    assert not browser_control._private_form(NS(frames=[frame(0)]))


def test_ordinary_actions_and_clipboard_aliases():
    assert not sensitive("add 42 and 21")
    assert not sensitive("how do I reset my password?")
    assert not clipboard_shortcut("ctrl+c")
    for combo in ("Control+V", "V + Ctrl + Shift", "win+v", "insert+shift"):
        assert clipboard_shortcut(combo)


def test_completion_needs_whole_numbers():
    assert not pilot_mode._seen("Result 42", "Display 1420")
    assert not pilot_mode._seen("Result 42", "Display 42.75")
    assert pilot_mode._seen("1,240", "Display 1240")


def test_windows_settings_migrate_and_remain_sealed(monkeypatch, tmp_path):
    path = tmp_path / "cloud-keys.env"
    path.write_text("NVIDIA_API_KEY=sample-private-key\n", encoding="utf-8")
    # Opaque handle models Windows protection, not a replacement cipher.
    vault = {}

    def seal(data, desc, entropy, reserved, prompt, flags):
        assert flags == 1
        handle = str(len(vault)).encode()
        vault[handle] = data
        return handle

    def unseal(data, entropy, reserved, prompt, flags):
        return "", vault[data]

    monkeypatch.setattr(keyfile, "_WINDOWS", True)
    monkeypatch.setitem(
        sys.modules, "win32crypt", NS(CryptProtectData=seal, CryptUnprotectData=unseal)
    )
    keyfile.protect(path)
    assert b"sample-private-key" not in path.read_bytes()
    values = first_run.read_keys(path)
    assert values["NVIDIA_API_KEY"] == "sample-private-key"
    first_run.write_keys(values, path)
    assert b"sample-private-key" not in path.read_bytes()
    assert first_run.read_keys(path)["NVIDIA_API_KEY"] == "sample-private-key"
    vault.clear()
    with pytest.raises(RuntimeError, match="protected settings"):
        first_run.read_keys(path)


def test_failed_protection_retains_original(monkeypatch, tmp_path):
    path = tmp_path / "cloud-keys.env"
    path.write_bytes(b"original")
    monkeypatch.setattr(keyfile, "_WINDOWS", True)
    monkeypatch.setattr(keyfile, "_dpapi", lambda *a, **kw: b"mismatch")
    with pytest.raises(RuntimeError, match="verification"):
        keyfile.write_text(path, "secret")
    assert path.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [path]
    path.write_bytes(b"# OpenUltron DPAPI v1\n!")
    with pytest.raises(RuntimeError, match="Damaged"):
        keyfile.read_text(path)


@pytest.mark.skipif(sys.platform != "win32", reason="Requires Windows DPAPI")
def test_real_dpapi(tmp_path):
    pytest.importorskip("win32crypt")
    path = tmp_path / "cloud-keys.env"
    keyfile.write_text(path, "EXAMPLE=test-private-value")
    assert b"test-private-value" not in path.read_bytes()
    assert keyfile.read_text(path) == "EXAMPLE=test-private-value"


def test_windows_ocr_uses_stdin(monkeypatch):
    image = pytest.importorskip("PIL.Image")

    def run(cmd, **kwargs):
        assert ".png" not in str(cmd)
        assert kwargs["input"].startswith(b"\x89PNG")
        return NS(returncode=0, stdout=b'[["Hi",20,20,10,10]]\n')

    monkeypatch.setattr(screen_text.subprocess, "run", run)
    assert screen_text.ocr(image.new("RGB", (50, 50))) == [[["Hi", 10, 10, 5, 5]]]
