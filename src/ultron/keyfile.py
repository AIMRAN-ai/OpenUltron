"""Local desktop configuration. Windows DPAPI is scoped to the signed-in user."""

import base64
import os
import tempfile
from pathlib import Path

_HEADER = b"# OpenUltron DPAPI v1\n"
_WINDOWS = os.name == "nt"


def _dpapi(data: bytes, *, decrypt: bool) -> bytes:
    if not _WINDOWS:
        raise RuntimeError("Protected settings require the original Windows account.")
    try:
        import win32crypt

        # CRYPTPROTECT_UI_FORBIDDEN only. Never use machine-wide protection.
        if decrypt:
            return win32crypt.CryptUnprotectData(data, None, None, None, 1)[1]
        return win32crypt.CryptProtectData(data, "OpenUltron", None, None, None, 1)
    except Exception:
        raise RuntimeError(
            "Cannot access protected settings. Check your Windows account and "
            "install the ultron-desktop dependencies. No plaintext fallback."
        ) from None


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"# OpenUltron DPAPI"):
        try:
            if not data.startswith(_HEADER):
                raise ValueError
            data = _dpapi(
                base64.b64decode(data[len(_HEADER) :], validate=True), decrypt=True
            )
        except ValueError:
            raise RuntimeError("Damaged or unsupported protected settings.") from None
    return data.decode("utf-8-sig")


def write_text(path: Path, text: str) -> None:
    data = text.encode("utf-8")
    if _WINDOWS:
        sealed = _dpapi(data, decrypt=False)
        if _dpapi(sealed, decrypt=True) != data:
            raise RuntimeError("Settings verification failed. Original file retained.")
        data = _HEADER + base64.b64encode(sealed)
    elif path.exists() and path.read_bytes().startswith(b"# OpenUltron DPAPI"):
        raise RuntimeError("Cannot overwrite Windows protected settings.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.close()
            os.replace(name, path)
        finally:
            tmp.close()
            name.unlink(missing_ok=True)


def protect(path: Path) -> None:
    if not _WINDOWS:
        raise RuntimeError("Settings protection requires Windows.")
    write_text(path, read_text(path))
