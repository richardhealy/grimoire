"""Lettering refuses a balloon stack that does not fit its panel (stage 11).

Before, place_balloons placed the stack wherever negative_space said and
never compared it with the panel's size, so five long balloons in a
six-panel-grid panel (967 px tall) ran to 992 px from the top, over the
gutter and into the panel below, and from a "lower third" space they
started 25 px above the panel.
"""
import pytest

from grimoire.bible.panel import BalloonSpec, PanelSpec
from grimoire.layout.page import (
    BLEED_PX,
    GUTTER_PX,
    LIVE_PX,
    LayoutPanel,
    layout_six_panel_grid,
)
from grimoire.letter.balloons import (
    BALLOON_PADDING_X,
    STACK_MARGIN,
    LetteringOverflowError,
    _balloon_dimensions,
    composite_lettering,
    lettering_fit_problems,
    place_balloons,
)

LINE = "The lid stays shut until the bell has rung three times over the water."
LINE_W, LINE_H = _balloon_dimensions(LINE)


def _spec(negative_space, n, panel_id="p01_01", text=LINE):
    return PanelSpec(
        panel_id=panel_id, page=1, panel_number=1, aspect="3:2",
        cast=["xara_nightwhisper"], wardrobe={}, camera="medium_shot",
        staging="Xara centre", negative_space=negative_space,
        accent_hue="#B4322A",
        balloons=[
            BalloonSpec("xara_nightwhisper", "centre", order=i + 1, text=text)
            for i in range(n)
        ],
    )


def _grid_panel(negative_space, n):
    page = layout_six_panel_grid(1, [(_spec(negative_space, n), "img.png")])
    return page.panels[0]


def _panel(w, h, n, negative_space="upper third"):
    return LayoutPanel(
        panel_spec=_spec(negative_space, n), image_path="img.png",
        x=0, y=0, w=w, h=h,
    )


def _stack_h(n):
    return n * LINE_H + GUTTER_PX * (n - 1)


SPACES = ["upper third", "middle band", "lower third clear"]


# ── The case that ran past the edge ───────────────────────────────────────────

@pytest.mark.parametrize("negative_space", SPACES)
def test_a_stack_taller_than_the_panel_is_refused(negative_space):
    panel = _grid_panel(negative_space, 5)
    assert _stack_h(5) > panel.h - 2 * STACK_MARGIN   # the probe's case

    with pytest.raises(LetteringOverflowError) as exc:
        place_balloons(panel, abs_x=0, abs_y=0)

    message = str(exc.value)
    assert "panel p01_01" in message
    assert "5 balloons" in message
    assert f"{panel.h} px" in message


@pytest.mark.parametrize("negative_space", SPACES)
def test_a_stack_that_fits_lands_inside_the_margins(negative_space):
    panel = _grid_panel(negative_space, 4)
    placed = place_balloons(panel, abs_x=0, abs_y=0)

    assert len(placed) == 4
    top = min(pb.y - pb.height / 2 for pb in placed)
    bottom = max(pb.y + pb.height / 2 for pb in placed)
    assert top >= STACK_MARGIN - 1e-6
    assert bottom <= panel.h - STACK_MARGIN + 1e-6


def test_the_error_is_a_value_error_with_the_problems_listed():
    with pytest.raises(ValueError) as exc:
        place_balloons(_grid_panel("upper third", 5))
    assert isinstance(exc.value, LetteringOverflowError)
    assert len(exc.value.problems) == 1
    assert str(exc.value) == exc.value.problems[0]


# ── The boundary ──────────────────────────────────────────────────────────────

def test_a_stack_exactly_the_room_available_fits():
    h = _stack_h(3) + 2 * STACK_MARGIN
    panel = _panel(900, int(h) + 1, 3)
    assert lettering_fit_problems(panel) == []
    assert len(place_balloons(panel)) == 3


def test_one_pixel_short_is_refused():
    h = _stack_h(3) + 2 * STACK_MARGIN
    panel = _panel(900, int(h) - 1, 3)
    problems = lettering_fit_problems(panel)
    assert len(problems) == 1
    assert "3 balloons" in problems[0]


def test_a_middle_stack_inside_the_panel_but_not_its_margins_is_refused():
    # Centring would keep it inside the panel, with less than STACK_MARGIN
    # at the edges. The margin is the same for every position.
    h = _stack_h(3) + STACK_MARGIN
    panel = _panel(900, int(h), 3, negative_space="middle band")
    with pytest.raises(LetteringOverflowError):
        place_balloons(panel)


# ── What counts ───────────────────────────────────────────────────────────────

def test_no_balloons_fit_any_panel():
    assert lettering_fit_problems(_panel(50, 50, 0)) == []
    assert place_balloons(_panel(50, 50, 0)) == []


def test_balloons_without_text_are_not_counted():
    panel = _grid_panel("upper third", 4)
    panel.panel_spec.balloons += [
        BalloonSpec("kellan", "right", order=5 + i, text="") for i in range(10)
    ]
    assert lettering_fit_problems(panel) == []
    assert len(place_balloons(panel)) == 4


def test_a_balloon_wider_than_the_panel_is_refused():
    narrow = int(LINE_W + 2 * BALLOON_PADDING_X) - 1
    panel = _panel(narrow, 2000, 2)
    problems = lettering_fit_problems(panel)
    assert problems == [
        f"panel p01_01: balloon {i} is {LINE_W:.0f} px wide, "
        f"but the panel has {narrow - 2 * BALLOON_PADDING_X:.0f} px for it"
        for i in (1, 2)
    ]


def test_a_balloon_exactly_the_width_available_fits():
    panel = _panel(int(LINE_W + 2 * BALLOON_PADDING_X) + 1, 2000, 1)
    assert lettering_fit_problems(panel) == []


def test_height_and_width_problems_are_both_reported():
    panel = _panel(int(LINE_W), int(LINE_H), 2)
    problems = lettering_fit_problems(panel)
    assert len(problems) == 3
    assert "2 balloons stack" in problems[0]
    assert "balloon 1 is" in problems[1]
    assert "balloon 2 is" in problems[2]


# ── Compositing a page ────────────────────────────────────────────────────────

def _page(counts):
    specs = [
        (_spec("upper third", n, panel_id=f"p01_0{i + 1}"), "img.png")
        for i, n in enumerate(counts)
    ]
    return layout_six_panel_grid(1, specs)


def test_composite_lists_every_panel_that_does_not_fit():
    page = _page([5, 2, 6])
    with pytest.raises(LetteringOverflowError) as exc:
        composite_lettering(page.to_svg(), page.panels, BLEED_PX, LIVE_PX)

    problems = exc.value.problems
    assert [p.split(":")[0] for p in problems] == ["panel p01_01", "panel p01_03"]
    assert "5 balloons" in problems[0]
    assert "6 balloons" in problems[1]


def test_composite_letters_a_page_whose_panels_all_fit():
    page = _page([4, 2, 1])
    svg = composite_lettering(page.to_svg(), page.panels, BLEED_PX, LIVE_PX)
    assert svg.count('class="balloon"') == 7
