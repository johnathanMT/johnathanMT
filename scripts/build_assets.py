#!/usr/bin/env python3
"""Generate the animated SVGs for the johnathanMT profile README.

    python scripts/build_assets.py            # writes assets/themes/{default,christmas}/*.svg
    python scripts/season.py                  # copies the right theme into assets/

Fonts (Syne, Inter, Fira Code, Orbitron, all SIL OFL) are pulled from the
@fontsource npm packages into scripts/.fonts/ on first run, then subset per
image and embedded as base64 WOFF2 so GitHub renders them without network
access. Requires: fonttools, brotli, npm.
"""
from __future__ import annotations

import base64
import io
import math
import random
import subprocess
import tarfile
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path(__file__).resolve().parent / ".fonts"
OUT = ROOT / "assets" / "themes"

FONT_FILES = {
    ("SyneX", 800): "syne-latin-800-normal.woff2",
    ("InterX", 400): "inter-latin-400-normal.woff2",
    ("InterX", 500): "inter-latin-500-normal.woff2",
    ("InterX", 600): "inter-latin-600-normal.woff2",
    ("FiraX", 400): "fira-code-latin-400-normal.woff2",
    ("FiraX", 500): "fira-code-latin-500-normal.woff2",
    ("OrbiX", 600): "orbitron-latin-600-normal.woff2",
}
NPM = {"syne": "@fontsource/syne@5.2.6", "inter": "@fontsource/inter@5.2.6",
       "fira-code": "@fontsource/fira-code@5.2.6", "orbitron": "@fontsource/orbitron@5.2.6"}


def ensure_fonts() -> None:
    FONT_DIR.mkdir(exist_ok=True)
    for name, pkg in NPM.items():
        if any(FONT_DIR.glob(f"{name}-latin-*")):
            continue
        tgz = subprocess.run(["npm", "pack", "-q", pkg], cwd=FONT_DIR, capture_output=True,
                             text=True, check=True).stdout.strip().splitlines()[-1]
        with tarfile.open(FONT_DIR / tgz) as tf:
            for m in tf.getmembers():
                if "-latin-" in m.name and m.name.endswith("-normal.woff2") and "-ext-" not in m.name:
                    m.name = Path(m.name).name
                    tf.extract(m, FONT_DIR)
        (FONT_DIR / tgz).unlink()


_FONT_CACHE: dict[tuple[str, int], TTFont] = {}


def font(family: str, weight: int) -> TTFont:
    key = (family, weight)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = TTFont(FONT_DIR / FONT_FILES[key])
    return _FONT_CACHE[key]


def text_width(s: str, family: str, weight: int, size: float, spacing: float = 0) -> float:
    f = font(family, weight)
    cmap, hmtx = f.getBestCmap(), f["hmtx"]
    upm = f["head"].unitsPerEm
    adv = sum(hmtx[cmap.get(ord(c), cmap.get(32))][0] for c in s)
    return adv * size / upm + spacing * max(len(s) - 1, 0)


def wrap(s: str, family: str, weight: int, size: float, max_w: float) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if text_width(trial, family, weight, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ── palettes ─────────────────────────────────────────────────────────────────
PAL = {
    "dark": dict(bg0="#07070a", bg1="#141109", card="#141210", card2="#1b1814", border="#2e2a22",
                 text="#faf7f0", muted="#b8b0a0", dim="#8f7a4a", gold="#e5b84b", goldHi="#f5d061",
                 goldLo="#d4af37", glow="#966f24", line="#c9a44c", g0="#fff2b2",
                 red="#e5484d", green="#46a758", snow="#ffffff", snowOp=".85", ground="#ffffff",
                 groundOp=".06", term="#0b0a09"),
    "light": dict(bg0="#f9f7f1", bg1="#f3ead4", card="#fffdf8", card2="#fbf6ea", border="#e8dfc9",
                  text="#18140e", muted="#6b6150", dim="#b39457", gold="#8a6a2a", goldHi="#b8860b",
                  goldLo="#8a5a10", glow="#e9cf8a", line="#c9a44c", g0="#d4af37",
                  red="#c8102e", green="#1f7a4c", snow="#9fb3c8", snowOp=".75", ground="#9fb3c8",
                  groundOp=".18", term="#fffdf8"),
}


class Svg:
    """Collects SVG markup plus the characters used, then embeds subset fonts."""

    def __init__(self, w: int, h: int, scheme: str, fonts: list[tuple[str, int]]):
        self.w, self.h, self.p, self.fonts = w, h, PAL[scheme], fonts
        self.scheme = scheme
        self.parts: list[str] = []
        self.css: list[str] = []
        self.defs: list[str] = []
        self.chars: set[str] = set(" .")

    def t(self, s: str) -> str:
        self.chars.update(s)
        return escape(s)

    def add(self, s: str) -> None:
        self.parts.append(s)

    def font_css(self) -> str:
        out = []
        text = "".join(sorted(self.chars))
        for fam, wt in self.fonts:
            f = TTFont(FONT_DIR / FONT_FILES[(fam, wt)])
            opts = Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga", "calt"] if fam != "FiraX" else ["kern"]
            opts.name_IDs = []
            opts.notdef_outline = False
            sub = Subsetter(opts)
            sub.populate(text=text)
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff2"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            out.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                       f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
        return "".join(out)

    def render(self, title: str) -> str:
        p = self.p
        defs = (
            f'<linearGradient id="gold" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["g0"]}"/>'
            f'<stop offset=".38" stop-color="{p["goldHi"]}"/><stop offset=".78" stop-color="{p["goldLo"]}"/>'
            f'<stop offset="1" stop-color="{p["gold"]}"/><animateTransform attributeName="gradientTransform" '
            f'type="translate" values="-0.7 0; 0.7 0; -0.7 0" dur="6s" repeatCount="indefinite"/></linearGradient>'
            f'<linearGradient id="goldS" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["g0"]}"/>'
            f'<stop offset=".45" stop-color="{p["goldHi"]}"/><stop offset="1" stop-color="{p["goldLo"]}"/></linearGradient>'
            f'<radialGradient id="glow"><stop offset="0" stop-color="{p["glow"]}" stop-opacity=".55"/>'
            f'<stop offset="1" stop-color="{p["glow"]}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="clip"><rect width="{self.w}" height="{self.h}" rx="22"/></clipPath>'
            + "".join(self.defs)
        )
        base_css = (
            "@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:translateY(0)}}"
            "@keyframes blink{0%,100%{opacity:1}50%{opacity:.2}}"
            "@keyframes flow{to{stroke-dashoffset:-44}}"
            "@keyframes pulse{0%,100%{opacity:.4;transform:scale(1)}50%{opacity:1;transform:scale(1.6)}}"
            "@keyframes breathe{0%,100%{transform:scale(1)}50%{transform:scale(1.35)}}"
            "@keyframes twinkle{0%,100%{opacity:.45}50%{opacity:1}}"
            "@keyframes fallA{from{transform:translate(0,-30px)}to{transform:translate(40px,var(--h))}}"
            "@keyframes fallB{from{transform:translate(0,-30px)}to{transform:translate(-50px,var(--h))}}"
            "@keyframes fallC{from{transform:translate(0,-30px)}to{transform:translate(15px,var(--h))}}"
            ".fu{opacity:0;animation:up .9s ease-out forwards}"
            ".pz{transform-box:fill-box;transform-origin:center;animation:pulse 3.2s ease-in-out infinite}"
            ".br{transform-box:fill-box;transform-origin:center;animation:breathe 3.2s ease-in-out infinite}"
            ".tw{animation:twinkle 2.4s ease-in-out infinite}"
            ".ln{stroke-dasharray:4 7;animation:flow 4s linear infinite}"
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(title)}">'
            f"<title>{escape(title)}</title><defs>{defs}</defs>"
            f"<style>{self.font_css()}{base_css}{''.join(self.css)}</style>"
            + "".join(self.parts) + "</svg>"
        )


