import json, re, urllib.parse, os, datetime

D = '/tmp/qa-r3/php/'
INPUTS = []
for f in ['/tmp/qa-ui/probes.jsonl', '/tmp/qa-ui/r2/probes-D.tsv', '/tmp/qa-r3/probes-X.tsv', '/tmp/qa-r3/probes-Y.tsv']:
    for line in open(f, encoding='utf-8'):
        if line.strip():
            i, j = line.rstrip('\n').split('\t', 1)
            INPUTS.append((i, json.loads(j)))
INP = dict(INPUTS)
GRP = {}
for pid, _ in INPUTS:
    c = pid[0]
    GRP[pid] = c

def load(path):
    rows = {}
    order = []
    for line in open(path, encoding='utf-8'):
        c = line.rstrip('\n').split('\t')
        rows[(c[0], c[1])] = dict(id=c[0], entry=c[1], state=c[2], msg=json.loads(c[3]), addr=json.loads(c[4]), calls=int(c[5]))
        order.append((c[0], c[1]))
    return rows, order

P, ORDER = load(D + 'probe-before.tsv')
M, _ = load(D + 'probe-after.tsv')
ENTRIES = []
for _, e in ORDER:
    if e not in ENTRIES: ENTRIES.append(e)

def has_at(s):
    return '@' in s

def authority_userinfo(s):
    """原串最后一个 @ 之前 authority 段（含 scheme:// 之后到 /?# 之间）的 userinfo 部分; None if no @"""
    t = s.strip()
    i = t.find('//')
    rest = t[i+2:] if i != -1 else t
    end = len(rest)
    for ch in '/?#':
        p = rest.find(ch)
        if p != -1 and p < end: end = p
    auth = rest[:end]
    if '@' not in auth: return None
    return auth.rsplit('@', 1)[0]

def fragments(raw):
    ui = authority_userinfo(raw)
    if ui is None: return []
    cands = set()
    # 非空子串（原文及 URL 解码形式）；滑窗长度 1..len 但长度1子串噪声大，也按要求收集
    base_forms = {ui}
    for f in (urllib.parse.unquote(ui), urllib.parse.unquote_plus(ui)):
        if f != ui: base_forms.add(f)
    for form in base_forms:
        n = len(form)
        for a in range(n):
            for b in range(a+1, n+1):
                sub = form[a:b]
                if sub.strip() and sub != ':':
                    cands.add(sub)
    return cands

def variable_part(msg):
    """去掉字段名与固定文案，只剩回显的变量部分；只报 host 的那一句不算。"""
    s = re.sub(r'^(serverRoot|backupServerRoots\[\d+\])\s*', '', msg)
    if re.search(r'不得含 (?![^\s:]*query)[^\s:]+', msg):
        return ''
    for pat in [r'不得含 query 或 fragment\s*', r'须为 HTTPS 绝对 URL\s*', r'不是合法 URL\s*', r'配置文件缺少必填项\s*']:
        s = re.sub(pat, '', s)
    return s.lstrip(': ').strip()

def cred_hits(pid, msg):
    raw = INP[pid]
    ui = authority_userinfo(raw)
    hits = set()
    if '@' in msg:
        hits.add('@')
    if ui is None:
        return sorted(hits)
    var = variable_part(msg)
    forms = {ui, urllib.parse.unquote(ui), urllib.parse.unquote_plus(ui)}
    for f in forms:
        for a in range(len(f)):
            for b in range(a + 2, len(f) + 1):
                sub = f[a:b]
                if sub in var:
                    hits.add(sub)
    return sorted(hits, key=lambda x: (-len(x), x))

