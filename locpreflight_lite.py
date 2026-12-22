#!/usr/bin/env python3
"""
LocPreflight Lite — CSV localization checker for Godot projects.

Free, MIT-licensed Lite edition of LocPreflight by HuangTools.
Offline, Python 3 standard library only. Does not require Godot itself.

Checks a Godot translation CSV (key,<locale>,<locale>...) for:
  - duplicate and empty keys, empty source text
  - empty (missing) translations and per-locale coverage
  - placeholder mismatches ({name}, {0}, %s, %d, %.2f, $name)
  - BBCode tag mismatches ([b]...[/b] etc.)
  - translations identical to the source (possibly untranslated)
  - Simplified-Chinese / mainland-usage trap terms in Traditional-Chinese
    locales (zh_TW / zh_Hant / zh_HK), e.g. 软体 -> 軟體, 视频 -> 影片

This Lite edition intentionally does NOT scan your Godot project, does not
check release/export settings, and does not generate HTML/JSON reports.
Those features are in the full version:
https://huangtools.itch.io/locpreflight-for-godot

Developed with AI assistance (see README). Heuristic checker: verify
findings in Godot before release.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

VERSION = "0.1.0"
SEVERITIES = ("error", "warning", "info")


@dataclass
class Issue:
    severity: str  # error | warning | info
    code: str
    message: str
    file: str = ""
    line: int | None = None
    key: str = ""
    locale: str = ""
    suggestion: str = ""


@dataclass
class Report:
    target: str
    issues: list[Issue] = field(default_factory=list)
    coverage: dict[str, dict] = field(default_factory=dict)

    def add(self, severity, code, message, **kw):
        assert severity in SEVERITIES
        self.issues.append(Issue(severity, code, message, **kw))

    @property
    def counts(self) -> dict[str, int]:
        c = Counter(i.severity for i in self.issues)
        return {s: c.get(s, 0) for s in SEVERITIES}

    def exit_code(self, fail_on: str = "warning") -> int:
        """0 = pass, 1 = warnings only, 2 = errors (per --fail-on)."""
        c = self.counts
        if fail_on == "never":
            return 0
        if c["error"]:
            return 2
        if c["warning"]:
            return 0 if fail_on == "error" else 1
        return 0


# Simplified / mainland-usage terms that usually should be reworded for a
# Taiwan Traditional-Chinese build. Context matters, so these are warnings,
# never auto-fixes.
CJK_TRAP_TERMS: dict[str, str] = {
    "软体": "軟體", "软件": "軟體", "视频": "影片", "质量": "品質",
    "网络": "網路", "服务器": "伺服器", "内存": "記憶體", "硬盘": "硬碟",
    "鼠标": "滑鼠", "屏幕": "螢幕", "文件夹": "資料夾", "程序": "程式",
    "代码": "程式碼", "数据": "資料", "信息": "資訊", "用户": "使用者",
    "登录": "登入", "设置": "設定", "默认": "預設", "优化": "最佳化",
    "兼容": "相容", "链接": "連結", "点击": "點擊", "保存": "儲存",
    "打印": "列印", "菜单": "選單", "窗口": "視窗", "界面": "介面",
    "加载": "載入", "下载": "下載", "上传": "上傳", "搜索": "搜尋",
    "项目": "專案", "游戏": "遊戲", "关卡": "關卡", "任务": "任務",
    "奖励": "獎勵", "购买": "購買", "价格": "價格", "免费": "免費",
    "开始": "開始", "结束": "結束", "继续": "繼續", "返回": "返回",
    "确认": "確認", "取消": "取消", "错误": "錯誤", "警告": "警告",
    "提示": "提示", "选择": "選擇", "创建": "建立", "删除": "刪除",
    "编辑": "編輯", "打开": "開啟", "关闭": "關閉", "文件": "檔案（視語境）",
    "移动设备": "行動裝置", "智能": "智慧", "在线": "線上", "离线": "離線",
    "账号": "帳號", "帐号": "帳號", "密码": "密碼", "注册": "註冊",
    "注销": "登出", "刷新": "重新整理", "滚动": "捲動", "拖拽": "拖曳",
    "悬停": "懸停", "触摸": "觸控", "键盘": "鍵盤", "画质": "畫質",
    "帧率": "幀率", "分辨率": "解析度", "全屏": "全螢幕",
    "窗口化": "視窗化", "存档": "存檔", "读档": "讀檔", "进度": "進度",
    "成就": "成就", "排行榜": "排行榜", "好友": "好友", "聊天": "聊天",
    "邮件": "郵件", "商城": "商店", "道具": "道具", "装备": "裝備",
    "技能": "技能", "等级": "等級", "经验值": "經驗值",
    "生命值": "生命值", "音量": "音量", "角色": "角色",
}
CJK_TRAP_TERMS = {k: v for k, v in CJK_TRAP_TERMS.items() if k != v}

TRADITIONAL_LOCALES = ("zh_tw", "zh_hant", "zh_hk", "zh_mo", "tw", "cht")


def is_traditional_locale(locale: str) -> bool:
    loc = locale.strip().lower().replace("-", "_")
    return loc in TRADITIONAL_LOCALES or loc.startswith(
        ("zh_tw", "zh_hant", "zh_hk"))


PLACEHOLDER_RE = re.compile(
    r"\{[A-Za-z_][A-Za-z0-9_.]*\}"          # {name} {player.hp}
    r"|\{\d+\}"                              # {0}
    r"|%(?:\d+\$)?[-+ 0#]*\d*(?:\.\d+)?[sdifoxXeEgGc%]"  # %s %d %.2f %%
    r"|\$[A-Za-z_][A-Za-z0-9_]*"             # $name
)
BBCODE_RE = re.compile(r"\[/?([A-Za-z][A-Za-z0-9_]*)[^\]]*\]")


def placeholders(text: str) -> Counter:
    return Counter(m for m in PLACEHOLDER_RE.findall(text) if m != "%%")


def bbcode_tags(text: str) -> Counter:
    return Counter(BBCODE_RE.findall(text))


@dataclass
class CsvTable:
    path: Path
    locales: list[str]
    rows: list[dict]  # {"key": str, "line": int, "values": {locale: str}}
    source_locale: str


def load_csv(path: Path, report: Report,
             source_locale: str | None = None) -> CsvTable | None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        report.add("error", "csv-unreadable", f"Cannot read CSV: {exc}",
                   file=str(path))
        return None
    try:
        text = raw.decode("utf-8-sig")  # tolerate a BOM
    except UnicodeDecodeError:
        report.add("error", "csv-encoding",
                   "CSV is not valid UTF-8; Godot expects UTF-8 translations.",
                   file=str(path),
                   suggestion="Re-save the file as UTF-8 (with or without BOM).")
        text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if not lines:
        report.add("error", "csv-empty", "CSV file is empty.", file=str(path))
        return None
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]), delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    records = list(csv.reader(lines, dialect))
    header = [h.strip() for h in records[0]]
    if len(header) < 2:
        report.add("error", "csv-header",
                   "CSV header must be: key,<locale>,<locale>... "
                   "(e.g. key,en,ja,zh_TW).", file=str(path), line=1)
        return None
    locales = header[1:]
    for loc, n in Counter(locales).items():
        if n > 1:
            report.add("error", "csv-duplicate-locale",
                       f"Locale column '{loc}' appears more than once.",
                       file=str(path), line=1, locale=loc)
    src = source_locale or locales[0]
    if src not in locales:
        report.add("warning", "csv-source-locale",
                   f"Source locale '{src}' not in header {locales}; "
                   f"using '{locales[0]}'.", file=str(path), line=1)
        src = locales[0]
    rows = []
    for idx, rec in enumerate(records[1:], start=2):
        if not rec or all(not c.strip() for c in rec):
            continue
        if len(rec) != len(header):
            report.add("warning", "csv-column-count",
                       f"Row has {len(rec)} columns, header has {len(header)}; "
                       "unquoted commas/semicolons are a common cause.",
                       file=str(path), line=idx,
                       key=rec[0].strip() if rec else "")
            rec = (rec + [""] * len(header))[:len(header)]
        rows.append({
            "key": rec[0].strip(),
            "line": idx,
            "values": {loc: rec[i + 1] for i, loc in enumerate(locales)},
        })
    return CsvTable(path=path, locales=locales, rows=rows, source_locale=src)


def check_cjk_terms(text: str, report: Report, *, file: str,
                    line: int | None, key: str, locale: str) -> None:
    if not text or not is_traditional_locale(locale):
        return
    # Longest terms first so 移动设备 wins over shorter overlaps.
    for term in sorted(CJK_TRAP_TERMS, key=len, reverse=True):
        if term in text:
            report.add(
                "warning", "cjk-simplified-term",
                f"'{term}' in {locale} text for '{key}' looks like "
                f"simplified/mainland usage; Taiwan zh-TW usually uses "
                f"'{CJK_TRAP_TERMS[term]}'.",
                file=file, line=line, key=key, locale=locale,
                suggestion=f"Consider replacing {term} → "
                           f"{CJK_TRAP_TERMS[term]} (check context first).")


def check_table(table: CsvTable, report: Report) -> None:
    path = str(table.path)
    seen: dict[str, int] = {}
    filled: Counter = Counter()
    total = 0
    for row in table.rows:
        key, line, values = row["key"], row["line"], row["values"]
        if not key:
            report.add("error", "csv-empty-key",
                       "Row has an empty translation key.",
                       file=path, line=line)
            continue
        total += 1
        if key in seen:
            report.add("error", "csv-duplicate-key",
                       f"Duplicate key '{key}' (first defined on line "
                       f"{seen[key]}). Godot will keep only one of them.",
                       file=path, line=line, key=key,
                       suggestion="Rename or delete one of the duplicate rows.")
        else:
            seen[key] = line
        source = values.get(table.source_locale, "")
        if not source.strip():
            report.add("error", "csv-empty-source",
                       f"Source text ({table.source_locale}) is empty "
                       f"for '{key}'.",
                       file=path, line=line, key=key,
                       locale=table.source_locale)
        src_ph, src_bb = placeholders(source), bbcode_tags(source)
        for loc in table.locales:
            val = values.get(loc, "")
            if val.strip():
                filled[loc] += 1
            if loc == table.source_locale:
                check_cjk_terms(val, report, file=path, line=line,
                                key=key, locale=loc)
                continue
            if not val.strip():
                report.add("warning", "csv-empty-translation",
                           f"Missing {loc} translation for '{key}'.",
                           file=path, line=line, key=key, locale=loc,
                           suggestion="Translate it, or remove the key "
                                      "if unused.")
                continue
            if placeholders(val) != src_ph:
                report.add("error", "csv-placeholder-mismatch",
                           f"Placeholders in {loc} for '{key}' differ from "
                           f"source: source {sorted(src_ph.elements())} vs "
                           f"{loc} {sorted(placeholders(val).elements())}. "
                           "This can crash formatting or drop values at "
                           "runtime.",
                           file=path, line=line, key=key, locale=loc)
            if bbcode_tags(val) != src_bb:
                report.add("warning", "csv-bbcode-mismatch",
                           f"BBCode tags in {loc} for '{key}' differ from "
                           f"source: source {sorted(src_bb.elements())} vs "
                           f"{loc} {sorted(bbcode_tags(val).elements())}.",
                           file=path, line=line, key=key, locale=loc)
            if val.strip() == source.strip() and len(source.strip()) > 3 \
                    and any(ch.isalpha() for ch in source):
                report.add("info", "csv-identical-to-source",
                           f"{loc} text for '{key}' is identical to the "
                           "source; it may be untranslated (or a "
                           "legitimately shared string).",
                           file=path, line=line, key=key, locale=loc)
            check_cjk_terms(val, report, file=path, line=line,
                            key=key, locale=loc)
    for loc in table.locales:
        pct = round(100.0 * filled[loc] / total, 1) if total else 100.0
        report.coverage[loc] = {"filled": filled[loc], "total": total,
                                "percent": pct}
        if loc != table.source_locale and total and pct < 100.0:
            report.add("info", "csv-coverage",
                       f"Locale {loc} coverage: {filled[loc]}/{total} "
                       f"({pct}%).", file=path, locale=loc)


def check_csv(path: str | Path,
              source_locale: str | None = None) -> Report:
    """Check one translation CSV file and return a Report."""
    path = Path(path)
    report = Report(target=str(path))
    if path.suffix.lower() != ".csv":
        report.add("error", "bad-target",
                   "Target must be a .csv translation table.")
        return report
    table = load_csv(path, report, source_locale)
    if table:
        check_table(table, report)
    return report


def render(report: Report) -> str:
    lines = [f"LocPreflight Lite v{VERSION} — {report.target}", ""]
    if report.coverage:
        lines.append("Locale coverage:")
        for loc, cov in sorted(report.coverage.items()):
            lines.append(f"  {loc:<10} {cov['filled']}/{cov['total']} "
                         f"({cov['percent']}%)")
        lines.append("")
    order = {"error": 0, "warning": 1, "info": 2}
    for issue in sorted(report.issues,
                        key=lambda i: (order[i.severity], i.code)):
        loc = issue.file + (f":{issue.line}" if issue.line else "")
        lines.append(f"[{issue.severity.upper():7}] {issue.code}  {loc}")
        lines.append(f"          {issue.message}")
        if issue.suggestion:
            lines.append(f"          → {issue.suggestion}")
    c = report.counts
    verdict = "FAIL" if c["error"] else "WARNINGS" if c["warning"] else "PASS"
    lines += ["", f"Summary: {c['error']} error(s), {c['warning']} "
                  f"warning(s), {c['info']} info — {verdict}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="locpreflight_lite",
        description="CSV-only localization checker for Godot projects "
                    "(free Lite edition).")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {VERSION}")
    parser.add_argument("csv", nargs="+",
                        help="Translation CSV file(s) to check")
    parser.add_argument("--source-locale", default=None,
                        help="Source locale column "
                             "(default: first locale column)")
    parser.add_argument("--fail-on", choices=("warning", "error", "never"),
                        default="warning",
                        help="Exit-code policy (default: warning=1, error=2)")
    args = parser.parse_args(argv)

    worst = 0
    for csv_path in args.csv:
        report = check_csv(csv_path, source_locale=args.source_locale)
        print(render(report))
        print()
        worst = max(worst, report.exit_code(args.fail_on))
    return worst


if __name__ == "__main__":
    raise SystemExit(main())
