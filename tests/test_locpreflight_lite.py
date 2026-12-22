"""Tests for LocPreflight Lite (CSV-only checker). Run: python3 -m unittest discover -s tests -v"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import locpreflight_lite as lite  # noqa: E402


def check(text: str, source_locale=None):
    with tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write(text)
        name = f.name
    try:
        return lite.check_csv(name, source_locale=source_locale)
    finally:
        Path(name).unlink(missing_ok=True)


def codes(report):
    return [i.code for i in report.issues]


class TestLiteChecks(unittest.TestCase):
    def test_clean_csv_passes(self):
        r = check("key,en,ja\nMENU_PLAY,Play,プレイ\nGREETING,Hello {name}!,こんにちは {name}！\n")
        self.assertEqual(r.counts["error"], 0)
        self.assertEqual(r.exit_code(), 0)
        self.assertEqual(r.coverage["ja"]["percent"], 100.0)

    def test_duplicate_and_empty_key(self):
        r = check("key,en,ja\nA,One,いち\nA,Uno,いち\n,NoKey,なし\n")
        self.assertIn("csv-duplicate-key", codes(r))
        self.assertIn("csv-empty-key", codes(r))
        self.assertEqual(r.exit_code(), 2)

    def test_empty_source_and_translation(self):
        r = check("key,en,ja\nA,,あ\nB,Settings,\n")
        self.assertIn("csv-empty-source", codes(r))
        self.assertIn("csv-empty-translation", codes(r))
        self.assertIn("csv-coverage", codes(r))
        self.assertEqual(r.coverage["ja"]["filled"], 1)

    def test_placeholder_mismatch(self):
        r = check('key,en,zh_TW\nHUD,"Score: {score} HP %d",分數：{points} 生命 %d\n')
        self.assertIn("csv-placeholder-mismatch", codes(r))
        self.assertEqual(r.counts["error"], 1)

    def test_placeholder_match_and_percent_escape(self):
        r = check('key,en,ja\nA,"100%% done %s",完了 %s\n')
        self.assertNotIn("csv-placeholder-mismatch", codes(r))

    def test_bbcode_mismatch(self):
        r = check("key,en,ja\nTIP,[b]Save[/b] now,セーブしよう\n")
        self.assertIn("csv-bbcode-mismatch", codes(r))

    def test_identical_to_source(self):
        r = check("key,en,fr\nA,Settings,Settings\nB,OK,OK\n")
        identical = [i for i in r.issues if i.code == "csv-identical-to-source"]
        self.assertEqual(len(identical), 1)  # "OK" is too short to flag
        self.assertEqual(identical[0].key, "A")

    def test_cjk_trap_terms_zh_tw_only(self):
        r = check("key,en,zh_TW,zh_CN\nA,Software quality,软体质量很好,软体质量很好\n")
        traps = [i for i in r.issues if i.code == "cjk-simplified-term"]
        self.assertTrue(traps)
        self.assertTrue(all(i.locale == "zh_TW" for i in traps))

    def test_source_locale_option(self):
        r = check("key,ja,en\nA,プレイ,\n", source_locale="ja")
        self.assertIn("csv-empty-translation", codes(r))

    def test_bad_header_and_non_csv(self):
        r = check("onlyonecolumn\nvalue\n")
        self.assertIn("csv-header", codes(r))
        r2 = lite.check_csv("translations.txt")
        self.assertIn("bad-target", codes(r2))

    def test_no_full_features_exposed(self):
        # Lite must not ship Full-version functionality.
        for name in ("scan_project", "release_preflight", "pseudo_localize",
                     "render_html", "cross_reference"):
            self.assertFalse(hasattr(lite, name), name)


if __name__ == "__main__":
    unittest.main()
