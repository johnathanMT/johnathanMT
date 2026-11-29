#!/usr/bin/env python3
"""Switch the profile README between its default and Christmas themes.

Usage:
    python3 scripts/season.py            # auto: Christmas from 25 Nov to 6 Jan (Japan time)
    python3 scripts/season.py christmas  # force a theme
    python3 scripts/season.py default

What it does:
  1. Copies assets/themes/<theme>/*.svg over the matching files in assets/.
  2. Rewrites each README block between <!-- season:NAME --> and <!-- /season:NAME -->.
Running it twice gives the same result, so the scheduled workflow only commits on the
days the season actually changes.
"""
from __future__ import annotations

import datetime as dt
import shutil
import sys
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
JST = dt.timezone(dt.timedelta(hours=9))

TAGLINES = {
    "default": [
        "> designing AI agents that think, plan and act",
        "> orchestrating LLMs into real products",
        "> building multi-agent systems",
        "> welcome, operator.",
    ],
    "christmas": [
        "> designing AI agents that think, plan and act",
        "> building multi-agent systems",
        "> merry christmas from the agent team",
        "> happy holidays, operator.",
    ],
}

FOOTERS = {
    "default": "<sub>© MTN.Digitosphere · Engineering intelligent systems with precision.</sub>",
    "christmas": "<sub>❄ Season's greetings &amp; a happy new year · © MTN.Digitosphere · "
                 "Engineering intelligent systems with precision.</sub>",
}


def theme_for(day: dt.date) -> str:
    if (day.month == 11 and day.day >= 25) or day.month == 12 or (day.month == 1 and day.day <= 6):
        return "christmas"
    return "default"


def typing_url(lines: list[str], color: str, size: int, width: int) -> str:
    return ("https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500"
            f"&size={size}&duration=2600&pause=1000&color={color}&center=true&vCenter=true"
            f"&width={width}&lines=" + ";".join(quote_plus(line) for line in lines))


def tagline_block(theme: str) -> str:
    lines = TAGLINES[theme]
    dark, light = "E5B84B", "8A6A2A"
    alt = "Animated tagline: " + " / ".join(line.lstrip("> ") for line in lines)
    return "\n".join([
        "<picture>",
        f'  <source media="(prefers-color-scheme: dark) and (max-width: 640px)" srcset="{typing_url(lines, dark, 24, 620)}">',
        f'  <source media="(max-width: 640px)" srcset="{typing_url(lines, light, 24, 620)}">',
        f'  <source media="(prefers-color-scheme: dark)" srcset="{typing_url(lines, dark, 18, 720)}">',
        f'  <img src="{typing_url(lines, light, 18, 720)}" alt="{alt}">',
        "</picture>",
    ])


def replace_block(text: str, name: str, body: str) -> str:
    start, end = f"<!-- season:{name} -->", f"<!-- /season:{name} -->"
    i, j = text.find(start), text.find(end)
    if i < 0 or j < i:
        raise SystemExit(f"README is missing the {start} … {end} markers")
    return text[: i + len(start)] + "\n" + body + "\n" + text[j:]


def apply(theme: str) -> list[str]:
    changed = []
    for src in sorted((ASSETS / "themes" / theme).glob("*.svg")):
        dst = ASSETS / src.name
        if not dst.exists() or dst.read_bytes() != src.read_bytes():
            shutil.copyfile(src, dst)
            changed.append(f"assets/{src.name}")
    text = README.read_text(encoding="utf-8")
    new = replace_block(text, "tagline", tagline_block(theme))
    new = replace_block(new, "footer", FOOTERS[theme])
    if new != text:
        README.write_text(new, encoding="utf-8")
        changed.append("README.md")
    return changed


def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else "auto"
    if arg not in ("auto", "default", "christmas"):
        raise SystemExit("usage: season.py [auto|default|christmas]")
    theme = theme_for(dt.datetime.now(JST).date()) if arg == "auto" else arg
    changed = apply(theme)
    print(f"theme={theme}")
    print("changed: " + (", ".join(changed) if changed else "nothing"))


if __name__ == "__main__":
    main()
