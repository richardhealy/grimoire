# grimoire

A character-locked comic generator for tabletop sessions: it takes a D&D
transcript and works towards lettered comic pages in which each character
looks and sounds the same on every page.

The idea behind it is to treat consistency as data. A character is a
versioned record (the "bible") with a fixed list of visual invariants, a
descriptor block that goes into every image prompt word for word, a negative
block and a voice card. A rendered panel that drifts from the record is
treated like a failed build: a judge checks every invariant, the panel is
re-rendered or sent to a person, and confirmed failures are written back
into the character's negative block.

Two locks do the work:

| Lock | What it protects | Enforced by |
|------|------------------|-------------|
| Visual identity | face, hair, build, costume, palette, art style | descriptor block, negative block, drift gate |
| Voice | diction, cadence, vocabulary, things the character never says | voice card, rewriter, voice judge |

## Status

grimoire is a prototype. Most stages exist as library functions with tests,
but there is no command or runner that takes a transcript to a finished page.
The full stage-by-stage state is in [PROGRESS.md](PROGRESS.md); in short:

| # | Stage | State |
|---|-------|-------|
| 1 | Ingest and diarise (WhisperX) | Not built: the classifier expects diarised `(speaker, text)` pairs |
| 2 | Table-talk stripper | Built (rules only) |
| 3 | Speaker map | Accepted by the classifier, nothing builds one |
| 4 | Beat sheet | Not built; `intensity_curve()` gives a starting signal |
| 5 | Script with Voice Lock | Rewriter, judge and `lock_dialogue` built; no human gate |
| 6 | Panel plan | Only the `PanelSpec` type and its validation |
| 7 | Prompt compiler | Built, deterministic |
| 8 | Render | Stub writes a placeholder PNG; the Gemini path has never been run |
| 9 | Drift gate | Built (layer 2, the vision judge) |
| 10 | Page layout | Six-panel grid and splash page as SVG |
| 11 | Lettering | Balloons and tails as an SVG overlay, placed in the panel's declared negative space; balloons that do not fit the panel are refused with `LetteringOverflowError` |
| 12 | Print export (PDF/X) | Not built |

## Install

Python 3.12 or later.

```bash
uv venv --python 3.12
uv pip install -e . pytest pytest-asyncio
```

