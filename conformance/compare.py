#!/usr/bin/env python3
"""比对金标、扫凭据泄漏、出跨仓差异表。只用标准库。

用法：compare.py --golden <dir> --actual <dir> [--require-golden] [--require-actual]
报告同时写到 <actual>/report.md。退出码：比对红或泄漏红 → 1，否则 0。
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import unquote

CONF_DIR = os.path.dirname(os.path.realpath(__file__))
LANGS = ["ts", "python", "go", "java", "dotnet", "php"]
COLS = ["状态", "消息全文", "归一化地址", "投递次数"]
PROBE_FILES = ["official-A-B-C.jsonl", "D.tsv", "probes-X.tsv", "probes-Y.tsv", "probes-STUZ.tsv"]
HEADER = ("编号", "入口", "状态", "消息全文", "归一化地址", "投递次数")


# ---------- 读表 ----------

def load_tsv(path):
    """返回 ({key: (状态, 消息, 地址, 投递)}, 坏行 [(行号, 内容)])，key=(编号, 入口)。容忍首行表头。

    列数不是 6 的行不抛异常，交调用方报出来判红。"""
    table, bad = {}, []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if not line:
                continue
            cells = line.split("\t")
            if n == 1 and tuple(cells) == HEADER:
                continue
            if len(cells) != 6:
                bad.append((n, line))
                continue
            table[(cells[0], cells[1])] = tuple(cells[2:])
    return table, bad


# ---------- 探针 ----------

def load_probes():
    probes = {}
    for name in PROBE_FILES:
        with open(os.path.join(CONF_DIR, "probes", name), encoding="utf-8") as f:
            for line in f:
                if "\t" in line:
                    pid, raw = line.rstrip("\n").split("\t", 1)
                    probes[pid] = json.loads(raw)
    return probes


SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:(//)?")


def _authority(s):
    return re.split(r"[/?#\\]", s.lstrip("/\\"))[0]


def userinfo_of(raw):
    """原串 authority 里的 userinfo（第一个 @ 之前）；没有 @ 返回 None。

    去掉 scheme 前缀后取 authority。`u:p@gateway`、`https:/user:pw@host` 这类输入，scheme 正则会把 `u:`、
    `https:` 吃掉，剩下的 authority 里就没有 @ 了；所以只在 scheme 后面跟着 `//`，或剥掉后 authority 里
    没有 @（@ 在路径或 query 里）时才剥。"""
    s = raw.strip()
    m = SCHEME.match(s)
    stripped = False
    if m:
        auth = _authority(s)
        at, colon = auth.find("@"), auth.find(":")
        # 没有 `//` 且原串 authority 里 `:` 在第一个 `@` 之前：`u:` 是用户名不是 scheme（如 `u:p@gateway`）
        if m.group(1) == "//" or at < 0 or colon > at:
            s, stripped = s[m.end():], True
    authority = _authority(s)
    if "@" not in authority:
        return None
    userinfo = authority.split("@", 1)[0]
    # 没剥 scheme 的那两种（`https:u:p@host`、`https::u:p@…`），scheme 还在 userinfo 开头，不是凭据，去掉；
    # 一个字母的（`u:p@…`）是用户名不是 scheme，不动
    if not stripped and m and len(m.group(0)) > 2:
        userinfo = userinfo[m.end():] or userinfo
    return userinfo


def cred_tokens(userinfo):
    """按 : 拆分并 URL 解码；长度 ≥3 的片段逐个查。短片段不单查，改查整个 userinfo（解码前后）。

    没有冒号时整串就是那一个片段，不再重复加。"""
    tokens = set()
    frags = [f for f in userinfo.split(":") if f]
    for f in frags:
        for x in (f, unquote(f)):
            if len(x) >= 3:
                tokens.add(x)
    if ":" in userinfo:
        tokens.update(x for x in (userinfo, unquote(userinfo)) if len(x) >= 3)
    return expand_escapes(tokens)

def expand_escapes(tokens):
    """凭据片段里的 TAB / LF / CR / 反斜杠，在表里有三种写法：原样、JSON 转义（\\t）、反斜杠转义（\\\\t），都查。

    `u\\tp` 原样写出时 TSV 行会被切成 7 列，是坏行（金标比对报红）；泄漏扫描照样要能命中它。"""
    out = set()
    for t in tokens:
        out.add(t)
        if not any(c in t for c in "\t\n\r\\"):
            continue
        for conv in (json.dumps, lambda s: s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")):
            for x in (t, conv(t)):
                x = x.replace("\t", "").replace("\n", "").replace("\r", "")
                if len(x) >= 3:
                    out.add(x)
    return out

FIX = re.compile(r"userinfo|user[ -]?info|user信息|用户信息|用户名|credential|凭据", re.I)


# ---------- 金标比对 ----------

def compare_lang(golden_dir, actual_dir, lang):
    """返回 (状态, 差异列表, 实际行数)。坏行按 (行号, 内容) 记进差异列表，列名「坏行」。"""
    g_path, a_path = (os.path.join(golden_dir, f"{lang}.tsv"), os.path.join(actual_dir, f"{lang}.tsv"))
    if not os.path.isfile(a_path):
        return "no-actual", [], 0
    a, a_bad = load_tsv(a_path)
    diffs = [((f"行 {n}", ""), "坏行", "", content) for n, content in a_bad]
    if not os.path.isfile(g_path):
        return ("red" if diffs else "no-golden"), diffs, len(a)
    g, g_bad = load_tsv(g_path)
    diffs += [(("", f"行 {n}"), "坏行", content, "") for n, content in g_bad]
    for key in sorted(set(g) | set(a)):
        if key not in a:
            diffs.append((key, "缺行", g[key][0], ""))
            continue
        if key not in g:
            diffs.append((key, "多行", "", a[key][0]))
            continue
        for i, col in enumerate(COLS):
            if g[key][i] != a[key][i]:
                diffs.append((key, col, g[key][i], a[key][i]))
    return ("ok" if not diffs else "red"), diffs, len(a)


# ---------- 泄漏扫描 ----------

def leak_scan(actual_dir, lang, probes):
    path = os.path.join(actual_dir, f"{lang}.tsv")
    if not os.path.isfile(path):
        return None
    hits = []
    table, bad = load_tsv(path)
    # 坏行（列数不对，通常是凭据里的 TAB 把行切碎了）整行也扫：编号取第一列，入口空
    rows = [((pid, entry), col, cell) for (pid, entry), cells in table.items() for col, cell in zip(COLS[:3], cells[:3])]
    rows += [((line.split("\t", 1)[0], "行 " + str(n)), "坏行", line) for n, line in bad]
    for (pid, entry), col, cell in rows:
        raw = probes.get(pid)
        if raw is None or "@" not in raw:
            continue
        ui = userinfo_of(raw)
        if not ui:
            continue
        masked = FIX.sub("", cell)
        for t in sorted(cred_tokens(ui)):
            if t in masked:
                hits.append((pid, entry, t, col, masked))
    return hits


# ---------- 跨仓差异表 ----------

def load_entries():
    """返回 {lang: {entry: category}}。"""
    entries = {}
    path = os.path.join(CONF_DIR, "entries.tsv")
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            lang, entry, cat = line.split("\t")
            entries.setdefault(lang, {})[entry] = int(cat)
    return entries


# TS、Go 的 runner 把错误类型前缀也写进消息列；它是 SDK 的错误类包装，不是校验消息本身，跨仓表里剥掉。
WRAPPER = re.compile(r"^(?:WopError\[[^\]]*\]|wop: \[[^\]]*\]):? ")


def msg_category(msg):
    """消息里第一个 : 或 ： 之前的文本；没有就是整条。PHP 的表是 JSON 编码的单元格，先剥一层引号。"""
    if len(msg) >= 2 and msg[0] == msg[-1] == '"':
        try:
            msg = json.loads(msg)
        except ValueError:
            pass
    msg = WRAPPER.sub("", msg, count=1)
    m = re.match(r"^(.*?)(?:: |：)", msg)
    return (m.group(1) if m else msg).strip()


def cross_repo_table(tables, entries, probes):
    rows = {}
    for lang, table in tables.items():
        cmap = entries.get(lang, {})
        for (pid, entry), cells in table.items():
            cat = cmap.get(entry)
            if cat is None or cat == 6:
                continue
            rows.setdefault((pid, cat), {})[lang] = (cells[0], msg_category(cells[1]))
    diffs = []
    for (pid, cat), langs in rows.items():
        statuses = {s for s, _ in langs.values()}
        categories = {c for s, c in langs.values() if s == "reject"}
        if len(statuses) > 1 or len(categories) > 1:
            diffs.append((pid, probes.get(pid, ""), cat, langs))
    return diffs


def load_all(dir_):
    tables = {}
    for lang in LANGS:
        p = os.path.join(dir_, f"{lang}.tsv")
        if os.path.isfile(p):
            tables[lang] = load_tsv(p)[0]
    return tables


# ---------- 报告 ----------

def md_escape(s):
    return s.replace("|", "\\|").replace("\n", "\\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--golden", required=True)
    ap.add_argument("--actual", required=True)
    ap.add_argument("--require-golden", action="store_true", help="某语言金标缺失时判红")
    ap.add_argument("--require-actual", action="store_true", help="某语言实际表缺失时判红（run 不传）")
    ap.add_argument("--runner-failed", action="append", default=[], metavar="LANG STAGE",
                    help="run 传入：某仓 prepare 或 run 失败（如 \"java prepare\"），结论里如实列出并判红")
    args = ap.parse_args(argv)

    probes = load_probes()
    entries = load_entries()
    out = []

    def emit(s=""):
        out.append(s)
        print(s)

    emit(f"# conformance 比对报告")
    emit()
    emit(f"- 金标：`{args.golden}`")
    emit(f"- 实际：`{args.actual}`")
    emit()
    runner_red = False
    if args.runner_failed:
        emit("## runner 失败")
        emit()
        for f in args.runner_failed:
            lang = f.split(" ", 1)[0]
            emit(f"- {f} 失败（日志见 `{os.path.join(args.actual, lang + '.log')}`）")
        runner_red = True
        emit()
    emit("## 金标比对")
    emit()
    red = False
    actual_langs = []
    for lang in LANGS:
        state, diffs, n = compare_lang(args.golden, args.actual, lang)
        if state == "no-actual":
            failed = next((f.split(" ", 1)[1] for f in args.runner_failed if f.split(" ", 1)[0] == lang), None)
            emit(f"- {lang}：无实际表（{failed + ' 失败' if failed else '未跑'}）")
            if args.require_actual:
                red = True
            continue
        actual_langs.append(lang)
        if state == "no-golden":
            emit(f"- {lang}：无金标（{n} 行实际表），不判红" + ("，--require-golden → 红" if args.require_golden else ""))
            red = red or args.require_golden
            continue
        if state == "ok":
            emit(f"- {lang}：绿（{n} 行）")
        else:
            red = True
            emit(f"- {lang}：红，{len(diffs)} 处不同")
    emit()
    for lang in LANGS:
        state, diffs, _ = compare_lang(args.golden, args.actual, lang)
        if state == "red":
            emit(f"### {lang}")
            emit()
            emit("| 编号 | 入口 | 列 | 金标 | 实际 |")
            emit("|---|---|---|---|---|")
            for (pid, entry), col, g, a in diffs:
                emit(f"| {pid} | {entry} | {col} | {md_escape(g)} | {md_escape(a)} |")
            emit()

    emit("## 泄漏扫描")
    emit()
    leak_red = False
    for lang in LANGS:
        hits = leak_scan(args.actual, lang, probes)
        if hits is None:
            continue
        if not hits:
            emit(f"- {lang}：0 命中")
            continue
        leak_red = True
        emit(f"- {lang}：{len(hits)} 命中")
        emit()
        emit("| 编号 | 入口 | 片段 | 列 | 单元格 |")
        emit("|---|---|---|---|---|")
        for pid, entry, tok, col, cell in hits:
            emit(f"| {pid} | {entry} | `{md_escape(tok)}` | {col} | `{md_escape(cell)}` |")
        emit()

    emit("## 跨仓差异表（只报告）")
    emit()
    tables = load_all(args.actual)
    diffs = cross_repo_table(tables, entries, probes)
    langs_present = [l for l in LANGS if l in tables]
    n_verdict = sum(1 for _, _, _, langs in diffs if len({s for s, _ in langs.values()}) > 1)
    emit(f"- 覆盖：{', '.join(langs_present) or '无'}；不一致的（编号, 类别）：{len(diffs)}"
         f"（其中判定不同 {n_verdict}，仅类别不同 {len(diffs) - n_verdict}）；涉及探针 {len({p for p, _, _, _ in diffs})} 条")
    emit()
    if diffs:
        emit("| 编号 | 输入原串 | 类别 | " + " | ".join(langs_present) + " |")
        emit("|---|---|---|" + "---|" * len(langs_present))
        for pid, raw, cat, langs in diffs:
            row = [pid, f"`{md_escape(raw)}`", str(cat)]
            for l in langs_present:
                v = langs.get(l)
                row.append(md_escape(f"{v[0]} / {v[1]}") if v else "—")
            emit("| " + " | ".join(row) + " |")
        emit()

    verdict = "红" if (red or leak_red or runner_red) else "绿"
    emit(f"## 结论：{verdict}" + ("（runner 失败）" if runner_red else "") + ("（比对红）" if red else "") + ("（泄漏红）" if leak_red else ""))
    os.makedirs(args.actual, exist_ok=True)
    with open(os.path.join(args.actual, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return 1 if (red or leak_red or runner_red) else 0


if __name__ == "__main__":
    sys.exit(main())
