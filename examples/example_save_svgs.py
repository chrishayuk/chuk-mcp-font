#!/usr/bin/env python3
"""Save SVGs to disk for viewing in a browser.

Gallery tools (superellipses, comparisons) decode base64 data URIs.
Font view tools (proof glyphs, proof sheets) render SVG documents directly
from the cubic bezier contour data in FontContent.

Output structure:
    output/
        superellipse_sqar200.svg
        superellipse_sqar300.svg
        ...
        sqar_comparison_200.svg  (one per master, side-by-side comparison)
        ...
        glyph_H.svg
        glyph_O.svg
        ...
        proof_sheet_sqar200_w400/  (one SVG per glyph)
            H.svg  O.svg  M.svg  ...

Run with:
    uv run python examples/example_save_svgs.py
    open output/glyph_O.svg
"""

import asyncio
import base64
from pathlib import Path

from chuk_view_schemas.font import FontContent
from chuk_view_schemas.gallery import GalleryContent

from chuk_mcp_font.server import (
    build_proof_glyph,
    build_text_proof,
    compare_axis,
    compare_squareness,
    generate_proof_sheet,
    generate_superellipse,
)

OUTPUT_DIR = Path(__file__).parent / "output"


BACKGROUND_DARK = "#1a1a2e"
CHUK_TEAL = "#00B4D8"


def save_gallery(result: GalleryContent, stem: str) -> list[Path]:
    """Decode all images in a GalleryContent and write them as SVG files."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    for i, item in enumerate(result.items):
        if not item.src.startswith("data:image/svg+xml;base64,"):
            continue
        b64 = item.src.split(",", 1)[1]
        svg = base64.b64decode(b64).decode()

        suffix = f"_{i}" if len(result.items) > 1 else ""
        path = OUTPUT_DIR / f"{stem}{suffix}.svg"
        path.write_text(svg)
        saved.append(path)

    return saved


def render_glyph_svg(glyph: object) -> str:
    """Render a FontGlyph to a standalone SVG document with guide lines."""
    upm = getattr(glyph, "upm", 1000)
    ascender = getattr(glyph, "ascender", 800)
    advance_width = getattr(glyph, "advance_width", 600)
    cap_height = getattr(glyph, "cap_height", 700)
    x_height = getattr(glyph, "x_height", 532)
    contours = getattr(glyph, "contours", [])

    margin = int(advance_width * 0.06)
    view_w = advance_width + margin * 2
    view_h = upm

    def y_screen(y_font: int) -> int:
        return ascender - y_font

    guide = 'stroke="rgba(255,255,255,0.2)" stroke-width="0.8"'
    baseline_guide = 'stroke="rgba(255,255,255,0.4)" stroke-width="1"'

    lines = [
        f'<line x1="{-margin}" y1="{y_screen(0)}" x2="{advance_width + margin}" y2="{y_screen(0)}" {baseline_guide}/>',
        f'<line x1="{-margin}" y1="{y_screen(cap_height)}" x2="{advance_width + margin}" y2="{y_screen(cap_height)}" {guide} stroke-dasharray="3 5"/>',
        f'<line x1="{-margin}" y1="{y_screen(x_height)}" x2="{advance_width + margin}" y2="{y_screen(x_height)}" {guide} stroke-dasharray="3 5"/>',
        f'<line x1="0" y1="0" x2="0" y2="{view_h}" {guide}/>',
        f'<line x1="{advance_width}" y1="0" x2="{advance_width}" y2="{view_h}" {guide}/>',
    ]

    path_els = "\n  ".join(
        f'<path d="{c.d}" fill="{CHUK_TEAL}" fill-opacity="0.9" fill-rule="evenodd"/>'
        for c in contours
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{-margin} 0 {view_w} {view_h}" width="400">\n'
        f'  <rect x="{-margin}" y="0" width="{view_w}" height="{view_h}" fill="{BACKGROUND_DARK}"/>\n'
        f"  {'  '.join(lines)}\n"
        f'  <g transform="translate(0, {ascender}) scale(1, -1)">\n'
        f"  {path_els}\n"
        f"  </g>\n"
        f"</svg>"
    )


def save_font_content(result: FontContent, stem: str) -> list[Path]:
    """Render FontContent glyphs to individual SVG files."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for glyph in result.glyphs:
        svg = render_glyph_svg(glyph)
        suffix = f"_{glyph.name}" if len(result.glyphs) > 1 else ""
        path = OUTPUT_DIR / f"{stem}{suffix}.svg"
        path.write_text(svg)
        saved.append(path)
    return saved


def report(paths: list[Path], label: str) -> None:
    for p in paths:
        print(f"  ✓  {label:<40}  →  output/{p.name}")


