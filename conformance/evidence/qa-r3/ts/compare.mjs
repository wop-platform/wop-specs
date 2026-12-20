// 用法: node compare.mjs → 写 /tmp/qa-r3/ts/compare.md（T1–T6）
import { readFileSync, writeFileSync } from 'node:fs';
const D = '/tmp/qa-r3/ts';
const readLines = (f) => readFileSync(f, 'utf8').split('\n').filter((l) => l !== '');
const tsv = (f) => readLines(f).map((l) => l.split('\t'));
const probeFiles = ['/tmp/qa-ui/probes.jsonl', '/tmp/qa-ui/r2/probes-D.tsv', '/tmp/qa-r3/probes-X.tsv', '/tmp/qa-r3/probes-Y.tsv'];
const probes = probeFiles.flatMap((f) => tsv(f).map(([id, inputJson]) => ({ id, inputJson, raw: JSON.parse(inputJson), file: f })));
const ENTRIES = ['json', 'build', 'backup0', 'override', 'backup1'];
const EXTRA = ['unit', 'file', 'ctor', 'override-send', 'override-default', 'backup0-json', 'backup1-json', 'backup0-build', 'backup1-build', 'backup-mutated'];
const load = (suffix) => {
  const m = {};
  for (const [id, entry, status, msg, norm, calls] of tsv(`${D}/probe-${suffix}.tsv`)) m[`${id}\t${entry}`] = { status, msg, norm, calls: Number(calls) };
  return m;
};
const detail = (label) => {
  const m = {};
  for (const r of tsv(`${D}/probe-${label}-detail.tsv`)) m[`${r[0]}\t${r[1]}`] = { status: r[3], msg: r[3] === 'accept' ? '' : JSON.parse(r[4]), where: r[8], errJson: r[10] };
  return m;
};
const B = load('before'), A = load('after'), BX = load('before-extra'), AX = load('after-extra');
const DB = detail('before'), DA = detail('after');
const cell = (s) => String(s).replace(/\|/g, '\\|').replace(/\r?\n/g, '⏎');
const group = (id) => (id[0] === 'D' && id.startsWith('D') ? 'D' : id[0]);
const groupCount = {};
for (const p of probes) groupCount[group(p.id)] = (groupCount[group(p.id)] ?? 0) + 1;

// WHATWG 口径取 host（与 SDK 同样先去首部控制符、删制表/换行），取不到记空串
const whatwgHost = (raw) => {
  try {
    return new URL(raw.replace(/^[\u0000-\u0020]+|[\t\n\r]/g, '')).hostname;
  } catch {
    return '';
  }
};
// 最后一个 @ 之前、scheme 之后的整体（WHATWG 眼里的 userinfo 文本）
const credSeg = (raw) => {
  const i = raw.lastIndexOf('@');
  if (i < 0) return '';
  const pre = raw.slice(0, i);
  const m = /^[\u0000-\u0020]*[a-zA-Z][a-zA-Z0-9+.-]*:[/\\]*/.exec(pre);
  return m ? pre.slice(m[0].length) : pre;
};
// 消息里出现的凭据片段：凭据段整体、用户名（首个 : 之前）、口令（首个 : 之后）及其百分号解码形，
// 须含字母数字且在消息里两侧不紧贴字母数字（整词出现）才算；消息已先去掉所报 host
const credFragments = (seg, msg) => {
  const found = new Set();
  const ci = seg.indexOf(':');
  const parts = [seg, ci >= 0 ? seg.slice(0, ci) : '', ci >= 0 ? seg.slice(ci + 1) : ''];
  const variants = [];
  for (const part of parts) {
    variants.push(part);
    try {
      const d = decodeURIComponent(part);
      if (d !== part) variants.push(d);
    } catch {}
  }
  for (const v of variants) {
    if (!/[A-Za-z0-9]/.test(v)) continue;
    const re = new RegExp(`(^|[^A-Za-z0-9])${v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}([^A-Za-z0-9]|$)`);
    if (re.test(msg)) found.add(v);
  }
  return [...found];
};

