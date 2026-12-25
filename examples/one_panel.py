"""Run the stages that exist on one panel, offline.

Classifies a short transcript, compiles a prompt for one panel of Xara
from the example bible and style, renders it with the stub renderer
(a 1x1 placeholder PNG), lays it out on a six-panel page and letters it.

    python examples/one_panel.py

Writes output/p01_01_attempt1.png and output/page01.svg under the repo
root. With GEMINI_API_KEY set the render goes to the live Gemini path
instead; set CANON_USE_STUB=1 as well to keep it offline.
"""

import asyncio
from pathlib import Path

from grimoire.bible.character import CharacterRecord
from grimoire.bible.panel import BalloonSpec, PanelSpec
from grimoire.bible.style import StyleRecord
from grimoire.ingest.classifier import classify_transcript
from grimoire.layout.page import BLEED_PX, LIVE_PX, layout_six_panel_grid
from grimoire.letter.balloons import composite_lettering
from grimoire.prompt.compiler import compile_prompt
from grimoire.render.stub import render_panel

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"


def main() -> None:
    # Stage 2: strip table talk from an already diarised transcript
    lines = [
        ("DM", "The door creaks open onto a candlelit crypt."),
        ("P1", "I check the sarcophagus for traps."),
        ("P2", "Anyone want pizza after this?"),
        ("P1", "Rolled a 17 on perception."),
        ("P1", "Nobody touches the lid."),
    ]
    transcript = classify_transcript(lines, speaker_map={"P1": "Xara"})
    for u in transcript.utterances:
        print(f"{u.speaker_name:5} {u.utterance_type.value:16} {u.raw_text}")

    # Bible and style records
    xara = CharacterRecord.from_yaml(ROOT / "data/bible/xara/character.yaml")
    style = StyleRecord.from_yaml(ROOT / "data/style/sharran_noir.yaml")

    # Stage 6 is not built, so the panel spec is written by hand
    panel = PanelSpec(
        panel_id="p01_01",
        page=1,
        panel_number=1,
        aspect="3:2",
        cast=[xara.id],
        wardrobe={xara.id: "default"},
        camera="medium_shot",
        staging="Xara crouches beside a stone sarcophagus, one hand raised",
        negative_space="upper left",
        accent_hue="#B4322A",
        balloons=[
            BalloonSpec(speaker=xara.id, anchor="left", order=1, text="Nobody touches the lid.")
        ],
    )
    print("validate:", panel.validate())

    # Stage 7: deterministic prompt
    prompt = compile_prompt(panel, {xara.id: xara}, style)
    print("model:", prompt.model, "| resolution:", prompt.resolution, "| refs:", prompt.estimated_ref_count)
    print("positive starts:", prompt.positive[:90].replace("\n", " "), "...")

    # Stage 8: render (stub unless GEMINI_API_KEY is set)
    result = asyncio.run(render_panel(prompt, OUT))
    print("render:", result.model_used, Path(result.image_path).relative_to(ROOT), result.success)

    # Stages 10 and 11: page layout and lettering
    page = layout_six_panel_grid(1, [(panel, result.image_path)])
    svg = composite_lettering(page.to_svg(), page.panels, BLEED_PX, LIVE_PX)
    (OUT / "page01.svg").write_text(svg)
    print(
        "page svg:", len(svg), "chars,",
        svg.count('class="balloon"'), "balloon,",
        svg.count("<text"), "text lines",
    )


if __name__ == "__main__":
    main()