def frame(s: Svg) -> None:
    p = s.p
    s.add(f'<g clip-path="url(#clip)"><rect width="{s.w}" height="{s.h}" fill="{p["bg0"]}"/>'
          f'<rect width="{s.w}" height="{s.h}" fill="{p["bg1"]}" opacity=".55"/>')


def frame_end(s: Svg) -> None:
    s.add(f'</g><rect x=".5" y=".5" width="{s.w - 1}" height="{s.h - 1}" rx="22" fill="none" '
          f'stroke="{s.p["border"]}"/>')


def snow(s: Svg, n: int, seed: int, x0: float = 0, x1: float | None = None) -> None:
    """Falling snow over the whole image (CSS animated, negative delays so it is already falling)."""
    rnd = random.Random(seed)
    x1 = s.w if x1 is None else x1
    p = s.p
    s.add(f'<g fill="{p["snow"]}" style="--h:{s.h + 40}px">')
    for i in range(n):
        x, r = rnd.uniform(x0, x1), rnd.choice([1.1, 1.4, 1.7, 2.1, 2.6])
        dur = rnd.uniform(9, 18) * (1.4 if r < 1.5 else 1)
        anim = rnd.choice(["fallA", "fallB", "fallC"])
        op = float(p["snowOp"]) * rnd.uniform(.45, 1)
        s.add(f'<circle cx="{x:.0f}" cy="0" r="{r}" opacity="{op:.2f}" '
              f'style="animation:{anim} {dur:.1f}s linear {-rnd.uniform(0, dur):.1f}s infinite"/>')
    s.add("</g>")


def snowflake(cx: float, cy: float, r: float, color: str, extra: str = "") -> str:
    arms = []
    for k in range(6):
        a = math.radians(k * 60)
        x2, y2 = cx + r * math.cos(a), cy + r * math.sin(a)
        arms.append(f"M{cx:.1f} {cy:.1f}L{x2:.1f} {y2:.1f}")
        for side in (-1, 1):
            bx, by = cx + r * .6 * math.cos(a), cy + r * .6 * math.sin(a)
            b = a + side * math.radians(40)
            arms.append(f"M{bx:.1f} {by:.1f}l{r * .35 * math.cos(b):.1f} {r * .35 * math.sin(b):.1f}")
    return (f'<path d="{"".join(arms)}" stroke="{color}" stroke-width="{max(r / 7, 1.2):.1f}" '
            f'stroke-linecap="round" fill="none" {extra}/>')


def logo(s: Svg, x: float, y: float, delay: float = .1) -> None:
    p = s.p
    s.add(f'<g class="fu" style="animation-delay:{delay}s"><rect x="{x}" y="{y}" width="40" height="40" rx="9" '
          f'fill="url(#goldS)"/><text x="{x + 20}" y="{y + 28}" text-anchor="middle" '
          f'style="font:600 22px OrbiX,Orbitron,sans-serif" fill="#18140e">{s.t("M")}</text>'
          f'<text x="{x + 54}" y="{y + 26}" style="font:600 15px OrbiX,Orbitron,sans-serif" '
          f'fill="{p["text"]}">{s.t("MTN.Digitosphere")}</text></g>')


def eyebrow(s: Svg, x: float, y: float, text: str, delay: float = .2, size: int = 14, ls: int = 5) -> None:
    s.add(f'<text x="{x}" y="{y}" class="fu" style="animation-delay:{delay}s;font:500 {size}px FiraX,'
          f'\'Fira Code\',monospace;letter-spacing:{ls}px" fill="{s.p["gold"]}">{s.t(text)}</text>')


