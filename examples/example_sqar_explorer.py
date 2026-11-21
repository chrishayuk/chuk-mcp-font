#!/usr/bin/env python3
"""SQAR axis explorer — understand the superellipse design space.

The SQAR axis controls squareness via the superellipse exponent n = SQAR / 100.
This demo systematically explores the axis: math properties, visual differences,
and how SQAR interacts with TRAP and weight.

Run with:
    uv run python examples/example_sqar_explorer.py
"""

import asyncio

from chuk_mcp_font.server import (
    build_proof_glyph,
    compare_axis,
    compare_squareness,
    generate_superellipse,
    get_font_metrics,
)


def section(title: str) -> None:
    print()
    print("─" * 70)
    print(f"  {title}")
    print("─" * 70)


async def explore_k_values() -> None:
    """Show how the Bezier approximation k parameter varies with SQAR."""
    section("Bezier k values across the SQAR axis")
    print()
    print(f"  {'SQAR':>6}  {'n':>6}  {'k':>10}  {'error_est':>10}  shape")
    print(f"  {'─' * 6}  {'─' * 6}  {'─' * 10}  {'─' * 10}  {'─' * 20}")

    sqar_labels = {
        200: "pure ellipse (n=2)",
        300: "gentle squircle",
        380: "chrishayuk default",
        450: "sharper corners",
        500: "near-squircle (n=5)",
    }

    for sqar_val in [200, 250, 300, 350, 380, 400, 450, 500]:
        result = await generate_superellipse(sqar=float(sqar_val))
        item = result.items[0]
        # Extract k from the caption: "SQAR 380 · k = 0.9278 · ..."
        k_str = [p for p in (item.caption or "").split("·") if "k =" in p][0]
        k = float(k_str.strip().split("=")[1].strip())
        n = sqar_val / 100
        label = sqar_labels.get(sqar_val, "")
        print(f"  {sqar_val:>6}  {n:>6.1f}  {k:>10.6f}  {'—':>10}  {label}")


async def explore_metrics_across_sqar() -> None:
    """Show how derived metrics change with SQAR (constant weight)."""
    section("Derived font params across SQAR at Regular weight (400)")
    print()
    print(f"  {'SQAR':>6}  {'n':>6}  {'stroke_w':>10}  {'trap_depth':>10}")
    print(f"  {'─' * 6}  {'─' * 6}  {'─' * 10}  {'─' * 10}")

    for sqar_val in [200, 300, 380, 450, 500]:
        m = await get_font_metrics(sqar=float(sqar_val), weight=400.0)
        p = m.data["current_params"]
        print(
            f"  {sqar_val:>6}  {p['n']:>6.2f}  {p['stroke_width']:>10.1f}  {p['ink_trap_depth']:>10.4f}"
        )


async def explore_metrics_across_weight() -> None:
    """Show how stroke_width and ink_trap_depth change with weight."""
    section("Derived font params across weight axis at SQAR 380")
    print()
    print(f"  {'wght':>6}  {'stroke_w':>10}  {'trap_depth':>12}  feel")
    print(f"  {'─' * 6}  {'─' * 10}  {'─' * 12}  {'─' * 20}")

    weight_labels = {
        100: "Thin",
        300: "Light",
        400: "Regular",
        500: "Medium",
        600: "SemiBold",
        700: "Bold",
        800: "ExtraBold",
        900: "Black",
    }

    for w in [100, 300, 400, 500, 600, 700, 800, 900]:
        m = await get_font_metrics(weight=float(w), sqar=380.0)
        p = m.data["current_params"]
        print(
            f"  {w:>6}  {p['stroke_width']:>10.1f}  {p['ink_trap_depth']:>12.4f}  {weight_labels[w]}"
        )


async def explore_sqar_on_glyph_o() -> None:
    """Show SQAR impact on the O glyph — the defining test character."""
    section("SQAR axis on the O glyph  (Regular weight, no ink traps)")
    print()
    print("  The O is the purest test of SQAR: the entire outline is a")
    print("  superellipse. Lower SQAR = rounder (Inter); higher = squarer (Eurostile).")
    print()

    for sqar_val in [200, 300, 380, 450, 500]:
        result = await build_proof_glyph("O", sqar=float(sqar_val), trap=0.0)
        g = result.glyphs[0]
        curves = sum(c.d.count("C") for c in g.contours)
        print(f"  O at SQAR {sqar_val}: {len(g.contours)} contour(s)  {curves}C  adv={g.advance_width}u")


