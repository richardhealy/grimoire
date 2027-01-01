# Progress

Status against the pipeline on the grimoire Notion page (12 stages). Checked
against the code on 2026-10-06; Known issues updated on 2027-01-01.

## Pipeline stages

| # | Stage | State | Where |
|---|-------|-------|-------|
| 1 | Ingest and diarise (WhisperX) | Not built. The classifier takes utterances that are already diarised. | |
| 2 | Table-talk stripper | Built and tested | `grimoire/ingest/classifier.py` |
| 3 | Speaker map | Partly built: `classify_transcript` accepts a speaker map, but nothing builds one | `grimoire/ingest/classifier.py` |
| 4 | Beat sheet (human gate) | Not built. `intensity_curve()` gives a starting signal. | |
| 5 | Script with Voice Lock (human gate) | Rewriter, judge and `lock_dialogue` built and tested with fake clients; no human gate | `grimoire/script/voice.py` |
| 6 | Panel plan | `PanelSpec` type and its validation only; nothing turns a script into panels | `grimoire/bible/panel.py` |
| 7 | Prompt compiler | Built and tested (deterministic) | `grimoire/prompt/compiler.py` |
| 8 | Render | Stub renderer writes placeholder PNGs; the Gemini path is written but has never been run | `grimoire/render/stub.py` |
| 9 | Drift gate | Built and tested with fake clients, including negative-block accumulation; the live judge is sent the panel and model sheet as images (since 2026-12-27) | `grimoire/drift/gate.py` |
| 10 | Page layout (SVG) | Six-panel grid and splash built and tested | `grimoire/layout/page.py` |
| 11 | Lettering | Balloon placement and SVG overlay built and tested, following the panel's `negative_space` since 2026-12-30 and refusing a stack that does not fit since 2027-01-01; lettered pages checked in Chrome on 2026-12-14 and 2026-12-30 | `grimoire/letter/balloons.py` |
| 12 | Print export (PDF/X) | Not built | |

There is no entry point that runs the stages end to end: each stage is a
library function.

## Done

- 2026-10-06: the code now lives in a `grimoire/` package. Before, it sat at
  the repo root, so the wheel build failed and the tests only ran in a folder
  named `grimoire`. PyYAML is declared as a dependency, with `llm` and
  `gemini` extras for the live paths. 3 packaging tests added (70 in total).