def section_head(s: Svg, x: float, y: float, eyebrow_text: str, plain: str, gold: str, size: int = 34) -> None:
    p = s.p
    s.add(f'<circle cx="{x + 5}" cy="{y - 5}" r="4.5" fill="none" stroke="{p["gold"]}" stroke-width="1.4"/>'
          f'<circle cx="{x + 5}" cy="{y - 5}" r="1.6" fill="{p["gold"]}"/>')
    eyebrow(s, x + 20, y, eyebrow_text, .05, 13, 5)
    w = text_width(plain + " ", "SyneX", 800, size)
    s.add(f'<text x="{x}" y="{y + 46}" class="fu" style="animation-delay:.15s;font:800 {size}px SyneX,Syne,sans-serif" '
          f'fill="{p["text"]}">{s.t(plain)}</text>'
          f'<text x="{x + w}" y="{y + 46}" class="fu" style="animation-delay:.25s;font:800 {size}px SyneX,Syne,sans-serif" '
          f'fill="url(#gold)">{s.t(gold)}</text>')


# ── HERO ─────────────────────────────────────────────────────────────────────
AGENTS = ["planner", "researcher", "builder", "critic", "memory", "tools · MCP"]


def agent_tree(s: Svg, cx: float, top: float, sc: float, labels: bool = True) -> None:
    """Multi-agent system drawn as a Christmas tree: the star is the orchestrator."""
    p = s.p
    rows = [[0], [-1, 1], [-2, 0, 2], [-3, -1, 1, 3], [-4, -2, 0, 2, 4]]
    dx, dy = 40 * sc, 62 * sc
    pts = []
    for r, row in enumerate(rows):
        pts.append([(cx + k * dx, top + r * dy) for k in row])
    # soft glow behind the tree
    s.add(f'<ellipse cx="{cx}" cy="{top + 2.3 * dy}" rx="{230 * sc}" ry="{190 * sc}" fill="url(#glow)" opacity=".9"/>')
    edges = []
    for r in range(len(pts) - 1):
        for i, (x, y) in enumerate(pts[r]):
            for j in (i, i + 1):
                edges.append(((x, y), pts[r + 1][j]))
    for k, ((x1, y1), (x2, y2)) in enumerate(edges):
        s.add(f'<line class="ln" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{p["line"]}" '
              f'stroke-width="1.1" stroke-opacity=".55" style="animation-delay:{-(k % 7) * .5:.1f}s"/>')
    # garlands (curved, dashed) across the tiers
    for r, col in ((1, p["red"]), (2, p["goldHi"]), (3, p["red"]), (4, p["goldHi"])):
        (xa, ya), (xb, yb) = pts[r][0], pts[r][-1]
        ya += 14 * sc
        yb += 14 * sc
        s.add(f'<path d="M{xa - 14 * sc:.1f} {ya - 26 * sc:.1f} Q{cx:.1f} {ya + 22 * sc:.1f} {xb + 14 * sc:.1f} {yb - 26 * sc:.1f}" '
              f'fill="none" stroke="{col}" stroke-width="{1.6 * sc:.1f}" stroke-dasharray="2 6" stroke-linecap="round" '
              f'opacity=".8" class="ln" style="animation-duration:6s"/>')
    # message pulses travelling down the tree (orchestrator → agents)
    routes = [[0, 0, 0, 0, 0], [0, 0, 1, 2, 3], [0, 1, 1, 1, 2], [0, 1, 2, 3, 4], [0, 0, 1, 1, 1]]
    for n, route in enumerate(routes):
        d = "M" + " L".join(f"{pts[r][i][0]:.1f} {pts[r][i][1]:.1f}" for r, i in enumerate(route))
        col = [p["goldHi"], p["red"], p["green"], p["goldHi"], p["red"]][n]
        s.add(f'<circle r="{3.2 * sc:.1f}" fill="{col}"><animateMotion dur="3.4s" begin="{n * .7:.1f}s" '
              f'repeatCount="indefinite" path="{d}"/><animate attributeName="opacity" values="0;1;1;0" '
              f'dur="3.4s" begin="{n * .7:.1f}s" repeatCount="indefinite"/></circle>')
    # ornaments (agents) — twinkling red / green / gold
    cols = [p["red"], p["green"], p["goldHi"]]
    k = 0
    for r in range(1, len(pts)):
        for (x, y) in pts[r]:
            col = cols[k % 3]
            rr = (6.5 if r < 4 else 5) * sc
            s.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr + 4 * sc:.1f}" fill="{col}" opacity=".18"/>'
                  f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.1f}" fill="{col}" class="tw" '
                  f'style="animation-delay:{-(k * .37) % 2.4:.2f}s"/>'
                  f'<circle cx="{x - rr * .35:.1f}" cy="{y - rr * .35:.1f}" r="{rr * .3:.1f}" fill="#fff" opacity=".55"/>')
            k += 1
    # trunk + base label
    bx, by = cx, top + 4 * dy
    s.add(f'<rect x="{bx - 13 * sc:.1f}" y="{by + 14 * sc:.1f}" width="{26 * sc:.1f}" height="{26 * sc:.1f}" rx="3" '
          f'fill="{p["glow"]}" opacity=".9"/>')
    # star = orchestrator
    sx, sy = pts[0][0]
    star = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        rr = (22 if i % 2 == 0 else 9) * sc
        star.append(f"{sx + rr * math.cos(a):.1f},{sy + rr * math.sin(a):.1f}")
    s.add(f'<circle cx="{sx}" cy="{sy}" r="{34 * sc:.1f}" fill="{p["goldHi"]}" opacity=".16" class="br"/>'
          f'<polygon points="{" ".join(star)}" fill="url(#goldS)" class="tw" style="animation-duration:3s"/>')
    if labels:
        mono = f"font:500 {max(12 * sc, 11):.0f}px FiraX,'Fira Code',monospace"
        lab = [((sx + 30 * sc, sy + 5 * sc), "orchestrator", "start"),
               ((pts[1][0][0] - 16 * sc, pts[1][0][1] + 4 * sc), "plan()", "end"),
               ((pts[2][2][0] + 16 * sc, pts[2][2][1] + 4 * sc), "retrieve()", "start"),
               ((pts[3][0][0] - 16 * sc, pts[3][0][1] + 4 * sc), "act()", "end"),
               ((pts[4][4][0] + 14 * sc, pts[4][4][1] + 4 * sc), "reflect()", "start"),
               ((bx, by + 62 * sc), "agent.run(goal)", "middle")]
        for (x, y), txt, anchor in lab:
            s.add(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" style="{mono}" fill="{p["dim"]}">'
                  f'{s.t(txt)}</text>')


