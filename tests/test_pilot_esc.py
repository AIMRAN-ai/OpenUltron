"""Esc twice stops Pilot, even when both taps fell between two looks at the key."""

from __future__ import annotations

import sys
import threading
import time
from types import SimpleNamespace as NS

import pytest

from ultron.server import pilot_mode as pm

HELD, TAPPED = 0x8000, 0x0001  # GetAsyncKeyState: down now, pressed since the last call


def stopped_by(monkeypatch, looks: list[int]) -> str:
    """What the watcher says after seeing these key states, one per look."""
    states = iter(looks)
    user32 = NS(GetAsyncKeyState=lambda _key: next(states, 0))
    monkeypatch.setattr(pm, "ctypes", NS(windll=NS(user32=user32)))
    stop = pm._Stop()
    time.sleep(0.025 * len(looks) + 0.4)
    stop.close()
    return stop.why


@pytest.mark.parametrize(
    "looks",
    [
        [0, 0, TAPPED, 0, TAPPED, 0],  # both taps fell between two looks
        [0, HELD | TAPPED, HELD, 0, HELD | TAPPED, HELD, 0],
        [0, TAPPED, HELD | TAPPED, 0],  # tapped, then down again at the next look
    ],
)
def test_two_presses_stop(monkeypatch, looks):
    assert "Esc twice" in stopped_by(monkeypatch, looks)


@pytest.mark.parametrize(
    "looks",
    [
        [TAPPED, 0, TAPPED, 0],  # the first press was before this run
        [0, HELD | TAPPED, HELD, HELD, HELD, 0],  # one long press
        [0, HELD | TAPPED, HELD | TAPPED, HELD | TAPPED, 0],  # the same, repeating
    ],
)
def test_one_press_does_not(monkeypatch, looks):
    assert stopped_by(monkeypatch, looks) == ""


def test_both_presses_while_ultron_was_too_busy_to_look(monkeypatch):
    """Both fall into one 0.4 s gap, and Windows reports them as one."""
    looks = iter([(0, 0), (0.4, TAPPED)])

    def look(_key):
        wait, state = next(looks, (0, 0))
        time.sleep(wait)
        return state

    monkeypatch.setattr(pm, "ctypes", NS(windll=NS(user32=NS(GetAsyncKeyState=look))))
    stop = pm._Stop()
    time.sleep(0.7)
    stop.close()
    assert "Esc twice" in stop.why


class _Keyboard:
    """Counts real input instead of sending it."""

    def __init__(self) -> None:
        self.sent = 0

    def SendInput(self, count, _events, _size):
        # Win32 returns the number of events accepted, zero on failure.
        self.sent += count
        return count

    def __getattr__(self, _name):  # keybd_event, mouse_event, ...
        def send(*_a):
            self.sent += 1

        return send


@pytest.mark.skipif(sys.platform != "win32", reason="real keys and mouse: Windows")
def test_esc_ends_a_long_typing(monkeypatch):
    from ultron.server import desktop_control as dc

    keys = _Keyboard()
    monkeypatch.setattr(dc, "_user32", keys)
    monkeypatch.setattr(dc, "HALT", lambda: keys.sent >= 6)  # a letter is 2 events
    dc.type_text("a long text\nover two lines")
    assert keys.sent == 6


@pytest.mark.skipif(sys.platform != "win32", reason="real keys and mouse: Windows")
def test_typing_outside_pilot_is_never_cut(monkeypatch):
    from ultron.server import desktop_control as dc

    keys = _Keyboard()
    monkeypatch.setattr(dc, "_user32", keys)
    dc.type_text("hello")
    assert keys.sent == 10


@pytest.mark.skipif(sys.platform != "win32", reason="real keys and mouse: Windows")
def test_no_click_or_key_after_esc(monkeypatch):
    from ultron.server import desktop_control as dc

    keys = _Keyboard()
    monkeypatch.setattr(dc, "_user32", keys)
    monkeypatch.setattr(dc, "GLIDE", True)
    monkeypatch.setattr(dc, "_glide", lambda _x, _y: None)
    monkeypatch.setattr(dc, "HALT", lambda: True)
    dc.click_at(5, 5)
    dc.press("enter")
    assert keys.sent == 0
    monkeypatch.setattr(dc, "HALT", lambda: False)
    dc.press("enter")
    assert keys.sent == 2