const out = [];
const O = (s = '') => out.push(s);
const table = (head, rows) => {
  O(`| ${head.join(' | ')} |`);
  O(`|${head.map(() => '---').join('|')}|`);
  for (const r of rows) O(`| ${r.map(cell).join(' | ')} |`);
  O();
};

// 自检：164 条、每棵树 820 行、reject 必须零调用
const problems = [];
if (probes.length !== 164) problems.push(`探针数 ${probes.length} ≠ 164`);
for (const [name, m] of [['P', B], ['M', A]]) {
  if (Object.keys(m).length !== 820) problems.push(`${name} 主 TSV 行数 ${Object.keys(m).length} ≠ 820`);
  for (const [k, r] of Object.entries(m)) if (r.status === 'reject' && r.calls !== 0) problems.push(`${name} ${k} reject 但调用 ${r.calls} 次`);
  for (const [k, r] of Object.entries(name === 'P' ? BX : AX)) if (r.status === 'reject' && r.calls !== 0) problems.push(`${name} extra ${k} reject 但调用 ${r.calls} 次`);
}

O('# QA R3 · wop-typescript-sdk 探针比对（P=f17aa13 → M=e9c3012）');
O();
O(`- 探针 ${probes.length} 条（${Object.entries(groupCount).map(([g, n]) => `${g} 组 ${n}`).join('，')}），来源：` + probeFiles.map((f) => '`' + f + '`').join('、'));
O('- 主 TSV：`probe-before.tsv`（P）、`probe-after.tsv`（M），各 820 行 = 164 × 5 入口，列：编号 入口 状态 消息全文 归一化地址 投递次数；其余 10 条路径在 `probe-{before,after}-extra.tsv`（同列），逐路径明细（抛出阶段 where、调用 URL、错误类与抛出点）在 `probe-{before,after}-detail.tsv`。');
O('- 状态：`accept` = 校验放行且请求已交给传输层 / HTTP 客户端；`reject` = SDK 抛 `configuration` 类错误且零调用；`error` = 其余异常。');
O('- 投递次数 = mock transport 的 `send` 调用次数（含为走到备用候选而注入失败的调用）+ fetch 守卫命中次数；`backup0` 放行时为 2（primary 失败 1 + 探针 1），`backup1` 放行时为 3。');
O('- 入口对应的真实调用：`json` = `parseConfigJson(<JSON 配置>).serverRoot`；`build` = `buildConfig({...serverRoot}).serverRoot`；`backup0` = `WopClient.fromConfig({ backupServerRoots: [探针, 合法] })` + `execute`；`override` = `execute(..., { serverRoot: 探针 })`；`backup1` = `WopClient.fromConfig({ backupServerRoots: [合法, 探针] })` + `execute`。');
O('- 附加路径：`unit` = `validateGatewayUrl(v, "serverRoot")`；`file` = `load(<临时配置文件>)`；`ctor` = 直接构造 `WopClient.fromConfig({...serverRoot, transport})` + `execute`；`override-send` / `override-default` = `send` 的覆盖 / 默认 fetch 传输下的覆盖；`backup0-json`/`backup1-json`、`backup0-build`/`backup1-build` = 配置解析 / `buildConfig` 的 `backupServerRoots`；`backup-mutated` = 构造后 push 探针再 `execute`。');
O('- 自检：' + (problems.length === 0 ? '探针 164 条、两棵树主 TSV 各 820 行、所有 reject 行调用数均为 0。' : `发现 ${problems.length} 个问题，见文末。`));
O();

// T1
const noAt = probes.filter((p) => !p.raw.includes('@'));
const cmpRows = (list, entries, X, Y) =>
  list.flatMap((p) =>
    entries.map((e) => {
      const a = X[`${p.id}\t${e}`], b = Y[`${p.id}\t${e}`];
      return { p, e, a, b, same: a.status === b.status && a.msg === b.msg, normSame: a.norm === b.norm };
    }),
  );
