# Changelog

## 2027-01-01

### Fixed

- Lettering (stage 11) no longer draws balloons past the edge of their
  panel. `place_balloons` used to place the stack without comparing it
  with the panel, so a panel with more dialogue than room had its balloons
  run over the gutter into the next panel (from a top or middle space) or
  above the panel (from a bottom space). It now raises
  `LetteringOverflowError` instead.

### Added

- `lettering_fit_problems(panel)` in `grimoire/letter/balloons.py` returns
  one line per fault (stack too tall, balloon too wide), naming the panel
  and the sizes, or an empty list when the balloons fit.
- `LetteringOverflowError`, a `ValueError` with a `problems` list.
- `STACK_MARGIN` (36 px), the clear space kept between the stack and the
  panel's top or bottom edge, which placement already used.

### Changed

- `composite_lettering` checks every panel before drawing anything and
  raises one `LetteringOverflowError` listing every panel that does not
  fit.
- A middle stack that fitted inside the panel with less than 36 px at its
  top and bottom used to be drawn; it is now refused like the top and
  bottom cases.

## 2026-12-30

### Fixed

- Lettering (stage 11) now follows the panel's `negative_space` field.
  `place_balloons` used to ignore it and always stack balloons from the top
  of the panel, so a panel drawn with "lower third clear" was lettered over
  the art at the top. A lower or bottom space now ends the stack at the
  panel's bottom with the tails pointing up, a middle or centre space
  centres it, and an upper or top space (or text with no position word)
  stacks from the top as before.

### Added

- `read_negative_space(text)` in `grimoire/letter/balloons.py` returns the
  vertical position (`top`, `middle` or `bottom`) and side (`left`,
  `right` or `None`) named in a `negative_space` string.

### Changed

- A balloon anchored centre, top or bottom takes the side named in
  `negative_space` ("upper left", "lower right"); left and right speaker
  anchors are unchanged.
- The tail is drawn from the balloon edge that faces its tip, so a tail
  pointing up leaves the top edge.

## 2026-12-27

### Fixed

- The drift gate's live judge (stage 9) is now shown the panel. The
  Anthropic call used to send text only, naming the panel's file path and
  the model sheet's path, so the vision model never received either image
  and its verdicts were guesses. `judge_panel` now sends the panel as a
  base64 image block and the character's first canonical reference as a
  second one when that file exists, before the text prompt. The media type
  is read from the file's leading bytes (PNG, JPEG, GIF or WebP).

### Changed

- `judge_panel` with the Anthropic client raises `FileNotFoundError` when
  the panel image does not exist and `ValueError` when it is not one of
  those four formats, before any API call. Callable clients still receive
  the text prompt as `(system, user)` and are not affected.
- The judge's prompt reads `Panel image: <path> (attached as image 1)` and
  `Model sheet: <path> (attached as image 2)`, or `Model sheet: not
  available` when the reference file does not exist (before, it printed the
  path either way).

## 2026-12-26

### Added

- CI (`.github/workflows/ci.yml`): on every push to main and every pull
  request, installs the package with `requirements.txt` and ruff 0.17.8 on
  Python 3.12, then runs `ruff check .`, `pytest -v` and
  `examples/one_panel.py`.
- A ruff rule set in `pyproject.toml` (`E4`, `E7`, `E9`, `F`, `W`, `I`,
  `UP`, `B`). Before, the repo had no ruff config, so `ruff check .` used
  whatever config the machine had.

### Changed

- The 51 lint findings under that rule set are fixed: unused imports,
  import order, `Optional[X]` written as `X | None`, imports moved to the
  top of `grimoire/render/stub.py` and `tests/test_layout.py`, and an
  unused loop index and an `l` variable in `grimoire/letter/balloons.py`.
  No behaviour change.
- Two tests that stored the negative block and never used it now assert on
  it: `test_drift_failure_accumulates_in_negative` checks the existing
  entries are kept, and `test_accumulate_failures_updates_negative_block`
  checks a RETRY leaves the block unchanged.

## 2026-12-21

### Added

- `README.md`: what grimoire is, why it treats consistency as data, the
  state of each of the 12 stages, install, how to run the tests, the
  environment variables the live paths read, the code layout and known
  limits.
- `examples/one_panel.py`: runs the table-talk classifier, prompt compiler,
  stub renderer, page layout and lettering on one panel of the example
  character, offline, and writes `output/page01.svg`.

## 2026-12-14

### Fixed

- Lettered pages (stage 11) now show their balloons. `composite_lettering`
  parses the page SVG with ElementTree, which puts the page's elements in
  the SVG namespace, but it added the balloon groups, shapes and text with
  no namespace. SVG viewers skip elements outside the SVG namespace, so the
  composited page drew the panel art and none of the lettering. The
  lettering layer now takes the page's namespace.