async def main() -> None:
    print()
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║          chuk-mcp-font  —  Save SVGs to Disk                        ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print()
    print(f"  Writing SVG files to: {OUTPUT_DIR}/")
    print()

    # ------------------------------------------------------------------
    # Superellipses across the SQAR axis
    # ------------------------------------------------------------------
    print("  Superellipses")
    print("  " + "─" * 60)

    for sqar_val in [200, 300, 380, 450, 500]:
        result = await generate_superellipse(sqar=float(sqar_val))
        paths = save_gallery(result, f"superellipse_sqar{sqar_val}")
        report(paths, f"Superellipse SQAR={sqar_val}")

    # ------------------------------------------------------------------
    # SQAR master comparison (individual images)
    # ------------------------------------------------------------------
    print()
    print("  SQAR comparison masters")
    print("  " + "─" * 60)

    comp = await compare_squareness()
    for i, item in enumerate(comp.items):
        sqar_val = [200, 300, 380, 450, 500][i]
        paths = save_gallery(
            GalleryContent(title=comp.title, items=[item]),
            f"sqar_comparison_{sqar_val}",
        )
        report(paths, f"Comparison SQAR={sqar_val}")

    # ------------------------------------------------------------------
    # Individual proof glyphs — Phase 0 + Phase 1
    # ------------------------------------------------------------------
    print()
    print("  Phase 0 proof glyphs  (SQAR 380 · TRAP 50 · Regular)")
    print("  " + "─" * 60)

    for name in ["H", "O", "M", "K", "S", "n", "o", "a", "g", "s"]:
        result = await build_proof_glyph(name)
        paths = save_font_content(result, f"glyph_{name}")
        report(paths, f"Glyph {name}")

    print()
    print("  Phase 1 proof glyphs  (Hamburgefontsiv additions)")
    print("  " + "─" * 60)

    for name in ["i", "v", "t", "u", "r", "m", "b", "e", "f"]:
        result = await build_proof_glyph(name)
        paths = save_font_content(result, f"glyph_{name}")
        report(paths, f"Glyph {name}")

    # ------------------------------------------------------------------
    # O glyph across SQAR axis
    # ------------------------------------------------------------------
    print()
    print("  O glyph — SQAR axis  (TRAP 0 to isolate shape)")
    print("  " + "─" * 60)

    for sqar_val in [200, 300, 380, 450, 500]:
        result = await build_proof_glyph("O", sqar=float(sqar_val), trap=0.0)
        paths = save_font_content(result, f"glyph_O_sqar{sqar_val}")
        report(paths, f"O  SQAR={sqar_val}")

    # ------------------------------------------------------------------
    # n glyph across TRAP axis
    # ------------------------------------------------------------------
    print()
    print("  n glyph — TRAP axis  (ink trap depth)")
    print("  " + "─" * 60)

    for trap_val in [0, 50, 100]:
        result = await build_proof_glyph("n", trap=float(trap_val))
        paths = save_font_content(result, f"glyph_n_trap{trap_val}")
        report(paths, f"n  TRAP={trap_val}")

    # ------------------------------------------------------------------
    # compare_axis — SQAR progression for n and u (arch glyphs)
    # ------------------------------------------------------------------
    print()
    print("  compare_axis — n + u across SQAR axis")
    print("  " + "─" * 60)

    for glyph_name in ["n", "u"]:
        axis_result = await compare_axis(glyph_name, "sqar")
        paths = save_font_content(axis_result, f"axis_{glyph_name}_sqar")
        for p in paths:
            sqar_tag = p.stem.split("_")[-1]
            print(f"  ✓  {glyph_name} compare_axis SQAR {sqar_tag:<12}  →  output/{p.name}")

    # compare_axis — weight progression for H
    print()
    print("  compare_axis — H across weight axis")
    print("  " + "─" * 60)

    axis_result = await compare_axis("H", "weight")
    paths = save_font_content(axis_result, "axis_H_weight")
    for p in paths:
        print(f"  ✓  H compare_axis weight {p.stem.split('_')[-1]:<10}  →  output/{p.name}")

    # ------------------------------------------------------------------
    # Hamburgefontsiv — full Phase 1 milestone text proof
    # ------------------------------------------------------------------
    print()
    print("  Hamburgefontsiv — Phase 1 milestone text proof")
    print("  " + "─" * 60)

    hamburge = await build_text_proof("Hamburgefontsiv")
    paths = save_font_content(hamburge, "hamburgefontsiv")
    print(f"  ✓  {len(paths)} glyph SVG(s) written  (Hamburgefontsiv)")

    # ------------------------------------------------------------------
    # Proof sheets — axis extremes
    # ------------------------------------------------------------------
    print()
    print("  Proof sheets  (full Phase 0 character set)")
    print("  " + "─" * 60)

    sheet_configs = [
        (200, 400, "sqar200_w400"),
        (380, 400, "sqar380_w400"),
        (380, 700, "sqar380_w700"),
        (500, 400, "sqar500_w400"),
    ]
    for sqar_val, w, tag in sheet_configs:
        result = await generate_proof_sheet(sqar=float(sqar_val), weight=float(w))
        saved = save_font_content(result, f"proof_{tag}")
        print(f"  ✓  Proof sheet SQAR={sqar_val} wght={w}  →  {len(saved)} SVG files")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    all_svgs = sorted(OUTPUT_DIR.glob("*.svg"))
    print()
    print("=" * 70)
    print(f"  {len(all_svgs)} SVG files written to output/")
    print()
    print("  Open in browser:")
    print(f"    open {OUTPUT_DIR}/glyph_O.svg")
    print(f"    open {OUTPUT_DIR}/glyph_i.svg")
    print(f"    open {OUTPUT_DIR}/superellipse_sqar380.svg")
    print(f"    open {OUTPUT_DIR}/sqar_comparison_380.svg")
    print(f"    open {OUTPUT_DIR}/axis_n_sqar_n.svg")
    print(f"    open {OUTPUT_DIR}/hamburgefontsiv_H.svg")
    print("=" * 70)
    print()


if __name__ == "__main__":
    asyncio.run(main())