- 2026-11-09: the drift judge and the voice judge now read their JSON reply
  through `grimoire/llm_reply.py`. Before, both used
  `.lstrip("```json")`, which strips a set of characters rather than a
  prefix, so a reply fenced as ```` ```JSON ````, or with a sentence before
  the JSON, was thrown away as `judge_parse_error`: the drift gate sent a
  clean panel back for re-render (and escalated it after three tries) and
  the voice lock failed a good line. A JSON list as the reply crashed both
  with `AttributeError`; it is now a parse error. 30 tests added (100 in
  total).

- 2026-12-10: the drift gate works out the pass rate over the character's
  own invariant list. Before, it used whatever the judge chose to report,
  so a reply that checked one of Xara's six invariants, as PASS, passed the
  panel. Invariants the judge leaves out are now UNCLEAR ("not reported by
  judge"), matching is loose on case, spacing and bullets, a repeated
  invariant keeps its worst verdict, a FAIL the judge paraphrased still
  blocks the panel, and verdicts are upper-cased (anything else is
  UNCLEAR). Xara's bible had one unquoted invariant
  (`heterochromia: left eye grey, ...`) that YAML read as a mapping, so the
  judge was shown a Python dict; it is quoted now, and
  `CharacterRecord.from_yaml` raises `TypeError` for any invariant that is
  not a string. 11 tests added (111 in total).

- 2026-12-11: the drift gate reads a judge reply whose fields have the
  wrong type instead of crashing or mis-routing. A non-numeric
  `style_adherence` (`"7/10"`) and an `invariant_checks` entry that was not
  an object both crashed `judge_panel`; a `text_contamination` of
  `"false"` escalated a clean panel. Text scores like `"7/10"` are read,
  unreadable ones fall back to 5.0, unreadable contamination flags count as
  contaminated (escalated), and malformed checks are skipped, leaving their
  invariants UNCLEAR. 29 tests added (140 in total).

- 2026-12-14: `composite_lettering` (stage 11) now gives the lettering layer
  the page's SVG namespace. Before, the page was parsed back in with
  ElementTree, so its own elements came out in the SVG namespace (written
  as `ns0:svg`, `ns0:image`), while the balloons were added with no
  namespace. An SVG viewer does not draw elements outside its namespace, so
  a lettered page opened in Chrome showed the panel art and no balloons;
  the existing test only looked for the text in the string. The page is now
  written as plain `<svg xmlns="http://www.w3.org/2000/svg">` markup and the
  balloons render. 4 tests added (144 in total).

- 2026-12-21: README added: what grimoire is and why, the state of each
  stage, install, tests, the live-model environment variables, the code
  layout and known limits. `examples/one_panel.py` runs stages 2, 7, 8
  (stub), 10 and 11 on one panel offline; its output in the README is from
  a real run. Writing it surfaced three limits that are now listed below.

- 2026-12-26: CI and a repo ruff config. `pyproject.toml` lists the ruff
  rules (`E4`, `E7`, `E9`, `F`, `W`, `I`, `UP`, `B`), so `ruff check .`
  no longer takes its rule set from the machine running it. The 51 findings
  under those rules are fixed: unused imports, import order and
  `Optional[...]` annotations, an import in the middle of
  `render/stub.py` and of `tests/test_layout.py`, an unused loop index and
  an `l` variable in `letter/balloons.py`, and unused test variables. Two of
  those variables now back an assertion: adding a drift failure keeps the
  existing negative block, and a RETRY leaves it unchanged. `UtteranceType`
  keeps its `str` mixin (StrEnum would change its `str()` output).
  `.github/workflows/ci.yml` runs ruff 0.17.8, pytest and
  `examples/one_panel.py` on Python 3.12. 144 tests, unchanged in number.

- 2026-12-27: the drift judge is shown the panel it judges. Before, the
  live Anthropic call sent only text: the prompt named the panel's file
  path (`Image: output/p01_01_attempt1.png`) and the model sheet's path,
  and no image went with it, so the vision judge could not see what it was
  scoring and every verdict was a guess. The call now sends the panel as a
  base64 image block, then the first canonical reference as a second image
  when the file exists, then the text, which says which image is which.
  The media type comes from the file's leading bytes (PNG, JPEG, GIF,
  WebP), since renders are saved as `.png` whatever the model returned. A
  missing panel raises `FileNotFoundError` and a file in another format
  `ValueError`, both before any API call. Callable clients (the tests'
  fakes) still get `(system, user)` text. 12 tests added in
  `tests/test_drift_images.py`, one through the real SDK with a mocked
  transport (156 in total).

- 2026-12-30: lettering (stage 11) puts balloons where the panel's
  `negative_space` says. Before, `place_balloons` never read the field and
  always stacked balloons from the top, so a panel composed with "lower
  third clear" had its balloons over the art at the top and the clear area
  left empty. `read_negative_space` now reads the field's position words:
  upper or top stacks from the top as before, lower or bottom ends the
  stack at the panel's bottom with tails pointing up at the speaker,
  middle or centre centres it, and left or right moves balloons whose
  speaker anchor is centre, top or bottom (a left or right speaker anchor
  still wins). Text with no position word reads as top. 26 tests added in
  `tests/test_lettering_negative_space.py` (182 in total); the example's
  page is unchanged byte for byte.

- 2027-01-01: lettering (stage 11) refuses balloons that do not fit their
  panel. Before, `place_balloons` never compared the stack with the
  panel, so five four-line balloons in a six-panel-grid panel (967 px
  tall, a 956 px stack) ran to 992 px from an upper space, over the gutter
  and into the panel below, and started 25 px above the panel from a
  lower one. `lettering_fit_problems(panel)` now checks that the stack
  fits the panel's height less 36 px (`STACK_MARGIN`) at the top and
  bottom and that each balloon fits its width less the side padding, and
  `place_balloons` raises `LetteringOverflowError` (a `ValueError` whose
  `problems` name the panel and the sizes) instead of placing them.
  `composite_lettering` checks every panel before drawing and raises one
  error listing each panel that does not fit. 17 tests added in
  `tests/test_lettering_overflow.py` (199 in total); the example's page is
  unchanged byte for byte.

## Known issues

- Drift gate layer 1 (face-embedding cosine check) is described in
  `drift/gate.py` and has a `COSINE_THRESHOLD` constant but no code; only
  the vision-judge layer runs.
- Lettering reads only the position words in `negative_space`; sizes
  ("third", "quarter") are ignored. A stack that does not fit is refused,
  not shrunk or split, and balloon sizes are estimated from the character
  count rather than measured from the font.
- `.env.example` lists the API keys, but nothing loads a `.env` file
  (`python-dotenv` is in `requirements.txt` and never imported).
- `.gitignore` ignores `*.pdf`, so a dossier PDF under `docs/dossier/` will
  need an exception.
- The Notion page names `gemini-3.1-flash-image` as the target renderer; the
  Gemini path in `render/stub.py` has not been run against the live API.
- The drift judge sends images without resizing them, so a panel over the
  Anthropic API's per-image size limit is refused by the API rather than
  downscaled first. Not yet checked against the live API.
- The voice judge's and drift judge's model calls have only been run
  against fakes and a mocked transport, never the live API.

## Next

1. Dossier.
2. Stage 1, 4, 6 and 12 work, or an end-to-end runner over the stages that
   exist.
