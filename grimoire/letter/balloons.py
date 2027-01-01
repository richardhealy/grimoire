"""
Lettering engine — stage [11] of the pipeline.

Balloons, tails, and captions as SVG vector overlays.
Composited onto the page layout SVG as a separate layer.

Design rules:
- Balloons are SVG; type is real type at print resolution
- Text is editable after the fact — a typo costs nothing
- Reading order is ENFORCED by the 'order' field, never by hope
- Tail anchors to the declared side of the balloon
- Balloons sit in the panel's declared negative space (top, middle or
  bottom, and left or right when the speaker's side does not decide it)
- No text is ever in the rendered image (enforced by the negative block)
- Balloons stay inside their panel: a stack that does not fit is refused
  with LetteringOverflowError, never drawn over the gutter or the next panel
"""
from __future__ import annotations

import re
import textwrap
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from grimoire.bible.panel import BalloonSpec
from grimoire.layout.page import GUTTER_PX, LayoutPanel

BALLOON_FONT = "Komika Title"          # fallback to system sans-serif
BALLOON_FONT_SIZE = 28                 # px at 300 DPI
BALLOON_PADDING_X = 24
BALLOON_PADDING_Y = 18
BALLOON_FILL = "#FFFFFF"
BALLOON_STROKE = "#000000"
BALLOON_STROKE_WIDTH = 3
TAIL_LENGTH = 40
CHARS_PER_LINE = 20
STACK_MARGIN = BALLOON_PADDING_Y * 2   # clear space between the stack and the panel's top or bottom edge
SVG_NS = "http://www.w3.org/2000/svg"


class LetteringOverflowError(ValueError):
    """
    Raised when a panel's balloons do not fit inside it.

    problems holds one line per fault, each naming the panel, in the same
    style as PanelSpec.validate(). The fix belongs upstream: shorter
    dialogue at the script stage or another panel in the plan.
    """

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


@dataclass
class PlacedBalloon:
    balloon_spec: BalloonSpec
    x: float          # centre x
    y: float          # centre y
    width: float
    height: float
    tail_x: float     # tail tip (pointing toward character)
    tail_y: float


def _wrap_text(text: str, chars: int = CHARS_PER_LINE) -> list[str]:
    return textwrap.wrap(text, width=chars) or [""]


def _balloon_dimensions(text: str) -> tuple[float, float]:
    """Estimate balloon width and height from text."""
    lines = _wrap_text(text)
    w = max(len(line) for line in lines) * (BALLOON_FONT_SIZE * 0.55) + 2 * BALLOON_PADDING_X
    h = len(lines) * (BALLOON_FONT_SIZE * 1.3) + 2 * BALLOON_PADDING_Y
    return w, h


_WORD = re.compile(r"[a-z]+")
_VERTICAL = {
    "upper": "top", "top": "top",
    "lower": "bottom", "bottom": "bottom",
    "middle": "middle", "centre": "middle", "center": "middle",
}
_SIDES = {"left", "right"}


def read_negative_space(text: str) -> tuple[str, str | None]:
    """
    Read a panel's free-text negative_space field.

    Returns (vertical, side). vertical is "top", "middle" or "bottom": the
    first of upper/top, lower/bottom or middle/centre/center in the text.
    "centre" counts as middle only when no upper or lower word comes
    before it, so "upper centre" is top. side is "left", "right" or None.
    Text that names no vertical position reads as top, which is where
    balloons went before this field was read.
    """
    words = _WORD.findall(text.lower())
    vertical = next((_VERTICAL[w] for w in words if w in _VERTICAL), "top")
    side = next((w for w in words if w in _SIDES), None)
    return vertical, side


def _sized_balloons(panel: LayoutPanel) -> list[tuple[BalloonSpec, float, float]]:
    """The panel's balloons that have text, in reading order, with (width, height)."""
    ordered = sorted(panel.panel_spec.balloons, key=lambda b: b.order)
    return [(b, *_balloon_dimensions(b.text)) for b in ordered if b.text]


def _stack_height(sized: list[tuple[BalloonSpec, float, float]]) -> float:
    return sum(h for _, _, h in sized) + GUTTER_PX * max(len(sized) - 1, 0)


def lettering_fit_problems(panel: LayoutPanel) -> list[str]:
    """
    Check that a panel's balloons fit inside it. Empty list = they fit.

    The stack, with its gutters, must fit the panel's height less
    STACK_MARGIN at the top and bottom, and each balloon must fit the
    panel's width less BALLOON_PADDING_X on each side. These are the same
    margins place_balloons keeps, so a stack that passes lands inside the
    panel wherever negative_space puts it.
    """
    pid = panel.panel_spec.panel_id
    sized = _sized_balloons(panel)
    problems = []

    stack_h = _stack_height(sized)
    room_h = panel.h - 2 * STACK_MARGIN
    if sized and stack_h > room_h:
        problems.append(
            f"panel {pid}: {len(sized)} balloons stack {stack_h:.0f} px tall, "
            f"but the panel has {room_h:.0f} px for them "
            f"({panel.h} px less {STACK_MARGIN} px top and bottom)"
        )

    room_w = panel.w - 2 * BALLOON_PADDING_X
    for bal, w, _ in sized:
        if w > room_w:
            problems.append(
                f"panel {pid}: balloon {bal.order} is {w:.0f} px wide, "
                f"but the panel has {room_w:.0f} px for it"
            )
    return problems