or with plain pip:

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -e . pytest pytest-asyncio
```

The base install only needs PyYAML. Two extras add the live paths:

- `pip install -e ".[llm]"` adds `anthropic` for the voice rewriter, voice
  judge and drift judge.
- `pip install -e ".[gemini]"` adds `google-generativeai` for live image
  rendering.

## Run the tests

```bash
pytest
```

199 tests, a few seconds, no network and no API keys: every LLM call in the
tests goes through a fake client (one test drives the real Anthropic SDK
against a mocked HTTP transport).

Lint with `ruff check .`. The rule set is in `pyproject.toml`, so the result
does not depend on a ruff config on your machine. CI
(`.github/workflows/ci.yml`) runs ruff 0.17.8, the tests and
`examples/one_panel.py` on every push to main and every pull request.

## Try it

`examples/one_panel.py` runs the stages that exist on one panel of the
example character, Xara, entirely offline:

```bash
python examples/one_panel.py
```

```
DM    DM_NARRATION     The door creaks open onto a candlelit crypt.
Xara  DECLARED_ACTION  I check the sarcophagus for traps.
P2    TABLE_TALK       Anyone want pizza after this?
Xara  MECHANICS        Rolled a 17 on perception.
Xara  IN_CHARACTER     Nobody touches the lid.
validate: []
model: gemini-3.1-flash-image | resolution: 4K | refs: 1
positive starts: European graphic-novel style, heavy ink linework with a confident brush weight, limited fl ...
render: stub output/p01_01_attempt1.png True
page svg: 1903 chars, 1 balloon, 2 text lines
```

It classifies a five-line transcript, loads the bible and style from
`data/`, compiles the prompt, writes a placeholder PNG with the stub
renderer, lays the panel out on a six-panel page and letters it. The page is
written to `output/page01.svg` (open it in a browser to see the balloon).
The panel spec is written by hand, because stage 6 does not exist yet.

## Live models

The live paths read their settings from the environment. `.env.example`
lists them, but nothing loads a `.env` file, so export them in the shell:

| Variable | Used by | Default |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | voice rewriter, voice judge, drift judge, when no `llm_client` is passed | none |
| `LLM_MODEL` | the same three calls | `claude-sonnet-4-6` |
| `GEMINI_API_KEY` | `render_panel`: when set, it calls Gemini instead of the stub | unset (stub) |
| `CANON_USE_STUB` | forces the stub even with `GEMINI_API_KEY` set | unset |

The image model comes from the style record's `render_config.model`
(`gemini-3.1-flash-image` when the YAML does not set one).

The drift judge is sent the rendered panel as an image, and the character's
first canonical reference (`visual.refs.canonical[0]` in the bible) as a
second image when that file exists; paths are read relative to the working
directory. The image format is read from the file's first bytes (PNG, JPEG,
GIF or WebP). A panel that is missing or is not one of those formats raises
before any API call. Passing your own callable as `llm_client` gets the text
prompt only, as `(system, user)`.

## Layout

```
grimoire/
  bible/       character, style and panel records (character.py, style.py, panel.py)
  ingest/      transcript classifier, stage 2 (classifier.py)
  script/      voice rewriter, judge and lock_dialogue, stage 5 (voice.py)
  prompt/      deterministic prompt compiler, stage 7 (compiler.py)
  render/      renderer interface: stub and Gemini path, stage 8 (stub.py)
  drift/       drift gate and negative-block accumulation, stage 9 (gate.py)
  layout/      SVG page layout at print size, stage 10 (page.py)
  letter/      balloon placement and SVG lettering, stage 11 (balloons.py)
  llm_reply.py reads JSON out of judge replies (fenced, with prose, or bare)
data/          example bible (Xara Nightwhisper) and style (Sharran noir)
examples/      one_panel.py
tests/         pytest suite
```

## Known limits

- No end-to-end runner and no CLI. Each stage is called from Python.
- Stages 1, 4 and 12 are missing and stage 6 is only a type (see the table
  above).
- The classifier is rules only. Anything no rule matches is labelled
  `IN_CHARACTER` with `classified_by="default"`; there is no LLM pass for
  those lines yet.
- The drift gate's first layer (a face-embedding cosine check) is described
  in `drift/gate.py` and has a `COSINE_THRESHOLD` constant, but is not
  implemented. Only the vision-judge layer runs.
- The Gemini render path has not been run against the live API, and the
  stub's placeholder is a 1x1 white PNG.
- The page SVG links each panel image by the path it was given; it does not
  embed the images.
- The drift judge sends images as they are, without resizing, so a panel
  over the Anthropic API's per-image size limit is refused by the API. The
  example bible's reference images (`refs/xara/...`) are not in the repo, so
  with it the judge sees the panel and no model sheet.
- Lettering reads only the position words in the panel's `negative_space`
  field (upper or top, middle or centre, lower or bottom, left, right).
  Sizes such as "third" or "quarter" are ignored and text with no position
  word is read as top. Balloons that do not fit inside the panel (with
  36 px clear at the top and bottom) are refused with
  `LetteringOverflowError`, which names the panel and the sizes; nothing
  shrinks the type or moves text to another panel, so the dialogue has to
  be cut or the panel split by hand.
- Balloon sizes are estimated from the character count (0.55 of the font
  size per character), not measured from the font, so text set in a wider
  font can come out larger than the fit check allowed for.
- `data/` is not part of the wheel; every loader takes a path.

## Docs

- [PROGRESS.md](PROGRESS.md): stage-by-stage state, known issues and what is
  next.
- [CHANGELOG.md](CHANGELOG.md): what changed and when.
- There is no `docs/` folder or project dossier yet; the dossier is on the
  list in PROGRESS.md.
