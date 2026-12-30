"""Windows native commands with simulated APIs, plus a real Windows fixture."""

import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ultron.server import pilot_mode, ultron_brain
from ultron.server import windows_native as native

TARGET = native.Target(123, 456, 789, "Notepad")


@pytest.mark.parametrize(
    ("text", "command"),
    [
        ("Snap File Explorer to the left", ("left", "explorer")),
        ("center this window", ("center", "")),
        ("maximize Notepad", ("maximize", "notepad")),
        ("open taskbar settings", ("settings", "taskbar")),
        ("Open Wi-Fi settings", ("settings", "network-wifi")),
        ("list running apps", ("tasks", "")),
        ("Windows status", ("status", "")),
        ("open taskbar settings and run a script", None),
        ("snap Notepad left; press enter", None),
        ("open ms-settings:privacy settings", None),
        ("maximize powershell", None),
    ],
)
def test_commands(text, command):
    assert native.parse(text) == command


def test_negative_monitor_coordinates_and_taskbar():
    work = (-1921, 40, 0, 1080)
    assert native.layout(work, "left") == (-1921, 40, 960, 1040)
    assert native.layout(work, "right") == (-961, 40, 961, 1040)
    assert native.layout(work, "center") == (-1681, 170, 1441, 780)


def test_dispatch_keeps_switch_and_action_log(monkeypatch):
    monkeypatch.setattr(ultron_brain, "desktop_control_enabled", lambda: True)
    monkeypatch.setattr(ultron_brain, "_modules", lambda: (native,))
    monkeypatch.setattr(ultron_brain, "_tools_off", lambda: set())
    log, launch = Mock(), Mock()
    monkeypatch.setattr(ultron_brain, "log_action", log)
    monkeypatch.setattr(os, "startfile", launch, raising=False)
    assert "Requested" in ultron_brain._instant("t", "Please open taskbar settings.")
    launch.assert_called_once_with("ms-settings:taskbar")
    assert log.call_args.args[1:3] == ("windows_native", {})
    monkeypatch.setattr(ultron_brain, "_tools_off", lambda: native.NAMES)
    assert "off" in ultron_brain._instant("t", "open taskbar settings")
    assert launch.call_count == 1


def test_user_intent_and_pilot_mutex(monkeypatch):
    monkeypatch.setattr(ultron_brain, "desktop_control_enabled", lambda: True)
    monkeypatch.setattr(native, "Desktop", lambda: pytest.fail("unexpected dispatch"))
    assert "single" in native.run("windows_native", {}, "try something else")
    assert "unavailable" in native.run("windows_native", {"hwnd": 12}, "center window")
    with pilot_mode._RUN:
        assert "busy" in native.run("windows_native", {}, "center window")
    monkeypatch.setattr(ultron_brain, "desktop_control_enabled", lambda: False)
    assert "unavailable" in native.run("windows_native", {}, "center window")


def test_ambiguous_matches_do_not_fall_back_to_foreground():
    desk = Mock()
    desk.windows.return_value = [(TARGET, "notepad")] * 2
    assert "one matching" in native.perform(desk, "left", "notepad")
    assert "notepad (2)" in native.perform(desk, "tasks", "")
    desk.front.assert_not_called()
    desk.apply.assert_not_called()


def fake_desktop():
    desk = object.__new__(native.Desktop)
    desk.gui = Mock()
    desk.con = SimpleNamespace(
        SW_MAXIMIZE=3,
        SW_MINIMIZE=6,
        SW_SHOWNORMAL=1,
        SWP_NOACTIVATE=16,
        SWP_NOZORDER=4,
        GW_OWNER=4,
        GWL_EXSTYLE=-20,
        WS_EX_TOOLWINDOW=128,
    )
    desk.gui.IsIconic.return_value = False
    desk.gui.GetWindowPlacement.return_value = (0, 1)
    desk.gui.GetWindow.return_value = 0
    desk.gui.GetWindowLong.return_value = 0
    desk.gui.GetClassName.return_value = "Notepad"
    desk.gui.GetWindowText.return_value = "notes"
    desk.process = Mock()
    desk.process.GetWindowThreadProcessId.return_value = (789, 456)
    desk.work = lambda _: (0, 0, 1200, 900)
    return desk


def test_recheck_after_restore_blocks_reused_handle():
    desk = fake_desktop()
    desk.gui.IsIconic.return_value = True
    desk.process.GetWindowThreadProcessId.side_effect = [(789, 456), (789, 123)]
    assert not desk.apply(TARGET, "left")
    desk.gui.SetWindowPos.assert_not_called()


def test_settings_and_credential_windows_are_not_exposed():
    desk = fake_desktop()
    desk.gui.GetWindowText.return_value = "Password - Browser"
    assert desk.identify(123) is None
    desk.gui.GetWindowText.return_value = "Taskbar"
    desk.gui.GetClassName.return_value = "Shell_TrayWnd"
    assert desk.identify(123) is None


def test_position_must_match_after_change(monkeypatch):
    desk = fake_desktop()
    monkeypatch.setattr(native.time, "sleep", lambda _: None)
    desk.gui.GetWindowRect.return_value = (0, 0, 400, 600)
    assert not desk.apply(TARGET, "right")
    desk.gui.SetWindowPos.assert_called_once_with(123, 0, 600, 0, 600, 900, 20)
    desk.gui.GetWindowRect.return_value = (600, 0, 1200, 900)
    assert desk.apply(TARGET, "right")


def test_test_mode_skips_setup(monkeypatch):
    from ultron import launcher

    monkeypatch.setattr(native, "self_test", lambda: (True, "OK"))
    assert launcher.main(["--test-windows"]) == 0
    monkeypatch.setattr(native, "self_test", lambda: (False, "Failed"))
    assert launcher.main(["--test-windows"]) == 1


@pytest.mark.skipif(sys.platform != "win32", reason="requires a Windows desktop")
def test_real_win32_window():
    pytest.importorskip("win32gui")
    passed, message = native.self_test()
    assert passed, message