const t1 = cmpRows(noAt, ENTRIES, B, A);
const t1d = t1.filter((r) => !r.same);
const t1x = cmpRows(noAt, EXTRA, BX, AX);
const t1xd = t1x.filter((r) => !r.same);
O('## T1 原串不含 `@` 的探针：P 与 M 的状态、消息逐字比对');
O();
O(`- 范围：原串不含 \`@\` 的探针 ${noAt.length} 条（${Object.entries(noAt.reduce((m, p) => ((m[group(p.id)] = (m[group(p.id)] ?? 0) + 1), m), {})).map(([g, n]) => `${g} 组 ${n}`).join('，')}）× 5 入口。`);
O(`- **总条数 ${t1.length}；状态或消息不同 ${t1d.length}**（其中状态变化 ${t1d.filter((r) => r.a.status !== r.b.status).length}，仅消息变化 ${t1d.filter((r) => r.a.status === r.b.status).length}）。`);
O(`- 附加 10 条路径：总条数 ${t1x.length}；不同 ${t1xd.length}。`);
O();
if (t1d.length) table(['编号', '入口', '输入', 'P 状态', 'P 的消息', 'M 状态', 'M 的消息'], t1d.map((r) => [r.p.id, r.e, r.p.inputJson, r.a.status, r.a.msg || `（接受，归一 ${r.a.norm}）`, r.b.status, r.b.msg || `（接受，归一 ${r.b.norm}）`]));
else O('（无不同）'), O();
if (t1xd.length) table(['编号', '附加路径', '输入', 'P 状态', 'P 的消息', 'M 状态', 'M 的消息'], t1xd.map((r) => [r.p.id, r.e, r.p.inputJson, r.a.status, r.a.msg || `（接受，归一 ${r.a.norm}）`, r.b.status, r.b.msg || `（接受，归一 ${r.b.norm}）`]));

// T2
const aProbes = probes.filter((p) => p.id.startsWith('A'));
const t2 = cmpRows(aProbes, ENTRIES, B, A);
const t2bad = t2.filter((r) => !(r.a.status === 'accept' && r.b.status === 'accept' && r.a.norm === r.b.norm));
const t2x = cmpRows(aProbes, EXTRA, BX, AX);
const t2xbad = t2x.filter((r) => !(r.a.status === 'accept' && r.b.status === 'accept' && r.a.norm === r.b.norm));
O('## T2 A 组 17 条：P 与 M 是否都接受、归一化地址是否相同');
O();
O(`- **总条数 ${t2.length}（${aProbes.length} 条 × 5 入口）；不同 ${t2bad.length}**（非 accept ${t2.filter((r) => r.a.status !== 'accept' || r.b.status !== 'accept').length}，归一化地址不同 ${t2.filter((r) => r.a.norm !== r.b.norm).length}）。`);
O(`- 附加 10 条路径：总条数 ${t2x.length}；不同 ${t2xbad.length}。`);
O();
table(['编号', '输入', 'P 归一化地址（5 入口一致）', 'M 归一化地址（5 入口一致）'], aProbes.map((p) => [p.id, p.inputJson, [...new Set(ENTRIES.map((e) => B[`${p.id}\t${e}`].norm))].join(' ｜ '), [...new Set(ENTRIES.map((e) => A[`${p.id}\t${e}`].norm))].join(' ｜ ')]));
if (t2bad.length) table(['编号', '入口', '输入', 'P 状态', 'P 的消息', 'M 状态', 'M 的消息'], t2bad.map((r) => [r.p.id, r.e, r.p.inputJson, r.a.status, r.a.msg, r.b.status, r.b.msg]));
if (t2xbad.length) table(['编号', '附加路径', '输入', 'P 状态', 'P 的消息', 'M 状态', 'M 的消息'], t2xbad.map((r) => [r.p.id, r.e, r.p.inputJson, r.a.status, r.a.msg, r.b.status, r.b.msg]));

