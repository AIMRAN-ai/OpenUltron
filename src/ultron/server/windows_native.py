"""Explicit, local Windows commands. No model-generated paths, handles or URIs."""

from __future__ import annotations

import os
import re
import sys
import time
from collections import Counter
from typing import Any, NamedTuple

import psutil

from ultron.server.private_input import FIELD, HANDOFF, sensitive

NAMES = {"windows_native"}
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "windows_native",
            "description": (
                "Run the user's exact Windows window, task or settings command. "
                "No inferred commands or extra parameters."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    }
]

_PAGES = {
    "taskbar": "taskbar",
    "multitasking": "multitasking",
    "display": "display",
    "sound": "sound",
    "bluetooth": "bluetooth",
    "wi-fi": "network-wifi",
    "wifi": "network-wifi",
    "notifications": "notifications",
    "startup apps": "startupapps",
    "power": "powersleep",
    "storage": "storagesense",
    "windows update": "windowsupdate",
}
_APPS = {
    "notepad": "notepad",
    "calculator": "calculatorapp",
    "file explorer": "explorer",
    "task manager": "taskmgr",
    "edge": "msedge",
    "chrome": "chrome",
    "firefox": "firefox",
    "vs code": "code",
    "paint": "mspaint",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
}
_TARGET = r"(?:(?:the |this |current |active )?window|" + "|".join(_APPS) + ")"


def parse(text: str) -> tuple[str, str] | None:
    text = " ".join(text.casefold().split()).rstrip(".!?")
    if text in {"list windows", "list running apps", "show running apps"}:
        return "tasks", ""
    if text in {"windows status", "check windows status", "windows diagnostics"}:
        return "status", ""
    page = re.fullmatch(r"(?:open|show) (?:the )?([a-z -]+) settings", text)
    if page and page[1] in _PAGES:
        return "settings", _PAGES[page[1]]
    match = re.fullmatch(rf"(minimize|maximize|restore|center) ({_TARGET})", text)
    snap = re.fullmatch(rf"snap ({_TARGET}) (?:to (?:the )?)?(left|right)", text)
    if snap:
        action, target = snap[2], snap[1]
    elif match:
        action, target = match.groups()
    else:
        return None
    return action, _APPS.get(target, "")


def layout(work: tuple[int, int, int, int], action: str) -> tuple[int, int, int, int]:
    """Return x, y, width, height in the target monitor's usable coordinates."""
    left, top, right, bottom = work
    width, height = right - left, bottom - top
    if width < 2 or height < 2:
        raise ValueError("No usable desktop")
    if action == "left":
        return left, top, width // 2, height
    if action == "right":
        return left + width // 2, top, width - width // 2, height
    if action == "center":
        x, y = width // 8, height // 8
        return left + x, top + y, width - 2 * x, height - 2 * y
    raise ValueError("Unsupported layout")


class Target(NamedTuple):
    hwnd: int
    pid: int
    thread: int
    kind: str


class Desktop:
    def __init__(self) -> None:
        import pywintypes
        import win32api
        import win32con
        import win32gui
        import win32process

        self.api, self.gui, self.con = win32api, win32gui, win32con
        self.process = win32process
        self.error = pywintypes.error

    def identify(self, hwnd: int) -> Target | None:
        g, c = self.gui, self.con
        if (
            not hwnd
            or not g.IsWindow(hwnd)
            or not g.IsWindowVisible(hwnd)
            or not g.IsWindowEnabled(hwnd)
        ):
            return None
        if (
            g.GetWindow(hwnd, c.GW_OWNER)
            or g.GetWindowLong(hwnd, c.GWL_EXSTYLE) & c.WS_EX_TOOLWINDOW
        ):
            return None
        kind = g.GetClassName(hwnd)
        title = g.GetWindowText(hwnd)
        if not title or title == "Ultron" or FIELD.search(title) or sensitive(title):
            return None
        if kind in {
            "Shell_TrayWnd",
            "Shell_SecondaryTrayWnd",
            "Progman",
            "WorkerW",
            "ConsoleWindowClass",
            "CASCADIA_HOSTING_WINDOW_CLASS",
            "Credential Dialog Xaml Host",
            "#32770",
        }:
            return None
        thread, pid = self.process.GetWindowThreadProcessId(hwnd)
        return Target(hwnd, pid, thread, kind)

    def windows(self) -> list[tuple[Target, str]]:
        handles: list[int] = []
        self.gui.EnumWindows(lambda hwnd, _: handles.append(hwnd) or True, None)
        found = []
        for hwnd in handles:
            try:
                target = self.identify(hwnd)
                if target and target.pid != os.getpid():
                    exe = (
                        psutil.Process(target.pid)
                        .name()
                        .casefold()
                        .removesuffix(".exe")
                    )
                    if exe in _APPS.values():
                        found.append((target, exe))
            except (self.error, psutil.Error):
                continue  # exited or inaccessible
        return found

    def front(self) -> Target | None:
        from ultron.server.desktop_control import _front

        target = self.identify(_front())
        return target if target and target.pid != os.getpid() else None

    def work(self, hwnd: int) -> tuple[int, int, int, int]:
        monitor = self.api.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        return self.api.GetMonitorInfo(monitor)["Work"]

    def status(self) -> str:
        battery = psutil.sensors_battery()
        power = f" Battery {battery.percent:.0f}%." if battery else ""
        return (
            f"Windows build {sys.getwindowsversion().build}. "
            f"{len(self.api.EnumDisplayMonitors())} displays. "
            f"Memory {psutil.virtual_memory().percent:.0f}% used.{power}"
        )

    def apply(self, target: Target, action: str) -> bool:
        g, c, hwnd = self.gui, self.con, target.hwnd
        if self.identify(hwnd) != target:
            return False
        modes = {
            "minimize": c.SW_MINIMIZE,
            "maximize": c.SW_MAXIMIZE,
            "restore": c.SW_SHOWNORMAL,
        }
        bounds = None
        if action in modes:
            g.ShowWindow(hwnd, modes[action])
        else:
            bounds = layout(self.work(hwnd), action)
            if g.IsIconic(hwnd) or g.GetWindowPlacement(hwnd)[1] == c.SW_MAXIMIZE:
                g.ShowWindow(hwnd, c.SW_SHOWNORMAL)
            if self.identify(hwnd) != target:
                return False
            g.SetWindowPos(hwnd, 0, *bounds, c.SWP_NOACTIVATE | c.SWP_NOZORDER)
        for _ in range(12):
            if self.identify(hwnd) != target:
                return False
            if bounds:
                x, y, width, height = bounds
                if g.GetWindowRect(hwnd) == (x, y, x + width, y + height):
                    return True
            elif action == "minimize":
                if g.IsIconic(hwnd):
                    return True
            elif not g.IsIconic(hwnd):
                maximized = g.GetWindowPlacement(hwnd)[1] == c.SW_MAXIMIZE
                if maximized == (action == "maximize"):
                    return True
            time.sleep(0.025)
        return False