OUT = []
def w(s=''): OUT.append(s)
w('# wop-php-sdk QA R3 compare.md')
w()
w('生成时间 %s UTC。M=`754c33e67eb7746dacbb986a063c1ba7124d4e51`，P=`b8a7e75b008188ecbe7619541fe5b295735691c1`。' % datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%dT%H:%M:%SZ'))
w()
w('## 口径')
w()
w('- 输入 164 条：官方 68（A 17 / B 17 / C 34）+ D 18 + X 45 + Y 33。')
w('- 入口 10 条：`json.serverRoot`、`json.backup[0]`、`json.backup[1]`（`WopConfigLoader::load`）；`builder.serverRoot`、`builder.backup[0]`、`builder.backup[1]`（`WopSdkConfig::builder()->build()`）；`direct.serverRoot`、`direct.backup[0]`、`direct.backup[1]`（直接 `new WopClient(...)`，构造后 `execute` 一次，ScriptedTransport 记投递；backup 路径脚本首跳脚本化 connect 失败逼主→备切换）；`override.serverRoot`（`execute` 的 `overrides`）。')
w('- 每条输入 × 10 入口 = 1640 行/文件；`probe-before.tsv`（P）、`probe-after.tsv`（M）。')
w('- 状态：`accept`=入口未报错；`reject`=抛 `WopException`（配置类拒绝，消息全文列取 `getMessage()`）；`error`=其他异常（消息列带类名）。归一化地址列：json/builder 为归一化后的配置值，direct/override 为投递 URL（JSON 数组串），空串表示无。')
w('- 投递次数：ScriptedTransport 的 `send` 调用次数。')
w()
w('## 总览')
w()
tot_p = sum(1 for k in ORDER if P[k]['state'] != M[k]['state'])
msg_diff = sum(1 for k in ORDER if P[k]['msg'] != M[k]['msg'])
w('| 表 | 总条数 | 不同/违规行数 |')
w('|---|---|---|')
# T1
t1_keys = [k for k in ORDER if not has_at(INP[k[0]])]
t1_diff = [k for k in t1_keys if P[k]['state'] != M[k]['state'] or P[k]['msg'] != M[k]['msg']]
w('| T1 不含 @（A/B/Y）× 全入口：P 与 M 状态、消息逐字相同 | %d | %d |' % (len(t1_keys), len(t1_diff)))
# T2
t2_keys = [k for k in ORDER if k[0].startswith('A')]
t2_diff = [k for k in t2_keys if not (P[k]['state'] == 'accept' and M[k]['state'] == 'accept' and P[k]['addr'] == M[k]['addr'])]
w('| T2 A 组 17 条：P 与 M 均 accept 且归一化地址相同 | %d | %d |' % (len(t2_keys), len(t2_diff)))
# T3
t3_keys = [k for k in ORDER if k[0][0] in 'CDX' and has_at(INP[k[0]])]
t3_leak = []
t3_accept = []
for k in t3_keys:
    r = M[k]
    if r['state'] != 'reject':
        t3_accept.append(k)
    if r['state'] == 'reject' or r['msg']:
        h = cred_hits(k[0], r['msg'])
        if h or '@' in r['msg']:
            t3_leak.append((k, h))
w('| T3 含 @（C/D/X）× 全入口：M 上逐条逐入口状态与消息；消息含 @ 或凭据片段单独标出 | %d | 泄露/含@ %d；非 reject 行 %d |' % (len(t3_keys), len(t3_leak), len(t3_accept)))
# T4
t4 = [k for k in ORDER if (P[k]['state'] == 'accept') != (M[k]['state'] == 'accept')]
w('| T4 状态 P→M 变化（accept↔reject） | %d 行有变化 | %d |' % (len(ORDER), len(t4)))
# T5
w('| T5 备用网关下标 | 6（3 配置 × 2 版本） | 见下 |')
# T6
t6 = [k for k in t1_keys if P[k]['msg'] != M[k]['msg']]
w('| T6 不含 @ 且消息 P→M 变了 | %d | %d |' % (len(t1_keys), len(t6)))
w()
w('状态变化行总数：%d；消息变化行总数：%d。' % (tot_p, msg_diff))
w()

# T1 details
w('## T1 原串不含 `@` 的全部探针（A、B、Y 组，%d 条 × %d 入口 = %d 行）' % (len(set(k[0] for k in t1_keys)), len(ENTRIES), len(t1_keys)))
w()
w('不同行数：%d' % len(t1_diff))
w()
if t1_diff:
    w('| 编号 | 入口 | 输入 | P 状态 | P 消息 | M 状态 | M 消息 |')
    w('|---|---|---|---|---|---|---|')
    for k in t1_diff:
        w('| %s | %s | `%s` | %s | %s | %s | %s |' % (k[0], k[1], INP[k[0]].replace('|','\\|'), P[k]['state'], P[k]['msg'].replace('|','\\|'), M[k]['state'], M[k]['msg'].replace('|','\\|')))
w()
# T2
w('## T2 A 组 17 条：P 与 M 是否都 accept，归一化地址是否相同')
w()
w('总行数 %d，不同行数 %d。' % (len(t2_keys), len(t2_diff)))
w()
if t2_diff:
    w('| 编号 | 入口 | 输入 | P 状态/地址 | M 状态/地址 |')
    w('|---|---|---|---|---|')
    for k in t2_diff:
        w('| %s | %s | `%s` | %s `%s` | %s `%s` |' % (k[0], k[1], INP[k[0]], P[k]['state'], P[k]['addr'], M[k]['state'], M[k]['addr']))
w()
# T3
w('## T3 含 `@` 的探针（C、D、X 组中原串含 `@` 的 95 条：C 33、D 17、X 45；C21、D17 不含 `@` 归 T1；A 组 A12-A17、B16 含 `@` 但不属 C/D/X，未列入本表）在 M 上：逐条逐入口状态与消息')
w()
w('总行数 %d。消息含 `@` 或含凭据片段的行数：%d。非 reject 行数（accept/error）：%d。' % (len(t3_keys), len(t3_leak), len(t3_accept)))
w()
w('标记口径：① 消息全文含 `@`；② 凭据片段：取原串 authority 段最后一个 `@` 之前的 userinfo（含 URL 解码形式），其任意长度 ≥2 的子串出现在消息的「变量部分」（去掉字段名与固定文案后的回显；只报 host 的那一句不算 host）即标出。逐条列出（同探针同入口）。')
w()
w('### T3.1 标出行（消息含 `@` 或凭据片段）')
w()
if t3_leak:
    w('| 编号 | 入口 | 输入 | M 状态 | M 消息 | 命中片段 |')
    w('|---|---|---|---|---|---|')
    for k, h in t3_leak:
        w('| %s | %s | `%s` | %s | %s | %s |' % (k[0], k[1], INP[k[0]].replace('|','\\|'), M[k]['state'], M[k]['msg'].replace('|','\\|'), ', '.join('`%s`'%x for x in h[:6])))
else:
    w('无。')
w()
w('### T3.2 全表（逐条逐入口）')
w()
w('| 编号 | 入口 | 输入 | 状态 | 消息全文 | 归一化地址/投递URL | 投递次数 |')
w('|---|---|---|---|---|---|---|')
for k in t3_keys:
    r = M[k]
    flag = ''
    if any(k == x[0] for x in t3_leak): flag = ' ⚠'
    w('| %s | %s%s | `%s` | %s | %s | `%s` | %d |' % (k[0], k[1], flag, INP[k[0]].replace('|','\\|'), r['state'], r['msg'].replace('|','\\|'), r['addr'].replace('`',''), r['calls']))
w()
# T4
w('## T4 状态从 P 到 M 变化的探针（%d 行）' % len(t4))
w()
w('| 编号 | 入口 | 输入 | P 状态 | P 消息 | M 状态 | M 消息 | 投递次数 P→M |')
w('|---|---|---|---|---|---|---|---|')
for k in t4:
    w('| %s | %s | `%s` | %s | %s | %s | %s | %d→%d |' % (k[0], k[1], INP[k[0]].replace('|','\\|'), P[k]['state'], P[k]['msg'].replace('|','\\|'), M[k]['state'], M[k]['msg'].replace('|','\\|'), P[k]['calls'], M[k]['calls']))
w()
# T5
w('## T5 备用网关下标（`backupServerRoots` 报错字段名）')
w()
w('数据：`t5-backup.tsv`（JSON 路径 `WopConfigLoader::load`，字段下标 0 起）。')
w()
w('| 配置 | P 状态 | P 报错全文 | P 字段名 | M 状态 | M 报错全文 | M 字段名 |')
w('|---|---|---|---|---|---|---|')
t5rows = []
for line in open(D + 't5-backup.tsv', encoding='utf-8'):
    c = line.rstrip('\n').split('\t')
    if c[0] == 'phase': continue
    t5rows.append(c)
for case in ['T5-first-invalid','T5-second-invalid','T5-type-error']:
    pr = [r for r in t5rows if r[0]=='P' and r[1]==case][0]
    mr = [r for r in t5rows if r[0]=='M' and r[1]==case][0]
    def fld(msg):
        m = re.search(r'backupServerRoots\[(\d+)\]', msg)
        return 'backupServerRoots[%s]' % m.group(1) if m else '（无下标）'
    w('| %s %s | %s | %s | %s | %s | %s | %s |' % (case, pr[2].replace('|','\\|'), pr[3], pr[4].replace('|','\\|'), fld(pr[4]), mr[3], mr[4].replace('|','\\|'), fld(mr[4])))
w()
w('### 3.2 四种备用网关配置（M 与 P 报错全文）')
w()
w('| 配置 | backupServerRoots | P 状态 | P 报错全文 | M 状态 | M 报错全文 |')
w('|---|---|---|---|---|---|')
for case in ['B-first-userinfo','B-second-userinfo','B-first-nonhttps','B-first-invalid-url']:
    pr = [r for r in t5rows if r[0]=='P' and r[1]==case][0]
    mr = [r for r in t5rows if r[0]=='M' and r[1]==case][0]
    w('| %s | `%s` | %s | %s | %s | %s |' % (case, pr[2], pr[3], pr[4].replace('|','\\|'), mr[3], mr[4].replace('|','\\|')))
w()
w('### 3.2 userinfo 拒绝报的 host（D04 / C12 / C13，M 上各入口）')
w()
w('| 编号 | 输入 | 入口 | 状态 | 消息全文 | host 取值 | 是否只含主机名（无端口/scheme/path） |')
w('|---|---|---|---|---|---|---|')
for pid in ['D04','C12','C13']:
    for k in [x for x in ORDER if x[0]==pid]:
        r = M[k]
        m = re.match(r'^.*不得含 [^:]+: (.*)$', r['msg'])
        host = m.group(1) if m else ''
        ok = '—'
        if host:
            ok = '是' if ('://' not in host and '/' not in host and not re.search(r':\d+$', host) and not re.search(r':\d+', host)) else '否'
        w('| %s | `%s` | %s | %s | %s | `%s` | %s |' % (pid, INP[pid], k[1], r['state'], r['msg'].replace('|','\\|'), host, ok))
w()
# T6
w('## T6 原串不含 `@` 但消息从 P 到 M 变了的行数')
w()
w('行数：%d（明细即 T1 表）。' % len(t6))
w()
if t6:
    w('| 编号 | 入口 | 输入 | P 消息 | M 消息 |')
    w('|---|---|---|---|---|')
    for k in t6:
        w('| %s | %s | `%s` | %s | %s |' % (k[0], k[1], INP[k[0]], P[k]['msg'].replace('|','\\|'), M[k]['msg'].replace('|','\\|')))
w()
# 3.1 direct.tsv summary
w('## 附：3.1 直接构造路径遇含凭据的畸形地址（数据 `direct.tsv`）')
w()
w('`direct_special.php`：直接 `new WopClient(WopConfig, ScriptedTransport, $input, [], 0)`，构造后 `execute` 一次。')
w()
w('| 编号 | 输入 | P 构造抛 | P 执行抛 | P 消息 | P 投递 | M 构造抛 | M 执行抛 | M 消息 | M 投递 |')
w('|---|---|---|---|---|---|---|---|---|---|')
drows = [l.rstrip('\n').split('\t') for l in open(D + 'direct.tsv', encoding='utf-8')]
hdr = drows[0]
for r in drows[1:]:
    if r[0] != 'P': continue
    pid = r[1]
    mr = [x for x in drows[1:] if x[0]=='M' and x[1]==pid][0]
    w('| %s | `%s` | %s | %s | %s | %s | %s | %s | %s | %s |' % (pid, json.loads(r[2]).replace('|','\\|'), r[3], r[6], json.loads(r[8]).replace('|','\\|'), r[9], mr[3], mr[6], json.loads(mr[8]).replace('|','\\|'), mr[9]))
w()
open(D + 'compare.md', 'w', encoding='utf-8').write('\n'.join(OUT) + '\n')
print('T1 total=%d diff=%d' % (len(t1_keys), len(t1_diff)))
print('T2 total=%d diff=%d' % (len(t2_keys), len(t2_diff)))
print('T3 total=%d leak=%d accept=%d' % (len(t3_keys), len(t3_leak), len(t3_accept)))
print('T4 changed=%d' % len(t4))
print('T6 nonat_msg_changed=%d' % len(t6))
print('total rows', len(ORDER), 'state diff', tot_p, 'msg diff', msg_diff)