def agent_hub(s: Svg, cx: float, cy: float, sc: float) -> None:
    """Default (non-seasonal) hero graphic: orchestrator hub with six specialist agents."""
    p = s.p
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{300 * sc:.0f}" fill="url(#glow)"/>')
    rnd = random.Random(7)
    inner = [(cx + 128 * sc * math.cos(math.radians(-90 + i * 60)),
              cy + 128 * sc * math.sin(math.radians(-90 + i * 60))) for i in range(6)]
    outer = [(cx + 192 * sc * math.cos(math.radians(-75 + i * 30 + rnd.uniform(-6, 6))),
              cy + 175 * sc * math.sin(math.radians(-75 + i * 30 + rnd.uniform(-6, 6)))) for i in range(12)]
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{128 * sc:.0f}" fill="none" stroke="{p["line"]}" stroke-opacity=".25" '
          f'stroke-dasharray="2 8"/>')
    for k, (x, y) in enumerate(outer):
        a = inner[k // 2]
        s.add(f'<line class="ln" x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{p["line"]}" '
              f'stroke-opacity=".3" style="animation-delay:{-k * .3:.1f}s"/>'
              f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{2.6 * sc:.1f}" fill="{p["goldHi"]}" class="tw" '
              f'style="animation-delay:{-k * .4:.1f}s"/>')
    for k, (x, y) in enumerate(inner):
        s.add(f'<line class="ln" x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{p["line"]}" '
              f'stroke-opacity=".55" style="animation-delay:{-k * .6:.1f}s"/>'
              f'<circle r="{3 * sc:.1f}" fill="{p["goldHi"]}"><animateMotion dur="2.6s" begin="{k * .45:.2f}s" '
              f'repeatCount="indefinite" path="M{cx} {cy} L{x:.1f} {y:.1f}"/></circle>'
              f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 * sc:.1f}" fill="{p["goldHi"]}" class="pz" '
              f'style="animation-delay:{-k * .5:.1f}s"/>')
        lx = x + (16 if x >= cx else -16) * sc
        s.add(f'<text x="{lx:.1f}" y="{y + 4:.1f}" text-anchor="{"start" if x >= cx else "end"}" '
              f'style="font:500 {max(13 * sc, 11):.0f}px FiraX,\'Fira Code\',monospace" fill="{p["dim"]}">'
              f'{s.t(AGENTS[k])}</text>')
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{30 * sc:.0f}" fill="{p["goldHi"]}" opacity=".15" class="br"/>'
          f'<circle cx="{cx}" cy="{cy}" r="{16 * sc:.0f}" fill="url(#goldS)"/>'
          f'<text x="{cx}" y="{cy + 42 * sc:.0f}" text-anchor="middle" style="font:500 {max(13 * sc, 11):.0f}px '
          f'FiraX,\'Fira Code\',monospace" fill="{p["gold"]}">{s.t("orchestrator")}</text>')


def season_chip(s: Svg, x: float, y: float, text: str, size: int = 12) -> None:
    p = s.p
    w = text_width(text, "FiraX", 500, size, 2) + 44
    h = size + 18
    s.add(f'<g class="fu" style="animation-delay:1.4s"><rect x="{x - w:.0f}" y="{y}" width="{w:.0f}" height="{h}" rx="{h / 2}" '
          f'fill="{p["card"]}" stroke="{p["red"]}" stroke-opacity=".6"/>'
          + snowflake(x - w + 18, y + h / 2, 7, p["red"])
          + f'<text x="{x - w + 32:.0f}" y="{y + h / 2 + size * .37:.1f}" style="font:500 {size}px FiraX,\'Fira Code\',monospace;'
            f'letter-spacing:2px" fill="{p["text"]}">{s.t(text)}</text></g>')


