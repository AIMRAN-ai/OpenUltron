# Native Windows controls

Use the desktop HUD or speak one command at a time. The local command parser runs before Pilot planning. Speech transcription may use your configured provider. Windows desktop control must be enabled. The Windows installer includes pywin32 through the ultron-desktop extra.

| Try saying | Behavior |
| --- | --- |
| Open Notepad and Paint side by side | Reuse or open both apps, place them on the first app’s monitor and verify both rectangles. |
| Arrange Notepad and Paint side by side | Require both apps to be open. If either move fails, Ultron tries to restore the previous placements of windows it can still identify. |
| Snap Notepad left | Place the window on the left half of its current monitor. |
| Snap File Explorer to the right | Use the right half of the work area, excluding reserved taskbar space. |
| Center this window | Resize to roughly three quarters of the monitor's usable width and height. |
| Maximize Edge, minimize Chrome, or restore Notepad | Say one of these commands. Ultron checks the resulting window state. |
| List running apps | Count recognized eligible windows by app, including minimized windows. No document titles are reported. |
| Windows status | Report the OS build, monitor count, memory usage and battery percentage where available. |
| Open Task Manager | Use the existing app launcher. |
| Open taskbar settings | Request the built-in Windows Settings page. Changes are left to you. |

Supported names are Notepad, Calculator, File Explorer, Task Manager, Edge, Chrome, Firefox, VS Code, Paint, Word, Excel and PowerPoint. The active window can also be addressed as “this window”. If the HUD is in front, Ultron uses the existing desktop foreground selector. Multiple eligible windows for a named app require you to select one. Apps with host processes, custom frames or minimum sizes may not match or resize as requested. Placement uses Win32 rectangles and does not create Windows Snap Groups.

Settings shortcuts cover taskbar, multitasking, display, sound, Bluetooth, Wi-Fi, notifications, startup apps, power, storage and Windows Update. A successful launch request cannot guarantee that a specific page exists on every build.

## Test without moving your own windows

From PowerShell in the installed app folder, run

```powershell
& ".\Start Ultron.cmd" --test-windows
```

The test creates two temporary Win32 windows, checks both halves of the monitor, centering, maximize, restore and minimize, and verifies the paired layout. It destroys both windows on exit. It may briefly take focus. It skips provider setup and does not start the assistant. A successful test prints a status summary and exits with code 0. A failure exits with code 1. Use an unlocked interactive Windows session. From a checkout with dependencies installed, run `python -m ultron.launcher --test-windows` or `python -m pytest tests/test_windows_native.py`.

For a manual Windows 11 check, open an empty Notepad window on a second monitor, try both sides and confirm the taskbar stays clear. Open a second Notepad window and verify the named command refuses an ambiguous match. Check taskbar settings, then turn off the windows_native tool and verify commands are declined.

## Boundaries

Native actions accept only the recognized full user request. Arbitrary executable paths, shell commands, URLs, process IDs and window handles are not inputs. The tool uses the existing action log, disable switches and Pilot lock. It rechecks handle, process, thread and class before positioning. These checks reduce stale-target errors but cannot eliminate races. It skips recognized private windows, terminals, owned dialogs and shell surfaces. Keep passwords, payments and credentials in trusted apps and stop automation before private entry. There is no privilege elevation, UAC interaction or secure desktop access.

## Design references

- [PowerToys FancyZones](https://github.com/microsoft/PowerToys/blob/main/src/modules/fancyzones/FancyZonesLib/WorkArea.cpp) informed monitor-relative placement.
- [pywinauto](https://github.com/pywinauto/pywinauto/blob/master/pywinauto/controls/hwndwrapper.py) and [pywin32](https://github.com/mhammond/pywin32) show handle-based operations. OpenUltron uses the existing pywin32 dependency.
- [NOCA Windows UI Automation](https://github.com/NVIDIA/NOCA/blob/main/controllers/computer_controller/docs/windows-uia-semantic-provider.md) informed target rechecks.
- [WinAppDriver](https://github.com/microsoft/WinAppDriver) provides a reference for UI testing. The built-in smoke test uses a disposable local window without an additional automation server.
- [Microsoft Settings URI reference](https://learn.microsoft.com/windows/apps/develop/launch/launch-settings) covers the fixed page identifiers.

## Tested scope

The [native smoke test](https://github.com/AIMRAN-ai/OpenUltron/actions/runs/52709852624) passed on Windows Server 2025 build 26100 with one display. This verifies the single and paired disposable windows and status APIs. Consumer Windows 11, multiple physical monitors, real app windows, Settings navigation and microphone transcription need separate interactive validation.
