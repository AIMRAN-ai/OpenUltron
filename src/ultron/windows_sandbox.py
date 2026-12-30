"""Launch a disposable Windows desktop without mapping the host installation."""

from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SETUP = "OpenUltron.exe"
GUEST = r"C:\UltronSetup"
WARNING = (
    "Start a disposable Windows desktop with internet and local network access? "
    "Only the installer folder is shared, read-only. The guest downloads dependencies "
    "and needs its own account setup. Closing it discards guest files and settings."
)


def configuration(folder: Path) -> bytes:
    """Map only the installer's dedicated folder. Never share an app or user profile."""
    exe = folder / SETUP
    if (
        not folder.is_absolute()
        or folder.is_symlink()
        or (hasattr(folder, "is_junction") and folder.is_junction())
        or exe.is_symlink()
        or not exe.is_file()
        or list(folder.iterdir()) != [exe]
    ):
        raise ValueError("Expected a dedicated folder with only the installer.")
    root = ET.Element("Configuration")
    for item in (
        "ClipboardRedirection",
        "AudioInput",
        "VideoInput",
        "PrinterRedirection",
        "VGpu",
    ):
        ET.SubElement(root, item).text = "Disable"
    ET.SubElement(root, "Networking").text = "Enable"
    ET.SubElement(root, "MemoryInMB").text = "6144"
    share = ET.SubElement(ET.SubElement(root, "MappedFolders"), "MappedFolder")
    ET.SubElement(share, "HostFolder").text = str(folder)
    ET.SubElement(share, "SandboxFolder").text = GUEST
    ET.SubElement(share, "ReadOnly").text = "true"
    login = ET.SubElement(root, "LogonCommand")
    ET.SubElement(login, "Command").text = GUEST + "\\" + SETUP + " --guest"
    return ET.tostring(root, encoding="utf-8")


def launch(root: Path) -> str:
    if sys.platform != "win32":
        raise RuntimeError(
            "Windows Sandbox requires Windows Pro, Enterprise or Education."
        )
    if not (root / ".bundled-hud").is_file() or (root / ".guest").exists():
        raise RuntimeError("Launch from the installed host copy of OpenUltron.")
    system = Path(os.environ["SystemRoot"]) / "System32"
    if not (system / "WindowsSandbox.exe").is_file():
        raise RuntimeError(
            "Enable Windows Sandbox in Windows Features, then restart your PC. "
            "Check virtualization support and the Windows edition."
        )
    folder = root.parent / "sandbox-source"
    config = root.parent / "Ultron.wsb"
    try:
        data = configuration(folder)
        # Replace the file rather than following an old shortcut or symlink.
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(dir=config.parent, delete=False) as tmp:
            tmp.write(data)
        os.replace(tmp.name, config)
        os.startfile(str(config))  # noqa: S606 - a generated .wsb, never model input
    except (ValueError, OSError) as exc:
        raise RuntimeError(
            "Could not launch the isolated desktop. Check Windows Sandbox and "
            "reinstall this build if the installer folder changed."
        ) from exc
    return "Requested Windows Sandbox. Complete setup inside the new desktop."
