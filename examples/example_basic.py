#!/usr/bin/env python3
"""Basic example — call all chuk-mcp-font tools directly.

Demonstrates how to use each tool programmatically without going through
the MCP protocol. Tools return Pydantic view-schema models, so you get
type-safe access to every field.

Run with:
    uv run python examples/example_basic.py
"""

import asyncio

from chuk_mcp_font.server import (
    build_proof_glyph,
    build_text_proof,
    compare_squareness,
    compile_to_ufo,
    generate_proof_sheet,
    generate_superellipse,
    get_font_metrics,
)


def divider(title: str) -> None:
    print()
    print("=" * 70)
    print(f"  {title}")
    print("=" * 70)


def gallery_summary(result) -> None:  # type: ignore[no-untyped-def]
    """Print a compact summary of a GalleryContent result."""
    print(f"  Gallery: {len(result.items)} image(s) — {result.title!r}")
    for item in result.items:
        caption = f" · {item.caption}" if item.caption else ""
        print(f"    [{item.title}]{caption}")


async def main() -> None:
    print()
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║               chuk-mcp-font  —  Basic Examples                      ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")

    # ------------------------------------------------------------------
    # 1. Font metrics
    # ------------------------------------------------------------------
    divider("1 · get_font_metrics  (default Regular 400 · SQAR 380)")
    metrics = await get_font_metrics()
    font = metrics.data["font"]
    axes = metrics.data["axes"]
    params = metrics.data["current_params"]

    print(f"  Family:       {font['family']}")
    print(f"  UPM:          {font['upm']}")
    print(f"  Ascender:     {font['ascender']}  Descender: {font['descender']}")
    print(
        f"  Cap-height:   {font['cap_height']}  x-height: {font['x_height']}  (ratio {font['x_height_ratio']:.4f})"
    )
    print()
    print(
        f"  SQAR axis:    {axes['SQAR']['min']}–{axes['SQAR']['max']}  default {axes['SQAR']['default']}"
    )
    print(
        f"  TRAP axis:    {axes['TRAP']['min']}–{axes['TRAP']['max']}  default {axes['TRAP']['default']}"
    )
    print()
    print(f"  n (exponent): {params['n']}")
    print(f"  stroke_width: {params['stroke_width']}")
    print(f"  ink_trap_depth: {params['ink_trap_depth']}")

    # ------------------------------------------------------------------
    # 2. Font metrics at a heavier weight
    # ------------------------------------------------------------------
    divider("2 · get_font_metrics  (Bold 700 · SQAR 450 · TRAP 80)")
    bold = await get_font_metrics(weight=700.0, sqar=450.0, trap=80.0)
    p = bold.data["current_params"]
    print(
        f"  n = {p['n']}  stroke_width = {p['stroke_width']}  ink_trap_depth = {p['ink_trap_depth']}"
    )

    # ------------------------------------------------------------------
    # 3. Superellipse at default SQAR
    # ------------------------------------------------------------------
    divider("3 · generate_superellipse  (SQAR 380 — chrishayuk default)")
    se = await generate_superellipse(sqar=380.0)
    gallery_summary(se)

    # ------------------------------------------------------------------
    # 4. Superellipse across the axis range
    # ------------------------------------------------------------------
    divider("4 · generate_superellipse  (SQAR 200 → 500)")
    for sqar_val in [200, 300, 380, 450, 500]:
        result = await generate_superellipse(sqar=float(sqar_val))
        item = result.items[0]
        print(f"  SQAR {sqar_val:3d}  {item.title:10s}  {item.caption}")

    # ------------------------------------------------------------------
    # 5. Compare squareness
    # ------------------------------------------------------------------
    divider("5 · compare_squareness  (all 5 SQAR masters side by side)")
    comp = await compare_squareness()
    gallery_summary(comp)

    # ------------------------------------------------------------------
    # 6. Proof glyph — O
    # ------------------------------------------------------------------
    divider("6 · build_proof_glyph  (O — the defining character)")
    glyph_O = await build_proof_glyph("O")
    g = glyph_O.glyphs[0]
    print(f"  FontContent: 1 glyph — {glyph_O.title!r}")
    print(f"  [{g.name}]  advance={g.advance_width}u  contours={len(g.contours)}")
    # Measure the path data size as a proxy for glyph complexity
    total_chars = sum(len(c.d) for c in g.contours)
    print(f"  Path data: {total_chars:,} chars across {len(g.contours)} contour(s)")

    # ------------------------------------------------------------------
    # 7. Proof glyph — all Phase 0 characters
    # ------------------------------------------------------------------
    divider("7 · build_proof_glyph  (all Phase 0 characters)")
    for name in ["H", "O", "M", "K", "S", "n", "o", "a", "g", "s"]:
        result = await build_proof_glyph(name)
        g = result.glyphs[0]
        curves = sum(c.d.count("C") for c in g.contours)
        lines = sum(c.d.count("L") for c in g.contours)
        print(f"  {name}  w={g.advance_width}u  {len(g.contours)} contour(s)  {curves}C {lines}L")

    # ------------------------------------------------------------------
    # 8. Text proof — word-level spacing and context
    # ------------------------------------------------------------------
    divider("8 · build_text_proof  (word rendering)")
    words = ["Hans", "Hangs", "Song", "Moan"]
    for word in words:
        result = await build_text_proof(word)
        names = [g.name for g in result.glyphs]
        widths = [g.advance_width for g in result.glyphs]
        total = sum(widths)
        print(f"  {word!r:10s}  glyphs={names}  total width={total}u")

    divider("8b · build_text_proof  (axis variation on a word)")
    for sqar_val in [200, 380, 500]:
        result = await build_text_proof("Song", sqar=float(sqar_val))
        total = sum(g.advance_width for g in result.glyphs)
        print(f"  SQAR {sqar_val}  {result.title!r}  total width={total}u")

    # ------------------------------------------------------------------
    # 9. Proof sheet
    # ------------------------------------------------------------------
    divider("9 · generate_proof_sheet  (all Phase 0 glyphs in one font view)")
    sheet = await generate_proof_sheet()
    print(f"  {sheet.title}")
    print(f"  Glyphs: {len(sheet.glyphs)}")
    widths = [g.advance_width for g in sheet.glyphs]
    print(f"  Advance widths: {widths}")
    print(f"  Average: {sum(widths) / len(widths):.0f}u")

    # ------------------------------------------------------------------
    # 10. Proof sheet — sqar master comparison
    # ------------------------------------------------------------------
    divider("10 · generate_proof_sheet  (SQAR 200 vs 380 vs 500)")
    for sqar_val in [200, 380, 500]:
        result = await generate_proof_sheet(sqar=float(sqar_val))
        print(f"  SQAR {sqar_val}: {result.title}")

    # ------------------------------------------------------------------
    # 11. Compile to UFO (uses a temp dir)
    # ------------------------------------------------------------------
    divider("11 · compile_to_ufo  (Regular 400 · SQAR 380)")
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        compiled = await compile_to_ufo(output_dir=tmp)

    print(f"  Title:  {compiled.title}")
    print(f"  Subtitle: {compiled.subtitle}")
    print()
    for field in compiled.fields:
        print(f"  {field.label:<20} {field.value}")

    # ------------------------------------------------------------------
    print()
    print("=" * 70)
    print("  All examples completed successfully.")
    print("=" * 70)
    print()


if __name__ == "__main__":
    asyncio.run(main())
