"""Lettering follows the panel's negative_space field (stage 11).

Before, balloons were always stacked from the top of the panel, so a panel
composed with "lower third clear" got its balloons over the art at the top
and the clear area at the bottom stayed empty.
"""
import xml.etree.ElementTree as ET

import pytest

from grimoire.bible.panel import BalloonSpec, PanelSpec
from grimoire.layout.page import BLEED_PX, LIVE_PX, LayoutPanel, layout_six_panel_grid
from grimoire.letter.balloons import (
    composite_lettering,
    place_balloons,
    read_negative_space,
)

SVG_NS = "http://www.w3.org/2000/svg"
W, H = 600, 900


def _panel(negative_space, balloons):
    spec = PanelSpec(
        panel_id="p01_01", page=1, panel_number=1, aspect="2:3",
        cast=["xara_nightwhisper"], wardrobe={}, camera="medium_shot",
        staging="Xara centre", negative_space=negative_space,
        accent_hue="#B4322A", balloons=balloons,
    )
    return LayoutPanel(panel_spec=spec, image_path="img.png", x=0, y=0, w=W, h=H)


def _two(anchor_a="left", anchor_b="right"):
    return [
        BalloonSpec("xara_nightwhisper", anchor_a, order=1, text="Nobody touches the lid."),
        BalloonSpec("kellan", anchor_b, order=2, text="Why not?"),
    ]


def _top(pb):
    return pb.y - pb.height / 2


def _bottom(pb):
    return pb.y + pb.height / 2


# ── Reading the field ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("text, expected", [
    ("upper third", ("top", None)),
    ("top quarter clear sky for balloon", ("top", None)),
    ("upper left", ("top", "left")),
    ("lower third clear", ("bottom", None)),
    ("Bottom-right corner", ("bottom", "right")),
    ("LOWER LEFT", ("bottom", "left")),
    ("middle band", ("middle", None)),
    ("centre right", ("middle", "right")),
    ("center", ("middle", None)),
    ("upper centre", ("top", None)),
    ("", ("top", None)),
    ("clear sky", ("top", None)),
])
def test_read_negative_space(text, expected):
    assert read_negative_space(text) == expected


def test_read_negative_space_first_vertical_word_wins():
    assert read_negative_space("lower third, not the upper") == ("bottom", None)


def test_words_inside_other_words_do_not_count():
    # "topple" and "bottomless" are not "top" and "bottom"
    assert read_negative_space("bottomless pit, figures topple") == ("top", None)


# ── Vertical placement ────────────────────────────────────────────────────────

def test_upper_space_stacks_from_the_top_as_before():
    placed = place_balloons(_panel("upper third", _two()), abs_x=0, abs_y=0)
    assert _top(placed[0]) < H / 3
    assert placed[0].y < placed[1].y


def test_lower_space_puts_balloons_in_the_bottom_of_the_panel():
    placed = place_balloons(_panel("lower third clear", _two()), abs_x=0, abs_y=0)
    assert all(_top(pb) > H / 2 for pb in placed)
    assert all(_bottom(pb) <= H for pb in placed)


def test_lower_space_keeps_reading_order_top_to_bottom():
    placed = place_balloons(_panel("lower third", _two()), abs_x=0, abs_y=0)
    assert [pb.balloon_spec.order for pb in placed] == [1, 2]
    assert _bottom(placed[0]) < _top(placed[1])


def test_lower_space_tail_points_up_at_the_speaker():
    placed = place_balloons(_panel("lower third", _two()), abs_x=0, abs_y=0)
    for pb in placed:
        assert pb.tail_y < _top(pb)


def test_upper_space_tail_points_down_at_the_speaker():
    placed = place_balloons(_panel("upper third", _two()), abs_x=0, abs_y=0)
    for pb in placed:
        assert pb.tail_y > _bottom(pb)


def test_middle_space_centres_the_stack():
    placed = place_balloons(_panel("middle band", _two()), abs_x=0, abs_y=0)
    stack_top, stack_bottom = _top(placed[0]), _bottom(placed[-1])
    assert abs((stack_top + stack_bottom) / 2 - H / 2) < 1


def test_lower_space_offsets_by_the_panel_position():
    panel = _panel("lower third", _two())
    here = place_balloons(panel, abs_x=0, abs_y=0)
    moved = place_balloons(panel, abs_x=50, abs_y=1000)
    for a, b in zip(here, moved, strict=True):
        assert b.y - a.y == pytest.approx(1000)
        assert b.x - a.x == pytest.approx(50)


# ── Horizontal placement ──────────────────────────────────────────────────────

def test_side_in_negative_space_moves_a_centre_anchored_balloon():
    balloons = [BalloonSpec("xara_nightwhisper", "centre", order=1, text="Down here.")]
    left = place_balloons(_panel("upper left", balloons), abs_x=0, abs_y=0)[0]
    right = place_balloons(_panel("lower right", balloons), abs_x=0, abs_y=0)[0]
    assert left.x < W / 2
    assert right.x > W / 2


def test_speaker_side_wins_over_the_negative_space_side():
    balloons = [BalloonSpec("kellan", "right", order=1, text="Why not?")]
    pb = place_balloons(_panel("upper left", balloons), abs_x=0, abs_y=0)[0]
    assert pb.x > W / 2


def test_centre_anchor_with_no_side_stays_centred():
    balloons = [BalloonSpec("xara_nightwhisper", "centre", order=1, text="Down here.")]
    pb = place_balloons(_panel("lower third", balloons), abs_x=0, abs_y=0)[0]
    assert pb.x == W / 2


# ── Rendered SVG ──────────────────────────────────────────────────────────────

def _tail_points(negative_space):
    spec = _panel(negative_space, _two()).panel_spec
    page = layout_six_panel_grid(1, [(spec, "img.png")])
    root = ET.fromstring(composite_lettering(page.to_svg(), page.panels, BLEED_PX, LIVE_PX).split("?>", 1)[1])
    balloon = root.find(f".//{{{SVG_NS}}}g[@class='balloon']")
    rect = balloon.find(f"{{{SVG_NS}}}rect")
    pts = [tuple(map(float, p.split(","))) for p in balloon.find(f"{{{SVG_NS}}}polygon").get("points").split()]
    top = float(rect.get("y"))
    return pts, top, top + float(rect.get("height"))


def test_svg_tail_leaves_the_top_edge_for_a_lower_balloon():
    (a, b, tip), top, _ = _tail_points("lower third")
    assert a[1] == pytest.approx(top) and b[1] == pytest.approx(top)
    assert tip[1] < top


def test_svg_tail_leaves_the_bottom_edge_for_an_upper_balloon():
    (a, b, tip), _, bottom = _tail_points("upper third")
    assert a[1] == pytest.approx(bottom) and b[1] == pytest.approx(bottom)
    assert tip[1] > bottom