def place_balloons(
    panel: LayoutPanel,
    abs_x: int = 0,
    abs_y: int = 0,
) -> list[PlacedBalloon]:
    """
    Place balloons for a panel in reading order.

    The stack goes where the panel's negative_space says: from the top
    down, centred on the middle, or ending at the bottom. Reading order
    always runs top to bottom within the stack. A balloon anchored left or
    right goes on its speaker's side; one anchored centre, top or bottom
    takes the side the negative space names, or the panel's centre.
    The tail points down at the speaker from a top or middle stack and up
    from a bottom stack.

    Raises LetteringOverflowError when the balloons do not fit inside the
    panel (see lettering_fit_problems), instead of drawing them past its
    edge.
    """
    problems = lettering_fit_problems(panel)
    if problems:
        raise LetteringOverflowError(problems)

    vertical, side = read_negative_space(panel.panel_spec.negative_space)
    sized = _sized_balloons(panel)
    stack_h = _stack_height(sized)

    if vertical == "bottom":
        y_cursor = abs_y + panel.h - STACK_MARGIN - stack_h
    elif vertical == "middle":
        y_cursor = abs_y + (panel.h - stack_h) / 2
    else:
        y_cursor = abs_y + STACK_MARGIN

    placed = []
    for bal, w, h in sized:
        horizontal = bal.anchor if bal.anchor in _SIDES else side

        if horizontal == "left":
            cx = abs_x + w / 2 + BALLOON_PADDING_X
            tail_x = abs_x + w * 0.3
        elif horizontal == "right":
            cx = abs_x + panel.w - w / 2 - BALLOON_PADDING_X
            tail_x = abs_x + panel.w - w * 0.3
        else:
            cx = abs_x + panel.w / 2
            tail_x = cx

        cy = y_cursor + h / 2
        if vertical == "bottom":
            tail_y = cy - h / 2 - TAIL_LENGTH * 0.6
        else:
            tail_y = cy + h / 2 + TAIL_LENGTH * 0.6

        placed.append(PlacedBalloon(
            balloon_spec=bal,
            x=cx, y=cy,
            width=w, height=h,
            tail_x=tail_x, tail_y=tail_y,
        ))

        y_cursor += h + GUTTER_PX

    return placed


def render_balloon_svg(pb: PlacedBalloon) -> ET.Element:
    """Render a single balloon as an SVG group."""
    g = ET.Element("g", {"class": "balloon"})

    x0 = pb.x - pb.width / 2
    y0 = pb.y - pb.height / 2
    rx = pb.height * 0.4   # rounded corners

    # Tail polygon (simple triangle), from the edge facing the tail tip
    edge_y = pb.y - pb.height / 2 if pb.tail_y < pb.y else pb.y + pb.height / 2
    tail_pts = (
        f"{pb.x - 8},{edge_y} "
        f"{pb.x + 8},{edge_y} "
        f"{pb.tail_x},{pb.tail_y}"
    )
    ET.SubElement(g, "polygon", {
        "points": tail_pts,
        "fill": BALLOON_FILL,
        "stroke": BALLOON_STROKE,
        "stroke-width": str(BALLOON_STROKE_WIDTH),
        "stroke-linejoin": "round",
    })

    # Balloon body (rounded rect)
    ET.SubElement(g, "rect", {
        "x": str(x0), "y": str(y0),
        "width": str(pb.width), "height": str(pb.height),
        "rx": str(rx), "ry": str(rx),
        "fill": BALLOON_FILL,
        "stroke": BALLOON_STROKE,
        "stroke-width": str(BALLOON_STROKE_WIDTH),
    })

    # Text lines
    lines = _wrap_text(pb.balloon_spec.text)
    line_h = BALLOON_FONT_SIZE * 1.3
    text_y0 = pb.y - (len(lines) * line_h) / 2 + BALLOON_FONT_SIZE * 0.8

    for i, line in enumerate(lines):
        t = ET.SubElement(g, "text", {
            "x": str(pb.x),
            "y": str(text_y0 + i * line_h),
            "text-anchor": "middle",
            "font-family": f'"{BALLOON_FONT}", sans-serif',
            "font-size": str(BALLOON_FONT_SIZE),
            "fill": "#000000",
        })
        t.text = line

    return g


def composite_lettering(
    page_svg: str,
    panels: list[LayoutPanel],
    bleed_px: int,
    live_px: int,
) -> str:
    """
    Composite balloon SVG elements onto a page SVG.
    Returns the composited SVG string.

    The balloons are built without a namespace, but the page declares the
    SVG one, and a viewer ignores elements outside it. So the lettering
    layer takes the page's namespace, and the page is written back with
    that namespace as the default (plain <svg>, <g>, not ns0:svg).

    Every panel is checked before anything is drawn, and one
    LetteringOverflowError lists the faults of every panel whose balloons
    do not fit.
    """
    problems = [p for panel in panels for p in lettering_fit_problems(panel)]
    if problems:
        raise LetteringOverflowError(problems)

    root = ET.fromstring(page_svg.split("?>", 1)[-1].strip())
    ns = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""

    live_x = bleed_px + live_px
    live_y = bleed_px + live_px

    letter_group = ET.SubElement(root, "g", {"id": "lettering-layer"})

    for panel_layout in panels:
        abs_x = live_x + panel_layout.x
        abs_y = live_y + panel_layout.y

        placed = place_balloons(panel_layout, abs_x, abs_y)
        for pb in placed:
            balloon_el = render_balloon_svg(pb)
            letter_group.append(balloon_el)

    if ns:
        for el in letter_group.iter():
            if not el.tag.startswith("{"):
                el.tag = f"{{{ns}}}{el.tag}"

    if ns == SVG_NS:
        # tostring's default_namespace option rejects unqualified attributes
        # (x, fill, ...), so map the SVG namespace to no prefix instead.
        ET.register_namespace("", SVG_NS)

    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")