async def explore_sqar_via_compare_axis() -> None:
    """Use compare_axis to see SQAR progression in one call."""
    section("compare_axis — n across SQAR axis  (all 5 masters in one call)")
    print()
    print("  compare_axis renders the same glyph at each axis position, returning")
    print("  one FontGlyph per step. The SQAR value is stored on each glyph object.")
    print()

    result = await compare_axis("n", "sqar")
    for g in result.glyphs:
        curves = sum(c.d.count("C") for c in g.contours)
        lines = sum(c.d.count("L") for c in g.contours)
        print(f"  SQAR {g.sqar:.0f}  {len(g.contours)} contour(s)  {curves}C {lines}L")

    print()
    print("  compare_axis also works on Phase 1 glyphs:")
    result2 = await compare_axis("u", "sqar", steps=3)
    for g in result2.glyphs:
        print(f"  u at SQAR {g.sqar:.0f}: {len(g.contours)} contour(s)")


async def explore_trap_on_glyph_n() -> None:
    """Show TRAP axis impact on n — the character with the most obvious ink traps."""
    section("TRAP axis on the n glyph  (SQAR 380 · Regular weight)")
    print()
    print("  The lowercase n has ink traps where the arch meets the stem.")
    print("  TRAP=0 → clean junction; TRAP=100 → maximum notch depth.")
    print()

    for trap_val in [0, 25, 50, 75, 100]:
        m = await get_font_metrics(trap=float(trap_val), sqar=380.0, weight=400.0)
        depth = m.data["current_params"]["ink_trap_depth"]
        result = await build_proof_glyph("n", sqar=380.0, trap=float(trap_val))
        g = result.glyphs[0]
        print(f"  n at TRAP {trap_val:>3}: depth={depth:.3f}u  {len(g.contours)} contour(s)")


async def compare_reference_fonts() -> None:
    """Compare chrishayuk SQAR values against reference typeface aesthetics."""
    section("Reference comparison  (approximate equivalents)")
    print()
    reference = [
        (200, "Helvetica / Arial", "standard ellipse, purely circular arcs"),
        (250, "Inter / DM Sans", "slightly softened corners"),
        (300, "Gill Sans", "gentle squircle tension"),
        (380, "chrishayuk sans (default)", "n=3.8, the signature exponent"),
        (420, "SF Pro / -apple-system", "Apple's squircle territory"),
        (450, "Nunito / Rounded", "pronounced squircle"),
        (500, "Eurostile / Bank Gothic", "maximum squircle, near-rectangular"),
    ]
    for sqar_val, name, note in reference:
        n = sqar_val / 100
        print(f"  SQAR {sqar_val:3d}  n={n:.1f}   {name}")
        print(f"         {' ' * 8}  {note}")
        print()


async def main() -> None:
    print()
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║          chuk-mcp-font  —  SQAR Axis Explorer                       ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print()
    print("  The SQAR axis controls superellipse exponent: n = SQAR / 100")
    print("  Range: 200 (n=2.0, pure ellipse) → 500 (n=5.0, near-squircle)")

    await explore_k_values()
    await explore_metrics_across_sqar()
    await explore_metrics_across_weight()
    await explore_sqar_on_glyph_o()
    await explore_sqar_via_compare_axis()
    await explore_trap_on_glyph_n()
    await compare_reference_fonts()

    # Summary: compare_squareness gallery
    section("Summary: compare_squareness  (all 5 masters)")
    comp = await compare_squareness()
    print(f"  Gallery: {comp.title}")
    for item in comp.items:
        print(f"    {item.title:10s}  {item.caption}")

    print()
    print("=" * 70)
    print("  SQAR explorer completed.")
    print("=" * 70)
    print()


if __name__ == "__main__":
    asyncio.run(main())