def perform(desktop: Desktop, action: str, app: str) -> str:
    if action == "status":
        return desktop.status()
    if action == "tasks":
        counts = Counter(exe for _, exe in desktop.windows())
        names = [
            f"{name} ({counts[exe]})" for name, exe in _APPS.items() if counts[exe]
        ]
        return "Recognized windows: " + (", ".join(names) or "none") + "."
    if app:
        matches = [t for t, exe in desktop.windows() if exe == app]
        if len(matches) != 1:
            return "I need one matching window. Select it first and say 'this window'."
        target = matches[0]
    else:
        target = desktop.front()
        if target is None:
            return "No eligible active window. Select a regular app window first."
    if not desktop.apply(target, action):
        return "Windows didn't confirm the requested change. Please check the window."
    return {
        "left": "Window placed on the left.",
        "right": "Window placed on the right.",
        "center": "Window centered.",
        "minimize": "Window minimized.",
        "maximize": "Window maximized.",
        "restore": "Window restored.",
    }[action]


def run(name: str, args: dict[str, Any], said: str) -> str:
    from ultron.server import pilot_mode, ultron_brain

    if name not in NAMES or args or not ultron_brain.desktop_control_enabled():
        return "Windows control unavailable."
    if sensitive(said):
        return HANDOFF
    command = parse(ultron_brain._FILLER.sub("", said.strip()))
    if command is None:
        return "Please specify a single Windows command."
    if not pilot_mode._RUN.acquire(blocking=False):
        return "Pilot is busy. Stop it before controlling another window."
    try:
        action, app = command
        if action == "settings":
            os.startfile("ms-settings:" + app)  # noqa: S606 - fixed Settings pages
            return "Requested the Windows Settings page."
        return perform(Desktop(), action, app)
    finally:
        pilot_mode._RUN.release()


def self_test() -> tuple[bool, str]:
    """Exercise a disposable top-level window without accessing any user app."""
    if sys.platform != "win32":
        return False, "This test needs an interactive Windows desktop."
    try:
        desk = Desktop()
        g, c = desk.gui, desk.con
        hwnd = g.CreateWindowEx(
            0,
            "STATIC",
            "OpenUltron window test",
            c.WS_OVERLAPPEDWINDOW,
            20,
            20,
            480,
            320,
            0,
            0,
            desk.api.GetModuleHandle(None),
            None,
        )
        try:
            g.ShowWindow(hwnd, c.SW_SHOWNOACTIVATE)
            target = desk.identify(hwnd)
            if target is None or target.pid != os.getpid():
                return False, "Unable to identify the test window."
            for action in (
                "left",
                "right",
                "center",
                "maximize",
                "restore",
                "minimize",
                "restore",
            ):
                if not desk.apply(target, action):
                    return False, f"Window test failed at {action}."
            return True, "Window placement and state checks passed. " + desk.status()
        finally:
            g.DestroyWindow(hwnd)
    except ImportError:
        return False, "Install the ultron-desktop extra with pywin32 first."
    except Exception as exc:
        return False, f"Native window test failed ({type(exc).__name__})."