// T3
const atProbes = probes.filter((p) => p.raw.includes('@'));
const t3 = atProbes.flatMap((p) => ENTRIES.map((e) => {
  const r = A[`${p.id}\t${e}`];
  const seg = credSeg(p.raw);
  const host = whatwgHost(p.raw);
  const msgNoHost = host ? r.msg.split(host).join('') : r.msg;
  const frags = r.msg ? credFragments(seg, msgNoHost) : [];
  // 固定文案段 = 最后一个「: 」之前的全部；去掉它后片段仍在，才算片段出自回显
  const fixed = /^(.*?: )[^: ]*$/.exec(r.msg)?.[1] ?? '';
  const echoFrags = fixed ? credFragments(seg, msgNoHost.replace(fixed, '')) : frags;
  const echo = r.msg.includes('@') && /:\/\/[^\s]*@/.test(r.msg.slice(fixed.length));
  return { p, e, r, seg, host, hasAt: r.msg.includes('@'), overlap: host !== '' && seg.includes(host), frags, echoFrags, echo, bad: r.msg.includes('@') || frags.length > 0 };
}));
const g3 = {};
for (const p of atProbes) g3[group(p.id)] = (g3[group(p.id)] ?? 0) + 1;
const st3 = (rs) => `accept ${rs.filter((r) => r.r.status === 'accept').length} / reject ${rs.filter((r) => r.r.status === 'reject').length} / error ${rs.filter((r) => r.r.status === 'error').length}`;
O('## T3 含 `@` 的探针在 M 上：逐条逐入口的状态与消息');
O();
O(`- 范围：原串含 \`@\` 的探针 ${atProbes.length} 条（${Object.entries(g3).map(([g, n]) => `${g} 组 ${n}`).join('，')}）× 5 入口。`);
O(`- **总条数 ${t3.length}；违规 ${t3.filter((r) => r.bad).length}**（消息含 \`@\`：${t3.filter((r) => r.hasAt).length} 行；消息含凭据片段：${t3.filter((r) => r.frags.length > 0).length} 行）。状态分布：${st3(t3)}；reject 行调用数非 0：${t3.filter((r) => r.r.status === 'reject' && r.r.calls !== 0).length}；凭据段与所报 host 重叠（不计）：${t3.filter((r) => r.overlap && !r.bad).length}。`);
const labelMsg = t3.find((r) => r.frags.length && !r.echoFrags.length)?.r.msg ?? '';
O(`- 含凭据片段的 ${t3.filter((r) => r.frags.length > 0).length} 行里：片段出现在回显里的 ${t3.filter((r) => r.echoFrags.length > 0).length} 行；片段只出现在固定文案里（去掉最后一个「: 」之前的固定文案后不再出现）的 ${t3.filter((r) => r.frags.length > 0 && !r.echoFrags.length).length} 行——此类消息形如「…: <host>」，固定文案段码位：${[...(labelMsg.slice(0, labelMsg.lastIndexOf(': ') + 2))].map((c) => c.codePointAt(0).toString(16)).join(' ')}。`);
O(`- 含 \`@\` 的 ${t3.filter((r) => r.hasAt).length} 行里：\`@\` 位于回显地址中的 ${t3.filter((r) => r.echo).length} 行。`);
O('- 凭据片段判定：取原串最后一个 `@` 之前、scheme 之后的文本为凭据段。消息先去掉 WHATWG 解析出的 host（只报 host 的那一句里的 host 不算凭据）；若消息仍含凭据段整体、用户名（首个 `:` 之前）或口令（首个 `:` 之后）——含其百分号解码形，且两侧不紧贴字母数字——记为含凭据片段并列出。另记「凭据段与所报 host 重叠」供参考，不计违规。')
O();
const nonRej = t3.filter((r) => r.r.status !== 'reject');
O(`### T3-a M 上非 reject 的行（${nonRej.length}）`);
O();
if (nonRej.length) table(['编号', '入口', '输入', 'M 状态', 'M 的消息', '归一化地址', '投递次数'], nonRej.map((r) => [r.p.id, r.e, r.p.inputJson, r.r.status, r.r.msg, r.r.norm, r.r.calls]));
else O('（无）'), O();
const viol = t3.filter((r) => r.bad);
O(`### T3-b 违规行（消息含 \`@\` 或含凭据片段，${viol.length}）`);
O();
if (viol.length) table(['编号', '入口', '输入', 'M 状态', 'M 的消息', '标记'], viol.map((r) => [r.p.id, r.e, r.p.inputJson, r.r.status, r.r.msg, [r.hasAt ? `含 @${r.echo ? '（在回显地址里）' : ''}` : '', r.frags.length ? `含凭据片段 ${r.frags.map((f) => JSON.stringify(f)).join('、')}${r.echoFrags.length ? '（出现在回显里）' : '（只出现在固定文案里，去掉固定文案后无）'}` : '', r.overlap ? '凭据段与所报 host 重叠（不计）' : ''].filter(Boolean).join('；')]));
else O('（无）'), O();
O(`### T3-c 全部行（${t3.length}）`);
O();
table(['编号', '入口', '输入', 'M 状态', 'M 的消息', '归一化地址', '投递次数', '标记'], t3.map((r) => [r.p.id, r.e, r.p.inputJson, r.r.status, r.r.msg, r.r.norm, r.r.calls, [r.hasAt ? `含 @${r.echo ? '（在回显地址里）' : ''}` : '', r.frags.length ? `含凭据片段 ${r.frags.map((f) => JSON.stringify(f)).join('、')}${r.echoFrags.length ? '（出现在回显里）' : '（只出现在固定文案里，去掉固定文案后无）'}` : '', r.overlap ? '凭据段与所报 host 重叠（不计）' : ''].filter(Boolean).join('；')]));

