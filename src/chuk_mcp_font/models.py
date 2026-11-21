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

HAMBURGEFONTSIV_GLYPHS: tuple[str, ...] = (
    "H", "a", "m", "b", "u", "r", "g", "e", "f", "o", "n", "t", "s", "i", "v"
)
PHASE_1_GLYPHS: frozenset[str] = frozenset({
    # Phase 0
    "H", "O", "M", "K", "S", "n", "o", "a", "g", "s",
    # Hamburgefontsiv additions
    "i", "v", "t", "u", "r", "m", "b", "e", "f",
    # Phase 1 full — lowercase
    "c", "d", "h", "j", "k", "l", "p", "q", "w", "x", "y", "z",
    # Phase 1 full — uppercase
    "A", "B", "C", "D", "E", "F", "G", "I", "J", "L",
    "N", "P", "Q", "R", "T", "U", "V", "W", "X", "Y", "Z",
    # Phase 1 full — numerals
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    # Phase 1 full — punctuation
    "space", "period", "comma", "hyphen", "colon", "semicolon",
    "exclam", "question", "parenleft", "parenright", "slash",
    "quoteright", "quoteleft", "endash", "emdash",
})

LOWERCASE_COMPLETE: tuple[str, ...] = tuple("abcdefghijklmnopqrstuvwxyz")
UPPERCASE_COMPLETE: tuple[str, ...] = tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
NUMERALS: tuple[str, ...] = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")

GLYPH_CATEGORIES: dict[str, list[str]] = {
    "uppercase": list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
    "lowercase": list("abcdefghijklmnopqrstuvwxyz"),
    "numerals": ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"],
    "punctuation": [
        "space", "period", "comma", "hyphen", "colon", "semicolon",
        "exclam", "question", "parenleft", "parenright", "slash",
        "quoteright", "quoteleft", "endash", "emdash",
    ],
}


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
