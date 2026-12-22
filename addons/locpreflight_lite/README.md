# LocPreflight Lite for Godot

Free, MIT-licensed CSV localization checker for Godot projects, by
[HuangTools](https://huangtools.itch.io). Offline, Python 3 standard library
only — no dependencies, no network, Godot itself not required for the CLI.

A translator drops one `%d` and your HUD formatting breaks. A zh-TW build
quietly contains 软体/质量/视频 because the text was converted, not
localized. A duplicate key means Godot silently keeps only one row.
LocPreflight Lite catches these in your translation CSV before they ship.

## What it checks

Given a Godot translation table (`key,<locale>,<locale>...`):

- **Duplicate and empty keys**, empty source text
- **Empty (missing) translations** and per-locale coverage percentages
- **Placeholder mismatches** between source and translation:
  `{name}`, `{0}`, `%s`, `%d`, `%.2f`, `$name` (counts included)
- **BBCode tag mismatches** (`[b]...[/b]` etc.)
- **Identical-to-source** strings that may be untranslated
- **Traditional-Chinese trap terms** in `zh_TW` / `zh_Hant` / `zh_HK`
  columns: Simplified/mainland usage such as 软体→軟體, 视频→影片,
  质量→品質, 服务器→伺服器 (warnings with suggestions, never auto-fixes)

Exit codes are CI-friendly: `0` pass, `1` warnings, `2` errors
(configurable with `--fail-on`).

## Usage

### Command line

```sh
python3 locpreflight_lite.py translations.csv
python3 locpreflight_lite.py translations.csv ui_strings.csv
python3 locpreflight_lite.py --source-locale en translations.csv
python3 locpreflight_lite.py --fail-on error translations.csv
```

Try the bundled examples (one intentionally broken, one clean):

```sh
python3 locpreflight_lite.py examples/translations.csv        # finds problems
python3 locpreflight_lite.py examples/translations_clean.csv  # passes
```

### Godot editor dock (optional)

Copy `addons/locpreflight_lite/` into your project's `addons/` folder, then
enable **LocPreflight Lite** under Project Settings → Plugins. A
"LocPreflight" dock appears; point it at your CSV (default
`res://translations.csv`) and press **Check CSV**. The dock runs the bundled
Python script, so Python 3 must be on your PATH (`python3`, or `py` on
Windows).

## Honest limits

- CSV tables only. It does not scan your scenes/scripts for keys used in
  code, does not check export presets or leaked sensitive files, and does
  not parse `.po`/`.pot` files.
- Heuristic checks: identical-to-source and CJK term findings are
  suggestions to review in context, not proof of a bug.
- It does not translate anything and cannot guarantee store approval.

## Full version

The full version of LocPreflight adds whole-project scanning (missing/orphan
keys, hardcoded player-visible strings), release preflight (export presets,
registered translation files, sensitive files like `.env`/`*.key` inside the
project), pseudo-localization UI expansion-risk reporting, a custom CJK
glossary, and JSON/HTML reports:

**https://huangtools.itch.io/locpreflight-for-godot**

## AI disclosure

This tool was developed with AI assistance (code and documentation), then
tested against bundled example CSVs and an automated test suite
(`tests/test_locpreflight_lite.py`). It is a single maintained tool, not
mass-generated content. No AI is used at runtime; the checker is fully
offline and deterministic.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 HuangTools.
