"""Adapts themes written with their own color variables to the palette
aliases Sunbird reads.

Many older BetterDiscord themes never set Discord's color tokens: they define
their own variables (ClearVision's `--main-color`, DiscordRecolor's
`--accentcolor` and `--textbrightest`, Neutron's `--themecolor1`...) and use
them in rules for Discord's web page, which Phoenix doesn't have. Sunbird
then finds nothing to apply.

For the families below, this reads the colors the theme's own variables
resolve to and writes them as Sunbird's aliases (`--bg-1`...`--bg-4`,
`--accent`, `--text-normal`...). When a theme has no solid background color
(it shows a picture instead), the backgrounds are generated: a dark or light
ramp tinted with the theme's accent.
"""

from __future__ import annotations

# Each family is recognized by variables that only it defines together.
FAMILIES = [
    ("ClearVision", {"main-color", "hover-color"}),
    ("DiscordRecolor", {"accentcolor", "textbrightest"}),
    ("DiscordRecolor", {"accentcolor", "backgroundprimary"}),
    ("Neutron", {"themecolor1", "themecolor2"}),
    ("ClearVision", {"primary-color", "secondary-color"}),
]

ACCENT = ["main-color", "accentcolor", "themecolor1", "primary-color"]
LINK = ["url-color", "linkcolor", "link-color", "text-link"]
SURFACES = {
    # Sunbird's ramp, darkest to raised: tertiary, secondary, primary, floating.
    "bg-1": ["backgroundtertiary", "backgroundsecondaryalt"],
    "bg-2": ["backgroundsecondary"],
    "bg-3": ["backgroundprimary", "backgroundcolor"],
    "bg-4": ["backgroundfloating", "backgroundaccent"],
}
TEXT = {
    "text-strong": ["textbrightest"],
    "text-normal": ["textbrighter", "textbright"],
    "text-muted": ["textdark", "textdarker"],
}
MENTION = ["mentioncolor", "mention-color"]


def parse(hex_color: str) -> tuple[int, int, int, int] | None:
    value = hex_color.lstrip("#")
    if len(value) not in (6, 8):
        return None
    r, g, b = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    a = int(value[6:8], 16) if len(value) == 8 else 255
    return r, g, b, a


def fmt(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def mix(a: tuple, b: tuple, t: float) -> tuple[float, float, float]:
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def luminance(rgb: tuple) -> float:
    def channel(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def first(tokens: dict[str, str], names: list[str], opaque: bool = False) -> tuple | None:
    for name in names:
        color = parse(tokens.get(name, ""))
        if color and (not opaque or color[3] == 255):
            return color
    return None


def family_of(tokens: dict[str, str]) -> str | None:
    keys = set(tokens)
    for name, markers in FAMILIES:
        if markers <= keys:
            return name
    return None


def adapt(tokens: dict[str, str]) -> tuple[str, str, bool] | None:
    """Returns the CSS to add to a theme, the family it belongs to, and
    whether its backgrounds had to be generated; None when the theme belongs
    to no known family."""
    family = family_of(tokens)
    if family is None:
        return None
    accent = first(tokens, ACCENT)
    if accent is None:
        return None

    out: dict[str, str] = {"accent": fmt(accent)}
    link = first(tokens, LINK)
    if link:
        out["text-link"] = fmt(link)
    mention = first(tokens, MENTION)
    if mention:
        out["mention-foreground"] = fmt(mention)

    surfaces = {alias: first(tokens, names, opaque=True) for alias, names in SURFACES.items()}
    known = [c for c in surfaces.values() if c]
    generated = len(known) < 2
    if generated:
        # One solid color (Neutron) anchors the ramp; otherwise the theme
        # showed a picture, and the ramp starts from near black tinted with its accent.
        base = known[0][:3] if known else mix((12, 12, 15), accent, 0.07)
        dark = luminance(base) < 0.4
        target = (255, 255, 255) if dark else (0, 0, 0)
        ramp = [mix(base, target, t) for t in ((0.0, 0.035, 0.07, 0.12) if dark else (0.0, 0.03, 0.06, 0.1))]
        if not dark:
            ramp = ramp[::-1]
        for alias, color in zip(SURFACES, ramp):
            out[alias] = fmt(color)
    else:
        for alias, color in surfaces.items():
            if color:
                out[alias] = fmt(color)
        base = known[0][:3]
        dark = luminance(base) < 0.4

    texts = {alias: first(tokens, names) for alias, names in TEXT.items()}
    defaults = (
        {"text-strong": (242, 243, 245), "text-normal": (219, 222, 225), "text-muted": (148, 155, 164)}
        if dark
        else {"text-strong": (6, 6, 7), "text-normal": (49, 51, 56), "text-muted": (92, 94, 102)}
    )
    for alias, color in texts.items():
        out[alias] = fmt(color if color else defaults[alias])
    # The aliases Sunbird reads for text and headers.
    out["header-primary"] = out["text-strong"]
    out["header-secondary"] = out["text-normal"]

    body = "\n".join(f"  --{name}: {value};" for name, value in out.items())
    css = f"\n/* Phoenix Themes: {family} colors as Sunbird's palette aliases */\n:root {{\n{body}\n}}\n"
    return css, family, generated