### Changed

- The composited page is written with the SVG namespace as the default
  (`<svg xmlns="http://www.w3.org/2000/svg">`, `<g>`, `<text>`) instead of
  ElementTree's generated `ns0:` prefix.

## 2026-12-11

### Fixed

- The drift gate (stage 9) no longer crashes or mis-routes a panel when a
  field in the judge's reply has the wrong type. A `style_adherence` that
  was not a number (`"7/10"`, `"good"`, `null`) crashed `judge_panel` with
  `ValueError` or `TypeError`; an `invariant_checks` entry that was not an
  object, or an `invariant_checks` that was not a list, crashed it with
  `AttributeError`; and a `text_contamination` of `"false"` (a string)
  escalated a clean panel, because `bool("false")` is true.

### Changed

- `style_adherence` is read from a number, or from text such as `"7"`,
  `"7.5"` or `"7/10"`; anything else gives the default of 5.0 (the score
  is recorded, not routed on).
- `text_contamination` reads true/false, "true"/"false", "yes"/"no" in any
  case, and 1/0. Any other value does not say the panel is clean, so it
  counts as contaminated and the panel is escalated to a person.
- `invariant_checks` entries that are not objects are skipped, and a value
  that is not a list counts as no checks; either way the invariants they
  would have covered are UNCLEAR ("not reported by judge"). A `null` note
  is stored as empty text.

## 2026-12-10

### Fixed

- The drift gate (stage 9) no longer passes a panel because the judge left
  invariants out of its reply. The pass rate was worked out over the checks
  the judge returned, so a reply that checked one of Xara's six invariants,
  as PASS, scored 100%. It is now worked out over the character's own
  invariant list, and an invariant the judge does not report counts as
  UNCLEAR with the note "not reported by judge".
- Xara's bible listed `heterochromia: left eye grey, right eye near-black`
  without quotes, which YAML reads as a one-key mapping, so the drift judge
  was shown a Python dict for that invariant. The item is quoted, and
  `CharacterRecord.from_yaml` now raises `TypeError` naming the item when an
  invariant is not a string.

### Changed

- `grimoire/drift/gate.py`: new `reconcile_checks()` lines the judge's
  checks up against the invariant list. Matching ignores case, extra
  spacing, a leading list bullet and trailing punctuation. An invariant
  reported twice keeps its worst verdict (FAIL over UNCLEAR over PASS). A
  FAIL that matches no invariant is kept, so a paraphrased failure still
  blocks the panel and reaches the retry prompt; unmatched PASS and UNCLEAR
  checks are dropped. Verdicts are upper-cased, and anything other than
  PASS, FAIL or UNCLEAR is read as UNCLEAR.

## 2026-11-09

### Fixed

- The drift judge (stage 9) and the voice judge (stage 5) no longer throw
  away a good verdict because of how the model wrapped its JSON. Both used
  `.lstrip("```json")`, which strips any of the characters `` ` ``, `j`,
  `s`, `o` and `n` rather than the fence, so only a bare object or one
  fenced exactly as ```` ```json ```` was read. A reply fenced as
  ```` ```JSON ````, or with a sentence before or after the JSON, became
  `judge_parse_error`: every invariant UNCLEAR and a re-render for the drift
  gate, a failed line for the voice lock.
- A judge reply that is a JSON list no longer crashes `judge_panel` or
  `judge_line` with `AttributeError`; it is treated as a parse error.

### Added

- `grimoire/llm_reply.py`: `parse_json_object()` takes the JSON object out
  of a judge reply. It looks inside the first Markdown code fence first,
  then in the whole reply, and raises `ValueError` when there is no object.
- Tests for the parser and for wrapped and non-object replies in both
  judges (`tests/test_llm_reply.py`, `tests/test_drift.py`,
  `tests/test_voice.py`).

## 2026-10-06

### Fixed

- The package can now be built and installed, and the tests run from any
  checkout. The code moved from the repo root into `grimoire/`; before, the
  wheel build failed because hatchling found no `grimoire` package, and a
  clone into a folder not named `grimoire` failed to collect any tests with
  `No module named 'grimoire'`.
- `pyproject.toml` now declares PyYAML, so an installed wheel imports
  without a separate install step. The live Anthropic and Gemini clients are
  optional extras (`llm` and `gemini`).

### Added

- `tests/test_packaging.py`: checks the package sits where the build backend
  looks for it, and imports every module and runs the suite from a copy of
  the repo in a folder with another name.
- `PROGRESS.md` and this changelog.
