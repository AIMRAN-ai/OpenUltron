"""Keep recognized credentials outside chat, automation and synthesized speech."""

import re
from typing import Any

from ultron.server.ultron_safety import looks_secret

HANDOFF = (
    "Private entry required. Enter passwords, payment details or codes directly "
    "in the trusted app. Use the local setup prompt for Ultron keys."
)
FIELD = re.compile(
    r"\b(?:password|passcode|passphrase|passwd|pin(?! to\b)|otp|cvv|cvc|security code|"
    r"one[- ]time (?:code|password)|verification code|credit card|debit card|"
    r"card (?:number|details|security|expiry)|bank account|routing number|"
    r"api[-_ ]?key|private key|recovery (?:phrase|key)|seed phrase|"
    r"windows security|credential manager|windows powershell|command prompt|"
    r"windows terminal|powershell|cmd\.exe|payment details|checkout)\b",
    re.I,
)
_VALUE = re.compile(
    r"\b(?:my |your )?(?:password|passphrase|passcode|api[-_ ]?key|"
    r"recovery phrase|seed phrase|private key|bank account|routing number)"
    r"(?:\s*(?:is\b|[:=])|\s+\S{6,})|"
    r"\b(?:pin|cvv|cvc|otp|code)\s*(?:is\s*|[:=]\s*)?\d{3,8}\b|"
    r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)|"
    r"\b(?:https?|ssh|postgres(?:ql)?|mysql)://[^/\s:@]+:[^/\s]+@",
    re.I,
)


def sensitive(text: str) -> bool:
    return bool(_VALUE.search(text)) or looks_secret(text)


def private_turn(messages: list[dict[str, Any]]) -> bool:
    """Check the latest user input before tools, images, logging or model calls."""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            text = msg.get("content")
            return not isinstance(text, str) or sensitive(text)
    return False


def clipboard_shortcut(combo: str) -> bool:
    keys = {k.strip().lower() for k in combo.split("+")}
    return bool(
        ("v" in keys and keys & {"ctrl", "control", "win"})
        or {"shift", "insert"} <= keys
    )