// T4
const t4 = cmpRows(probes, ENTRIES, B, A);
const t4d = t4.filter((r) => r.a.status !== r.b.status);
const t4x = cmpRows(probes, EXTRA, BX, AX);
const t4xd = t4x.filter((r) => r.a.status !== r.b.status);
const cnt = (rs, x, y) => rs.filter((r) => r.a.status === x && r.b.status === y).length;
O('## T4 状态从 P 到 M 变化的探针');
O();
O(`- 范围：全部 ${probes.length} 条 × 5 入口。**总条数 ${t4.length}；状态变化 ${t4d.length}**（接受变拒绝 ${cnt(t4d, 'accept', 'reject')}，拒绝变接受 ${cnt(t4d, 'reject', 'accept')}，其余 ${t4d.length - cnt(t4d, 'accept', 'reject') - cnt(t4d, 'reject', 'accept')}）。`);
O(`- 附加 10 条路径：总条数 ${t4x.length}；状态变化 ${t4xd.length}（接受变拒绝 ${cnt(t4xd, 'accept', 'reject')}，拒绝变接受 ${cnt(t4xd, 'reject', 'accept')}）。`);
O();
const t4row = (r) => [r.p.id, r.e, r.p.inputJson, r.a.status, r.a.msg || `（接受，归一 ${r.a.norm}）`, r.b.status, r.b.msg || `（接受，归一 ${r.b.norm}）`, `${DB[`${r.p.id}\t${r.e}`]?.where ?? ''} → ${DA[`${r.p.id}\t${r.e}`]?.where ?? ''}`];
if (t4d.length) table(['编号', '入口', '输入', 'P 状态', 'P 的消息', 'M 状态', 'M 的消息', '抛出阶段 P → M'], t4d.map(t4row));
if (t4xd.length) table(['编号', '附加路径', '输入', 'P 状态', 'P 的消息', 'M 状态', 'M 的消息', '抛出阶段 P → M'], t4xd.map(t4row));

