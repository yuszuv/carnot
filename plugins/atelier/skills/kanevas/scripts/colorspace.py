# shared with imhof/kanevas — maintained in kanevas; tests/test_shared_copies.py keeps the copies equal
"""Colour helpers: sRGB ↔ OKLab ↔ OKLCH, hex, WCAG contrast, luma. numpy only.

Needs: Python 3, numpy.

All functions take arrays of shape (..., 3) with sRGB in 0…1.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import numpy as np


def _lin(c) -> np.ndarray:
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _gamma(c) -> np.ndarray:
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])
_M1i = np.linalg.inv(_M1)
_M2i = np.linalg.inv(_M2)


def srgb_to_oklab(rgb) -> np.ndarray:
    lms = _lin(rgb) @ _M1.T
    return np.cbrt(lms) @ _M2.T


def oklab_to_srgb(lab) -> np.ndarray:
    lms = (np.asarray(lab) @ _M2i.T) ** 3
    return _gamma(lms @ _M1i.T)


def oklab_to_oklch(lab) -> np.ndarray:
    lab = np.asarray(lab)
    C = np.hypot(lab[..., 1], lab[..., 2])
    h = (np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) + 360) % 360
    return np.stack([lab[..., 0], C, h], axis=-1)


def oklch_to_oklab(lch) -> np.ndarray:
    lch = np.asarray(lch, dtype=np.float64)
    h = np.radians(lch[..., 2])
    return np.stack([lch[..., 0], lch[..., 1] * np.cos(h), lch[..., 1] * np.sin(h)], axis=-1)


def rgb_to_hex(rgb) -> str:
    r, g, b = (np.round(np.clip(rgb, 0, 1) * 255)).astype(int)
    return f"#{r:02x}{g:02x}{b:02x}"


def normalise_hex(h: str) -> str:
    """'#FFF', 'fff', '#ffff', '#3C3955FF' → '#rrggbb' (lower case). 3, 4, 6 or 8 digits, '#' optional.

    A colour with alpha below ff is rejected (ValueError mentioning "alpha"): the tokens are opaque
    colours, and silently dropping the transparency would change what the style looks like.
    """
    digits = h[1:] if h.startswith("#") else h
    if len(digits) not in (3, 4, 6, 8) or any(c not in "0123456789abcdefABCDEF" for c in digits):
        raise ValueError(f"not a hex colour: {h!r} (expected #rgb, #rgba, #rrggbb or #rrggbbaa)")
    digits = digits.lower()
    if len(digits) in (3, 4):
        digits = "".join(c * 2 for c in digits)
    if len(digits) == 8:
        if digits[6:] != "ff":
            raise ValueError(f"{h!r} has alpha {digits[6:]}, not ff — only opaque colours are supported")
        digits = digits[:6]
    return "#" + digits


def hex_to_rgb(h: str) -> np.ndarray:
    h = normalise_hex(h)[1:]
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0


def oklab_to_hex(lab) -> str:
    return rgb_to_hex(oklab_to_srgb(np.asarray(lab)))


def hex_to_oklch(h: str) -> np.ndarray:
    return oklab_to_oklch(srgb_to_oklab(hex_to_rgb(h)))


def oklch_to_hex(lch) -> str:
    return oklab_to_hex(oklch_to_oklab(lch))


def rel_luminance(rgb) -> np.ndarray:
    l = _lin(rgb)
    return 0.2126 * l[..., 0] + 0.7152 * l[..., 1] + 0.0722 * l[..., 2]


def luma(hex_colour: str) -> float:
    """Grey value of a colour in greyscale print, 0…1: Rec. 709 weights on the gamma-coded sRGB values.

    0.2126 R' + 0.7152 G' + 0.0722 B' — not the relative luminance above (that one is linear light and
    serves the WCAG contrast)."""
    red, green, blue = hex_to_rgb(hex_colour)
    return float(0.2126 * red + 0.7152 * green + 0.0722 * blue)


def grey_of_hex(hex_colour: str) -> str:
    """'#8fb8d8' → '#aaaaaa': the grey of its Rec. 709 luma (luma above), as a hex colour."""
    grey = round(luma(hex_colour) * 255)
    return f"#{grey:02x}{grey:02x}{grey:02x}"


def contrast(hex1: str, hex2: str) -> float:
    a, b = rel_luminance(hex_to_rgb(hex1)), rel_luminance(hex_to_rgb(hex2))
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def delta_e_ok(lab1, lab2) -> float:
    return float(np.linalg.norm(np.asarray(lab1) - np.asarray(lab2)))
