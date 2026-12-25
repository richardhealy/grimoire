# Changelog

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