def hero(scheme: str, xmas: bool, mobile: bool) -> str:
    W, H = (800, 724) if mobile else (1200, 420)
    s = Svg(W, H, scheme, [("SyneX", 800), ("InterX", 500), ("InterX", 600), ("FiraX", 500), ("OrbiX", 600)])
    p = s.p
    frame(s)
    if mobile:
        tx, size = 48, 54
        logo(s, tx, 40)
        eyebrow(s, tx, 140, "AGENTIC AI · RESEARCH & ENGINEERING", .2, 17, 3)
        y1, y2 = 218, 292
    else:
        tx, size = 70, 52
        s.add(f'<circle cx="1000" cy="210" r="330" fill="url(#glow)" opacity=".7"/>')
        logo(s, tx, 34)
        eyebrow(s, tx, 132, "AGENTIC AI · RESEARCH & ENGINEERING", .2)
        y1, y2 = 205, 273
    s.add(f'<text x="{tx}" y="{y1}" class="fu" style="animation-delay:.45s;font:800 {size}px SyneX,Syne,sans-serif" '
          f'fill="{p["text"]}">{s.t("Aspiring Agentic")}</text>'
          f'<text x="{tx}" y="{y2}" class="fu" style="animation-delay:.7s;font:800 {size}px SyneX,Syne,sans-serif" '
          f'fill="url(#gold)">{s.t("AI Engineer.")}</text>')
    cur_x = tx + text_width("AI Engineer.", "SyneX", 800, size) + 18
    s.add(f'<rect x="{cur_x:.0f}" y="{y2 - size * .72:.0f}" width="4" height="{size * .78:.0f}" fill="{p["goldHi"]}" '
          f'style="animation:blink 1s steps(1) infinite"/>')
    ry = y2 + 30
    nf, sf, ny, sy = (26, 21, 50, 88) if mobile else (19, 16, 44, 74)
    s.add(f'<rect x="{tx}" y="{ry}" width="56" height="3" rx="1.5" fill="url(#goldS)" class="fu" '
          f'style="animation-delay:1s"/>'
          f'<text x="{tx}" y="{ry + ny}" class="fu" style="animation-delay:1.1s;font:600 {nf}px InterX,Inter,sans-serif" '
          f'fill="{p["text"]}">{s.t("Myo Thant Naing")}</text>'
          f'<text x="{tx}" y="{ry + sy}" class="fu" style="animation-delay:1.25s;font:500 {sf}px InterX,Inter,sans-serif" '
          f'fill="{p["muted"]}">{s.t("LLMs · AI Agents · Multi-Agent Systems · RAG · MCP")}</text>')
    if xmas:
        if mobile:
            s.add(f'<path d="M0 {H - 30} Q200 {H - 56} 400 {H - 34} T800 {H - 38} V{H} H0Z" fill="{p["ground"]}" '
                  f'opacity="{p["groundOp"]}"/>')
            agent_tree(s, 400, 462, .72, labels=True)
            season_chip(s, W - 40, 40, "SEASON'S GREETINGS", 14)
            snow(s, 70, 11)
        else:
            s.add(f'<path d="M640 {H - 26} Q820 {H - 52} 960 {H - 30} T1200 {H - 34} V{H} H640Z" fill="{p["ground"]}" '
                  f'opacity="{p["groundOp"]}"/>')
            agent_tree(s, 965, 100, .92)
            season_chip(s, W - 28, 24, "SEASON'S GREETINGS")
            snow(s, 90, 3)
    else:
        if mobile:
            agent_hub(s, 400, 566, .62)
        else:
            agent_hub(s, 985, 210, .95)
    frame_end(s)
    return s.render("Myo Thant Naing — Aspiring Agentic AI Engineer. LLMs, AI agents, multi-agent systems, RAG and MCP."
                    + (" Christmas edition: the multi-agent system is drawn as a Christmas tree with the orchestrator as its star." if xmas else ""))


# ── STATUS TERMINAL ──────────────────────────────────────────────────────────
STATUS = [
    ("role", "AI Research & Development Engineer Intern"),
    ("studying", "NCC Level 5 Diploma in Computing → BSc (Hons) Computer Science"),
    ("learning", "IBM RAG & Agentic AI · IBM AI Engineering (Coursera)"),
    ("reading", "AI Engineering (Huyen) · Designing Multi-Agent Systems (Dibia)"),
    ("building", "a RAG assistant with its own evaluation harness"),
    ("next", "AZ-900 → AI-900 → AI-102"),
    ("based in", "Japan"),
]