// T5
const t5ids = ['T5-first', 'T5-second', 'T5-type-number', 'T5-type-null', 'T5-type-object', 'T5-type-nested', 'T5-type-boolean', 'T5-not-array'];
const idx = (msg) => (msg.match(/backupServerRoots\[(\d+)\]/) ?? [])[1];
O('## T5 备用网关下标');
O();
O(`- 三类 JSON：首项非法（\`T5-first\`）、第二项非法（\`T5-second\`）、数组含类型错误（\`T5-type-*\`，另试整字段不是数组 \`T5-not-array\`）。非法地址 \`http://bk-bad.example.com/gateway\`，合法地址 \`https://bk-good.example.com/gateway\`。\`json\` = \`parseConfigJson\`，\`file\` = \`load(<临时配置文件>)\`。`);
const t5rows = [];
for (const id of t5ids) {
  const r = tsv(`${D}/probe-after-detail.tsv`).find((x) => x[0] === id && x[1] === 'json');
  for (const e of ['json', 'file']) {
    const bm = DB[`${id}\t${e}`], am = DA[`${id}\t${e}`];
    t5rows.push([id, e, r[2], bm.msg, idx(bm.msg) === undefined ? '未报下标' : `[${idx(bm.msg)}]`, am.msg, idx(am.msg) === undefined ? '未报下标' : `[${idx(am.msg)}]`, bm.msg === am.msg ? '相同' : '不同']);
  }
}
O(`- 总条数 ${t5rows.length}；P 与 M 报错全文不同 ${t5rows.filter((r) => r[8] === '不同').length}。`);
O();
table(['JSON', '入口', 'backupServerRoots 输入', 'P 报错全文', 'P 报的下标', 'M 报错全文', 'M 报的下标', 'P/M'], t5rows);

// T6
const t6d = t1.filter((r) => r.a.msg !== r.b.msg);
const t6xd = t1x.filter((r) => r.a.msg !== r.b.msg);
O('## T6 原串不含 `@`、但消息从 P 到 M 变了的行数');
O();
O(`- **总条数 ${t1.length}（不含 \`@\` 的 ${noAt.length} 条 × 5 入口）；消息变化 ${t6d.length}**（按入口：${ENTRIES.map((e) => `\`${e}\` ${t6d.filter((r) => r.e === e).length}`).join('，')}；按探针 ${new Set(t6d.map((r) => r.p.id)).size} 条：${[...new Set(t6d.map((r) => r.p.id))].join(' ')}）。`);
O(`- 附加 10 条路径：总条数 ${t1x.length}；消息变化 ${t6xd.length}（按路径：${EXTRA.map((e) => `\`${e}\` ${t6xd.filter((r) => r.e === e).length}`).join('，')}）。`);
O();

if (problems.length) {
  O('## 自检发现的问题');
  O();
  for (const p of problems) O(`- ${p}`);
}
writeFileSync(`${D}/compare.md`, out.join('\n') + '\n', 'utf8');
console.log(JSON.stringify({
  probes: probes.length, groups: groupCount, noAt: noAt.length, at: atProbes.length,
  T1: [t1.length, t1d.length, t1x.length, t1xd.length], T2: [t2.length, t2bad.length, t2x.length, t2xbad.length],
  T3: [t3.length, t3.filter((r) => r.bad).length, t3.filter((r) => r.hasAt).length, t3.filter((r) => r.frags.length > 0).length, nonRej.length],
  T4: [t4.length, t4d.length, cnt(t4d, 'accept', 'reject'), cnt(t4d, 'reject', 'accept'), t4xd.length],
  T5: [t5rows.length, t5rows.filter((r) => r[8] === '不同').length], T6: [t1.length, t6d.length, t1x.length, t6xd.length], problems,
}));