def test_a_slow_ai_does_not_hold_up_the_stop():
    def slow():
        yield "say hi\n"
        time.sleep(5)
        yield 'click "Buy"\n'

    stop, began, got = NS(why=""), time.time(), []
    for piece in pm._until_stopped(slow(), stop):
        got.append(piece)
        stop.why = "You pressed Esc twice, so I stopped."
    assert got == ["say hi\n"] and time.time() - began < 2


def test_esc_while_waiting_for_the_ai():
    def silent():
        time.sleep(5)
        yield 'click "Buy"\n'

    stop, began = NS(why=""), time.time()
    threading.Timer(0.3, setattr, (stop, "why", "You pressed Esc twice.")).start()
    assert list(pm._until_stopped(silent(), stop)) == []
    assert 0.2 < time.time() - began < 2


def test_ai_text_and_errors_pass_through():
    def broken():
        yield "a"
        raise ValueError("no brain")

    assert list(pm._until_stopped(iter(["a", "b"]), NS(why=""))) == ["a", "b"]
    got = pm._until_stopped(broken(), NS(why=""))
    assert next(got) == "a"
    with pytest.raises(ValueError, match="no brain"):
        next(got)


def test_an_unread_ai_answer_is_dropped():
    read = []

    def pieces():
        for i in range(50):
            read.append(i)
            yield str(i)
            time.sleep(0.02)

    got = pm._until_stopped(pieces(), NS(why=""))
    next(got)
    got.close()  # Pilot broke off to look at the screen again
    time.sleep(0.3)
    assert len(read) < 10


def test_f8_pauses_without_resuming_on_key_repeat(monkeypatch):
    task = pm._Flight("test")
    keys = NS(GetAsyncKeyState=lambda key: HELD if key == 0x77 else 0)
    monkeypatch.setattr(pm, "ctypes", NS(windll=NS(user32=keys)))
    monkeypatch.setattr(pm, "STATE", dict(pm.STATE))
    monkeypatch.setattr(pm, "_flight", task)
    stop = pm._Stop()
    monkeypatch.setattr(pm, "_current", stop)
    try:
        for _ in range(100):
            if task.paused:
                break
            time.sleep(0.01)
        assert task.paused and not stop.why
        pm.steer(task.id, "resume")
        time.sleep(0.08)
        assert not task.paused
    finally:
        stop.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows desktop module")
def test_guide_draws_only_on_a_unique_unchanged_control(monkeypatch):
    from contextlib import nullcontext

    from ultron.server import desktop_control as dc

    monkeypatch.setitem(
        sys.modules, "uiautomation", NS(UIAutomationInitializerInThread=nullcontext)
    )
    control = dc._El("One", "Button", 60, 50, False, 28, 24)
    win = NS(Name="Calculator", ClassName="Example", NativeWindowHandle=1)
    monkeypatch.setattr(dc, "_window", lambda _: win)
    monkeypatch.setattr(dc, "_front", lambda: 1)
    monkeypatch.setattr(dc, "_SHOWN", {1: [control]})
    monkeypatch.setattr(dc, "GLIDE", True)
    monkeypatch.setattr(dc, "HALT", lambda: False)
    monkeypatch.setattr(dc, "CURSOR", {})
    fresh = []
    monkeypatch.setattr(dc, "_snapshot", lambda *a, **kw: fresh)
    for items in (
        [control, control],
        [control._replace(x=61)],
        [control._replace(password=True)],
    ):
        fresh[:] = items
        dc.highlight("Calculator", "One")
        assert not dc.CURSOR
    fresh[:] = [control]
    dc.highlight("Calculator", "One")
    assert dc.CURSOR["target"] == (46, 38, 74, 62)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows desktop module")
def test_rejected_keyboard_input_stops_typing(monkeypatch):
    from ultron.server import desktop_control as dc

    attempts = []

    def reject(count, *_args):
        attempts.append(count)
        return 0

    monkeypatch.setattr(dc, "_user32", NS(SendInput=reject))
    with pytest.raises(RuntimeError, match="Windows rejected keyboard input"):
        dc.type_text("hello")
    assert attempts == [1]