def status(scheme: str, xmas: bool, mobile: bool) -> str:
    rows = STATUS + ([("season", "shipping merry commits into the new year")] if xmas else [])
    if mobile:
        wrapped = [wrap(v, "FiraX", 400, 22, 700) for _, v in rows]
        offs, acc = [], 0
        for lines in wrapped:
            offs.append(acc)
            acc += 48 + 32 * len(lines)
        W, H = 800, 250 + acc + 30
    else:
        W, H = 1200, 196 + len(rows) * 36 + 40
    s = Svg(W, H, scheme, [("FiraX", 400), ("FiraX", 500), ("OrbiX", 600)])
    p = s.p
    s.add(f'<rect width="{W}" height="{H}" rx="22" fill="{p["bg0"]}"/>')
    s.add(f'<rect x="20" y="20" width="{W - 40}" height="{H - 40}" rx="16" fill="{p["term"]}" stroke="{p["border"]}"/>'
          f'<path d="M20 64H{W - 20}" stroke="{p["border"]}"/>')
    for i, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        s.add(f'<circle cx="{48 + i * 22}" cy="42" r="6.5" fill="{c}"/>')
    s.add(f'<text x="{W / 2}" y="47" text-anchor="middle" style="font:500 14px FiraX,\'Fira Code\',monospace" '
          f'fill="{p["muted"]}">{s.t("operator — zsh")}</text>'
          f'<text x="{W - 44}" y="47" text-anchor="end" style="font:600 12px OrbiX,Orbitron,sans-serif;letter-spacing:2px" '
          f'fill="{p["gold"]}">{s.t("MTN.DIGITOSPHERE")}</text>')
    fs = 22 if mobile else 17
    cmd = "agent status --operator johnathanMT"
    x0, y0 = 48, (118 if mobile else 110)
    pw = text_width("$ ", "FiraX", 500, fs)
    cw = text_width(cmd, "FiraX", 400, fs)
    steps = len(cmd)
    vals = ";".join(f"{cw * i / steps:.1f}" for i in range(steps + 1))
    s.defs.append(f'<clipPath id="type"><rect x="{x0 + pw:.1f}" y="{y0 - 24}" width="0" height="34">'
                  f'<animate attributeName="width" values="{vals}" dur="1.7s" begin=".3s" fill="freeze" '
                  f'calcMode="discrete"/></rect></clipPath>')
    s.add(f'<text x="{x0}" y="{y0}" style="font:500 {fs}px FiraX,\'Fira Code\',monospace" fill="{p["green"]}">$</text>'
          f'<text x="{x0 + pw:.1f}" y="{y0}" clip-path="url(#type)" style="font:400 {fs}px FiraX,\'Fira Code\',monospace" '
          f'fill="{p["text"]}">{s.t(cmd)}</text>')
    t0 = 2.1
    y = y0 + (54 if mobile else 46)
    s.add(f'<g class="fu" style="animation-delay:{t0}s"><circle cx="{x0 + 6}" cy="{y - 6}" r="6" fill="{p["green"]}">'
          f'<animate attributeName="opacity" values="1;.35;1" dur="1.6s" repeatCount="indefinite"/></circle>'
          f'<text x="{x0 + 22}" y="{y}" style="font:500 {fs}px FiraX,\'Fira Code\',monospace" fill="{p["green"]}">'
          f'{s.t("online")}</text><text x="{x0 + 22 + text_width("online  ", "FiraX", 500, fs):.0f}" y="{y}" '
          f'style="font:400 {fs}px FiraX,\'Fira Code\',monospace" fill="{p["muted"]}">'
          f'{s.t("plan → act → observe → reflect")}</text></g>')
    for i, (k, v) in enumerate(rows):
        d = t0 + .35 + i * .22
        is_season = k == "season"
        kc = p["red"] if is_season else p["gold"]
        if mobile:
            yk = y + 56 + offs[i]
            vl = "".join(f'<text x="{x0}" y="{yk + 34 + j * 32}" style="font:400 22px FiraX,\'Fira Code\',monospace" '
                         f'fill="{p["text"]}">{s.t(line)}</text>' for j, line in enumerate(wrapped[i]))
            s.add(f'<g class="fu" style="animation-delay:{d:.2f}s"><text x="{x0}" y="{yk}" style="font:500 17px '
                  f'FiraX,\'Fira Code\',monospace;letter-spacing:2px" fill="{kc}">{s.t(k.upper())}</text>{vl}</g>')
            if is_season:
                s.add(snowflake(x0 + text_width(k.upper(), "FiraX", 500, 17, 2) + 18, yk - 6, 8, p["red"],
                                f'class="fu" style="animation-delay:{d:.2f}s"'))
        else:
            yk = y + 44 + i * 36
            dots = "." * (14 - len(k))
            s.add(f'<g class="fu" style="animation-delay:{d:.2f}s"><text x="{x0}" y="{yk}" '
                  f'style="font:500 {fs}px FiraX,\'Fira Code\',monospace" fill="{kc}">{s.t(k)}'
                  f'<tspan fill="{p["border"]}">{s.t(" " + dots + " ")}</tspan></text>'
                  f'<text x="{x0 + text_width("m" * 17, "FiraX", 500, fs):.0f}" y="{yk}" '
                  f'style="font:400 {fs}px FiraX,\'Fira Code\',monospace" fill="{p["text"]}">{s.t(v)}</text></g>')
            if is_season:
                s.add(snowflake(x0 + text_width("m" * 17, "FiraX", 500, fs) + text_width(v, "FiraX", 400, fs) + 20,
                                yk - 6, 8, p["red"], f'class="fu" style="animation-delay:{d:.2f}s"'))
    last = (y + 56 + acc + 10) if mobile else (y + 44 + (len(rows) - 1) * 36 + 40)
    s.add(f'<text x="{x0}" y="{last}" class="fu" style="animation-delay:{t0 + .5 + len(rows) * .22:.2f}s;font:500 {fs}px '
          f'FiraX,\'Fira Code\',monospace" fill="{p["green"]}">$ <tspan fill="{p["goldHi"]}" '
          f'style="animation:blink 1s steps(1) infinite">▌</tspan></text>')
    s.chars.update("▌")
    if xmas:
        s.add(f'<g opacity=".7">')
        snow_clip = f'<clipPath id="term"><rect x="20" y="64" width="{W - 40}" height="{H - 84}" rx="16"/></clipPath>'
        s.defs.append(snow_clip)
        s.add('<g clip-path="url(#term)">')
        snow(s, 34 if mobile else 46, 5)
        s.add("</g></g>")
    alt = "Terminal: agent status for johnathanMT — " + "; ".join(f"{k}: {v}" for k, v in rows)
    return s.render(alt)


# ── AGENT LOOP ───────────────────────────────────────────────────────────────
LOOP = ["Goal", "Plan", "Act", "Observe", "Reflect"]
LOOP_SUB = ["perceive the task", "break it into steps", "call tools · MCP · RAG", "read the results", "critique · retry"]
TEAM = [("Orchestrator", "Splits the goal into tasks, routes them and merges the results"),
        ("Researcher", "Grounds answers with retrieval (RAG) and search"),
        ("Builder", "Writes and runs code through tools and MCP servers"),
        ("Critic", "Evaluates every output and sends weak work back")]


