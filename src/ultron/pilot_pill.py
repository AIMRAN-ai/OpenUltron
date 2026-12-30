"""Pilot mode's status pill, drawn with PIL: a dark glass capsule at the top of the
screen with a moving Ultron monogram, the step it is on, the time and a scan line.

Drawn 3x larger and scaled down, so edges are smooth (Tk's own shapes are jagged).
Everything outside the capsule is KEY, which the desktop window makes see-through.
"""

from __future__ import annotations

import functools
import math

from PIL import Image, ImageDraw, ImageFont

KEY = (1, 2, 3)  # the see-through colour of the desktop window
W, H = 440, 44  # logical size; scaled by the screen's size factor
SS = 3  # supersampling
ACCENT = {  # by state: working/ready red, done green, stopped or waiting amber
    "busy": (255, 59, 59),
    "done": (46, 229, 157),
    "halt": (255, 176, 46),
}


@functools.cache
def _font(name: str, size: int, variation: str = "") -> ImageFont.FreeTypeFont:
    try:
        f = ImageFont.truetype(name, size)
        if variation:
            f.set_variation_by_name(variation)
        return f
    except (OSError, ValueError):  # a font or variation this PC lacks
        return ImageFont.load_default(size)


def mood(status: str) -> str:
    if status in ("done",):
        return "done"
    if status in ("stopped", "error", "paused") or status.startswith("waiting"):
        return "halt"
    return "busy"


def _mix(a: tuple[int, ...], b: tuple[int, ...], t: float) -> tuple[int, ...]:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=False))


@functools.lru_cache(maxsize=6)
def _capsule(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h), KEY)
    # the capsule: a dark vertical gradient, masked to a rounded shape
    grad = Image.new("RGB", (1, h))
    for y in range(h):
        grad.putpixel((0, y), _mix((22, 25, 31), (9, 10, 14), y / h))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=255)
    img.paste(grad.resize((w, h)), (0, 0), mask)

    return img


def render(status: str, step: int, secs: float, tick: int, scale: float) -> Image.Image:
    """One frame. The animation clock runs at about 14 frames per second."""
    s = SS * scale
    w, h = round(W * s), round(H * s)
    acc = ACCENT[mood(status)]
    working = mood(status) == "busy" and status not in ("ready", "")
    voice = status in ("listening", "thinking", "speaking")
    img = _capsule(w, h).copy()
    d = ImageDraw.Draw(img)
    u = s  # one logical pixel
    # rim: accent, softer when idle
    rim = _mix((40, 44, 52), acc, 0.85 if working else 0.55)
    d.rounded_rectangle(
        (u * 0.5, u * 0.5, w - u * 1.5, h - u * 1.5),
        radius=h // 2,
        outline=rim,
        width=round(u * 1.2),
    )

    # A split U with two counter-rotating orbital arcs and a breathing core.
    cx, cy = 26 * u, h / 2
    angle = (tick * 9) % 360 if working else 0
    for radius, direction, length in ((15, 1, 98), (12, -1, 54)):
        r = radius * u
        box = (cx - r, cy - r, cx + r, cy + r)
        d.ellipse(box, outline=_mix((9, 10, 14), acc, 0.2), width=round(u))
        for side in (0, 180):
            a = direction * angle + side + 20
            d.arc(box, a, a + length, fill=acc, width=round(u * 1.5))
    for side in (-1, 1):
        d.polygon(
            [
                (cx + side * x * u, cy + y * u)
                for x, y in [(7, -7), (4, -5), (4, 2), (0, 5), (0, 8), (7, 3)]
            ],
            fill=(251, 248, 245),
        )
    pulse = (math.sin(tick * math.pi / 10) + 1) / 2 if working else 0.4
    r = u * (1.4 + pulse)
    d.ellipse((cx - r, cy - r - u, cx + r, cy + r - u), fill=acc)
    x = 44 * u
    title = _font("bahnschrift.ttf", round(15 * s), "SemiBold Condensed")
    for ch in "ULTRON":
        d.text((x, cy), ch, font=title, fill=(242, 244, 248), anchor="lm")
        x += d.textlength(ch, font=title) + 2.2 * u
    x += 9 * u
    d.line((x, cy - 9 * u, x, cy + 9 * u), fill=(44, 48, 58), width=round(u))
    x += 11 * u

    # right side: elapsed time, and the way out while it works
    mono = _font("CascadiaMono.ttf", round(12 * s))
    small = _font("CascadiaMono.ttf", round(9 * s))
    right = w - 20 * u
    if secs > 0:
        d.text(
            (right, cy), f"{secs:4.1f}s", font=mono, fill=(139, 147, 161), anchor="rm"
        )
        right -= d.textlength(f"{secs:4.1f}s", font=mono) + 10 * u
    if working and not voice:
        label = "ESC x2"
        bw = d.textlength(label, font=small) + 10 * u
        d.rounded_rectangle(
            (right - bw, cy - 8 * u, right, cy + 8 * u),
            radius=round(4 * u),
            outline=(52, 56, 66),
            width=round(u),
        )
        d.text(
            (right - bw / 2, cy), label, font=small, fill=(110, 118, 131), anchor="mm"
        )
        right -= bw + 10 * u

    # step and status, cut to fit
    if step:
        num = f"{step:02d}"
        d.text((x, cy), num, font=mono, fill=acc, anchor="lm")
        x += d.textlength(num, font=mono) + 8 * u
    text = (status or "ready") if voice else "Pilot · " + (status or "ready")
    while len(text) > 1 and d.textlength(text, font=mono) > right - x:
        text = text[:-2] + "…"
    d.text((x, cy), text, font=mono, fill=(199, 206, 217), anchor="lm")

    # scan line along the bottom while it works
    if working:
        span, y = w * 0.22, h - 3.2 * u
        head = (tick * 0.045 % 1.3 - 0.15) * w
        for i in range(24):
            t = i / 23
            x0 = head - span * (1 - t)
            seg = (x0, y, x0 + span / 23 + 1, y + 1.4 * u)
            if h / 2 < seg[0] < w - h / 2:
                d.rectangle(seg, fill=_mix((9, 10, 14), acc, t**2))

    return img.resize((round(W * scale), round(H * scale)), Image.LANCZOS)


if __name__ == "__main__":  # self-check: every state draws, at two sizes
    for st, n, sec in [("ready", 0, 0), ('click "Equals"', 3, 2.4), ("done", 4, 7.8)]:
        for sc in (1.0, 1.5):
            im = render(st, n, sec, 7, sc)
            assert im.size == (round(W * sc), round(H * sc))
            assert im.getpixel((0, 0)) == KEY  # the corner stays see-through
    assert mood("waiting for your yes") == "halt" and mood("looking") == "busy"
    print("pilot pill ok")
