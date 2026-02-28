"""Pydantic schemas and domain constants for chuk-mcp-font.

All data shapes (inputs and outputs) and all named constants live here.
No imports from the font library — only pydantic and stdlib.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Visual constants
# ---------------------------------------------------------------------------

CHUK_TEAL: str = "#00B4D8"
BACKGROUND_DARK: str = "#1a1a2e"

# ---------------------------------------------------------------------------
# Domain constants
# ---------------------------------------------------------------------------

PHASE_0_GLYPHS: frozenset[str] = frozenset({"H", "O", "M", "K", "S", "n", "o", "a", "g", "s"})
GLYPH_ORDER: tuple[str, ...] = ("H", "O", "M", "K", "S", "n", "o", "a", "g", "s")
SQAR_MASTERS: tuple[int, ...] = (200, 300, 380, 450, 500)


# ---------------------------------------------------------------------------
# Font metric schemas
# ---------------------------------------------------------------------------


class AxisDef(BaseModel):
    min: float
    max: float
    default: float
    note: Optional[str] = None


class FontInfo(BaseModel):
    family: str
    upm: int
    ascender: int
    descender: int
    cap_height: int
    x_height: int
    x_height_ratio: float
    typo_ascender: int
    typo_descender: int
    win_ascent: int
    win_descent: int
    corner_radius: float


class FontAxes(BaseModel):
    wght: AxisDef
    SQAR: AxisDef
    TRAP: AxisDef
    opsz: AxisDef


class CurrentParams(BaseModel):
    weight: float
    sqar: float
    trap: float
    opsz: float
    n: float
    stroke_width: float
    ink_trap_depth: float
    advance_width: Optional[int] = None


class FontMetrics(BaseModel):
    font: FontInfo
    axes: FontAxes
    current_params: CurrentParams


# ---------------------------------------------------------------------------
# Superellipse schemas
# ---------------------------------------------------------------------------


class BezierSegment(BaseModel):
    p0: tuple[float, float]
    p1: tuple[float, float]
    p2: tuple[float, float]
    p3: tuple[float, float]


class SuperellipseResult(BaseModel):
    sqar: float
    n: float
    k: float
    width: float
    height: float
    segments: list[BezierSegment]
    svg_path: str


# ---------------------------------------------------------------------------
# Compile schemas
# ---------------------------------------------------------------------------


class CompileFontInfo(BaseModel):
    family: str
    style: str
    upm: int


class CompileParams(BaseModel):
    weight: float
    sqar: float
    trap: float
    n: float


class CompileResult(BaseModel):
    ufo_path: str
    glyph_count: int
    glyphs: list[str]
    font_info: CompileFontInfo
    params: CompileParams