def loop_diagram(s: Svg, cx: float, cy: float, r: float, xmas: bool, fs: int = 15, big: int = 26) -> None:
    p = s.p
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{r + 60}" fill="url(#glow)" opacity=".8"/>'
          f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{p["line"]}" stroke-opacity=".5" stroke-width="1.4" '
          f'class="ln"/>')
    period = 7.5
    path = f"M{cx} {cy - r} A{r} {r} 0 1 1 {cx - .01} {cy - r}"
    tok = p["red"] if xmas else p["goldHi"]
    s.add(f'<circle r="7" fill="{tok}" opacity=".25"><animateMotion dur="{period}s" repeatCount="indefinite" path="{path}"/></circle>'
          f'<circle r="4" fill="{tok}"><animateMotion dur="{period}s" repeatCount="indefinite" path="{path}"/></circle>')
    s.css.append("@keyframes hl{0%,22%,100%{opacity:.25}4%,12%{opacity:1}}")
    for i, name in enumerate(LOOP):
        a = math.radians(-90 + i * 72)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        col = (p["red"], p["green"])[i % 2] if xmas else p["goldHi"]
        s.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="22" fill="{col}" style="animation:hl {period}s linear '
              f'{i * period / 5 - .25:.2f}s infinite;opacity:.25"/>'
              f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="{p["card2"]}" stroke="{col}" stroke-width="2"/>'
              f'<text x="{x:.1f}" y="{y + 5:.1f}" text-anchor="middle" style="font:600 13px OrbiX,Orbitron,sans-serif" '
              f'fill="{p["gold"]}">{i + 1}</text>')
        lx = x + math.cos(a) * 40
        ly = y + math.sin(a) * 34
        anchor = "middle" if abs(math.cos(a)) < .3 else ("start" if math.cos(a) > 0 else "end")
        if i == 0:
            ly -= 12 + (fs - 15)
        s.add(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" style="font:600 {fs + 2}px InterX,Inter,sans-serif" '
              f'fill="{p["text"]}">{s.t(name)}</text>'
              f'<text x="{lx:.1f}" y="{ly + fs + 5:.1f}" text-anchor="{anchor}" style="font:400 {fs - 2}px FiraX,\'Fira Code\','
              f'monospace" fill="{p["dim"]}">{s.t(LOOP_SUB[i])}</text>')
    s.add(f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" style="font:800 {big}px SyneX,Syne,sans-serif" fill="url(#gold)">'
          f'{s.t("agent")}</text><text x="{cx}" y="{cy + big * .8:.0f}" text-anchor="middle" style="font:400 {big // 2}px FiraX,'
          f'\'Fira Code\',monospace" fill="{p["muted"]}">{s.t("while not done:")}</text>')


def team_panel(s: Svg, x: float, y: float, w: float, row_h: float, xmas: bool, desc_size: float = 15,
               name_size: int = 17, head_size: int = 13) -> float:
    p = s.p
    s.add(f'<text x="{x}" y="{y}" style="font:500 {head_size}px FiraX,\'Fira Code\',monospace;letter-spacing:4px" '
          f'fill="{p["gold"]}">{s.t("MULTI-AGENT TEAM")}</text>')
    top = y + 18 + (head_size - 13)
    bus_x = x + 22
    s.add(f'<line x1="{bus_x}" y1="{top + row_h / 2}" x2="{bus_x}" y2="{top + row_h * 3.5}" stroke="{p["line"]}" '
          f'stroke-opacity=".5" class="ln"/>')
    for i in range(1, 4):
        s.add(f'<circle r="3.4" fill="{(p["red"], p["green"], p["goldHi"])[i - 1] if xmas else p["goldHi"]}">'
              f'<animateMotion dur="2.4s" begin="{i * .8:.1f}s" repeatCount="indefinite" '
              f'path="M{bus_x} {top + row_h / 2} L{bus_x} {top + row_h * (i + .5)}"/></circle>')
    while max(text_width(d, "InterX", 400, desc_size) for _, d in TEAM) > w - 44 - 40:
        desc_size -= .5
    gap = (name_size + desc_size) / 2 + 2
    for i, (name, desc) in enumerate(TEAM):
        ry = top + i * row_h
        s.add(f'<g class="fu" style="animation-delay:{.3 + i * .15:.2f}s"><rect x="{x + 44}" y="{ry + 6}" width="{w - 44}" '
              f'height="{row_h - 12}" rx="12" fill="{p["card"]}" stroke="{p["border"]}"/>'
              f'<circle cx="{bus_x}" cy="{ry + row_h / 2}" r="{9 if i == 0 else 6}" fill="{p["card2"]}" '
              f'stroke="{p["goldHi"]}" stroke-width="2"/>'
              f'<text x="{x + 64}" y="{ry + row_h / 2 - gap + name_size * .72:.1f}" style="font:600 {name_size}px InterX,Inter,sans-serif" '
              f'fill="{p["text"]}">{s.t(name)}</text>'
              f'<text x="{x + 64}" y="{ry + row_h / 2 + gap + desc_size * .25:.1f}" style="font:400 {desc_size}px InterX,Inter,sans-serif" '
              f'fill="{p["muted"]}">{s.t(desc)}</text></g>')
    return top + 4 * row_h


def loop(scheme: str, xmas: bool, mobile: bool) -> str:
    W, H = (800, 1100) if mobile else (1200, 540)
    s = Svg(W, H, scheme, [("SyneX", 800), ("InterX", 400), ("InterX", 600), ("FiraX", 400), ("FiraX", 500),
                           ("OrbiX", 600)])
    p = s.p
    frame(s)
    section_head(s, 40, 56, "HOW I BUILD AGENTS", "The agent", "loop")
    if mobile:
        loop_diagram(s, 400, 350, 130, xmas, fs=19, big=34)
        end = team_panel(s, 40, 586, 720, 100, xmas, 19, 23, 17)
        hy = end + 24
    else:
        loop_diagram(s, 330, 318, 122, xmas)
        end = team_panel(s, 620, 140, 540, 78, xmas)
        hy = end + 22
    chip = "human approval before any irreversible action"
    cf = 18 if mobile else 13
    cw = text_width(chip, "FiraX", 400, cf) + 46
    ch = cf + 17
    cx0 = (W - cw) / 2 if mobile else 620 + 44
    s.add(f'<g class="fu" style="animation-delay:1s"><rect x="{cx0:.0f}" y="{hy}" width="{cw:.0f}" height="{ch}" rx="{ch / 2}" '
          f'fill="none" stroke="{p["green"]}" stroke-opacity=".7"/><circle cx="{cx0 + 18:.0f}" cy="{hy + ch / 2}" r="4.5" '
          f'fill="{p["green"]}"/><text x="{cx0 + 32:.0f}" y="{hy + ch / 2 + cf * .36:.1f}" style="font:400 {cf}px FiraX,\'Fira Code\','
          f'monospace" fill="{p["text"]}">{s.t(chip)}</text></g>')
    if xmas:
        snow(s, 60 if mobile else 70, 9)
    frame_end(s)
    return s.render("The agent loop: goal, plan, act (tools, MCP, RAG), observe, reflect — repeated until done. "
                    "Multi-agent team: orchestrator, researcher, builder and critic, with human approval before any "
                    "irreversible action.")


# ── FEATURED BUILDS ──────────────────────────────────────────────────────────
BUILDS = [
    ("myothant.dev", "PORTFOLIO · LIVE",
     "Portfolio and AI lab: an agentic-AI flow demo, algorithm lab, 3D scenes and 7 languages.",
     "React 19 · TypeScript · Three.js · GSAP", "johnathanMT/Myweb"),
    ("Christmas Sky Clock", "IoT · OPEN SOURCE",
     "M5Stack desk clock with live weather, falling snow, a Myanmar calendar and privacy-checked CI.",
     "MicroPython · M5Stack · Open-Meteo", "johnathanMT/x_mas_sky_clock"),
    ("Sein Pan Electronic", "CLIENT · LIVE",
     "Official site for a Yangon TV-repair shop since 1989 — Burmese/English, accessibility-tested.",
     "React 19 · TypeScript · Tailwind · i18next", "johnathanMT/SeinPan-Web"),
    ("Maydarwe Dumpling House", "CLIENT · LIVE",
     "Restaurant site with a real-time 3D dumpling hero, bilingual menu and an ASP.NET Core API.",
     "React · Three.js (R3F) · Vite · .NET", "johnathanMT/Maydarwe-Dumpling-House-Frontend"),
]


def builds(scheme: str, mobile: bool) -> str:
    if mobile:
        W, cw, ch, cols = 800, 720, 256, 1
        tag_fs, name_fs, desc_fs, desc_lh, stack_fs, pill_h = 15, 36, 22, 31, 17, 30
        name_y, desc_y = 102, 146
    else:
        W, cw, ch, cols = 1200, 550, 222, 2
        tag_fs, name_fs, desc_fs, desc_lh, stack_fs, pill_h = 11, 25, 15.5, 22, 13, 24
        name_y, desc_y = 86, 118
    rows = math.ceil(len(BUILDS) / cols)
    H = 140 + rows * (ch + 20) + 20
    s = Svg(W, H, scheme, [("SyneX", 800), ("InterX", 400), ("FiraX", 400), ("FiraX", 500)])
    p = s.p
    frame(s)
    section_head(s, 40, 56, "FEATURED BUILDS", "Things I've", "shipped")
    for i, (name, tag, desc, stack, repo) in enumerate(BUILDS):
        cx = 40 + (i % cols) * (cw + 20)
        cy = 130 + (i // cols) * (ch + 20)
        live = "LIVE" in tag
        s.add(f'<g class="fu" style="animation-delay:{.2 + i * .15:.2f}s">'
              f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="16" fill="{p["card"]}" stroke="{p["border"]}"/>'
              f'<rect x="{cx}" y="{cy + 18}" width="3" height="{ch - 36}" rx="1.5" fill="url(#goldS)" opacity=".85"/>')
        tw = text_width(tag, "FiraX", 500, tag_fs, 2) + 34 + (tag_fs - 11)
        dot = p["green"] if live else p["goldHi"]
        pm = cy + 22 + pill_h / 2
        s.add(f'<rect x="{cx + 24}" y="{cy + 22}" width="{tw:.0f}" height="{pill_h}" rx="{pill_h / 2}" fill="none" '
              f'stroke="{p["border"]}"/><circle cx="{cx + 38}" cy="{pm}" r="4" fill="{dot}">'
              + ('<animate attributeName="opacity" values="1;.3;1" dur="1.8s" repeatCount="indefinite"/>' if live else "")
              + f'</circle><text x="{cx + 49 + (tag_fs - 11) / 2:.0f}" y="{pm + tag_fs * .36:.1f}" style="font:500 {tag_fs}px '
                f'FiraX,\'Fira Code\',monospace;letter-spacing:2px" fill="{p["muted"]}">{s.t(tag)}</text>')
        ts = float(name_fs)
        while text_width(name, "SyneX", 800, ts) > cw - 60:
            ts -= .5
        s.add(f'<text x="{cx + 24}" y="{cy + name_y}" style="font:800 {ts}px SyneX,Syne,sans-serif" fill="{p["text"]}">'
              f'{s.t(name)}</text>')
        lines = wrap(desc, "InterX", 400, desc_fs, cw - 52)
        assert len(lines) <= 2, (name, lines)
        for j, line in enumerate(lines):
            s.add(f'<text x="{cx + 24}" y="{cy + desc_y + j * desc_lh}" style="font:400 {desc_fs}px InterX,Inter,sans-serif" '
                  f'fill="{p["muted"]}">{s.t(line)}</text>')
        s.add(f'<text x="{cx + 24}" y="{cy + ch - 24}" style="font:400 {stack_fs}px FiraX,\'Fira Code\',monospace" '
              f'fill="{p["gold"]}">{s.t(stack)}</text>'
              f'<text x="{cx + cw - 24}" y="{pm + 5:.0f}" text-anchor="end" style="font:400 {stack_fs - 1}px FiraX,\'Fira Code\','
              f'monospace" fill="{p["dim"]}">{s.t("↗")}</text></g>')
    frame_end(s)
    return s.render("Featured builds: " + "; ".join(f"{n} — {d}" for n, _, d, _, _ in BUILDS))


def main() -> None:
    ensure_fonts()
    for theme, xmas in (("default", False), ("christmas", True)):
        d = OUT / theme
        d.mkdir(parents=True, exist_ok=True)
        for scheme in ("dark", "light"):
            for mobile in (False, True):
                m = "-m" if mobile else ""
                (d / f"hero{m}-{scheme}.svg").write_text(hero(scheme, xmas, mobile))
                (d / f"status{m}-{scheme}.svg").write_text(status(scheme, xmas, mobile))
                (d / f"loop{m}-{scheme}.svg").write_text(loop(scheme, xmas, mobile))
    # featured builds are the same all year
    for scheme in ("dark", "light"):
        for mobile in (False, True):
            m = "-m" if mobile else ""
            (ROOT / "assets" / f"builds{m}-{scheme}.svg").write_text(builds(scheme, mobile))
    print("ok")


if __name__ == "__main__":
    main()
