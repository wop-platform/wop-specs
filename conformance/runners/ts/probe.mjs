// QA R3 探针（改造自 /tmp/qa-ui/r2/work/ts/probe.mjs）
// 用法（cwd = 被测树，tsx 从该树的 node_modules 解析）:
//   node --import tsx probe.mjs <treeDir> <label> <outDir> <probes.tsv>...
//   环境变量 MAIN_ENTRIES：写进主 TSV 的入口（默认五条 json,build,backup0,override,backup1）
// 输出:
//   <outDir>/probe-<label>.tsv         主 TSV，列: 编号 入口 状态 消息全文 归一化地址 投递次数
//   <outDir>/probe-<label>-extra.tsv   其余入口（unit/file/ctor/override-send/override-default/
//                                       backup0-json/backup1-json/backup0-build/backup1-build/backup-mutated），列同上
//   <outDir>/probe-<label>-detail.tsv  明细 12 列: id path inputJson status resultJson attempts delivered
//                                       fetch where urlsJson errJson{name,category,at} note
// 状态: accept = 校验放行且请求已交给传输层/HTTP 客户端；reject = SDK 以 configuration 类错误拒绝且零调用；
//       error = 其余异常（非 configuration 错误、原生异常、harness 缺陷），附异常全文
// 投递次数 = mock transport 的 send 调用次数（含注入失败的调用）+ fetch 守卫命中次数
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , treeDir, label, outDir, ...probeFiles] = process.argv;
if (!treeDir || !label || !outDir || probeFiles.length === 0) {
  console.error('usage: node --import tsx probe.mjs <treeDir> <label> <outDir> <probes.tsv>...');
  process.exit(2);
}
mkdirSync(outDir, { recursive: true });
const imp = (p) => import(pathToFileURL(join(treeDir, p)).href);

// fetch 守卫：harness 运行期间任何真实网络调用都被记录并拒绝（不允许出网）
let fetchCalls = 0;
const fetchUrls = [];
const realFetch = globalThis.fetch;
globalThis.fetch = async (input) => {
  fetchCalls++;
  fetchUrls.push(typeof input === 'string' ? input : (input?.url ?? String(input)));
  throw Object.assign(new Error('QA fetch guard: unexpected network call'), { code: 'QA_FETCH_GUARD' });
};
// 静音 SDK 的请求日志行
const realInfo = console.info;
const realLog = console.log;
console.info = () => {};
console.log = () => {};

const { validateGatewayUrl, parseConfigJson, buildConfig, load } = await imp('src/config/index.ts');
const { WopClient } = await imp('src/client.ts');
const { WopError } = await imp('src/error.ts');

function readTsv(file) {
  const rows = [];
  for (const line of readFileSync(file, 'utf8').split('\n')) {
    if (!line.trim()) continue;
    const tab = line.indexOf('\t');
    rows.push([line.slice(0, tab), line.slice(tab + 1)]);
  }
  return rows;
}
const all = probeFiles.flatMap(readTsv);
const MAIN_ENTRIES = (process.env.MAIN_ENTRIES ?? 'json,build,backup0,override,backup1').split(',');

const vectors = JSON.parse(readFileSync(join(treeDir, 'tests/fixtures/crypto-vectors.json'), 'utf8'));
const PRIMARY = 'https://primary.example.com/gateway';
const BK_OK = 'https://bk-ok.example.com/gateway';
const REQ_PATH = '/v1/order';
const base = (over = {}) => ({
  appKey: 'app_001',
  suite: 'WOP-RSA3072-SHA256',
  merchantPrivateKey: vectors.keys.rsa3072.privatePkcs8B64,
  platformPublicKey: vectors.keys.rsa3072.publicSpkiB64,
  serverRoot: PRIMARY,
  backupServerRoots: [],
  expiredSeconds: 1800,
  httpClient: { connectTimeout: 10_000, readTimeout: 30_000, maxRetryCount: 3 },
  ...over,
});

// 脚本化 transport：前 failFirstN 次调用模拟连接阶段失败（ECONNREFUSED），其余返回 200 空响应
function scripted(failFirstN) {
  const urls = [];
  let ok = 0;
  return {
    urls,
    get delivered() {
      return ok;
    },
    async send(request) {
      urls.push(request.url);
      if (urls.length <= failFirstN) {
        throw Object.assign(new Error('connect ECONNREFUSED'), { code: 'ECONNREFUSED' });
      }
      ok++;
      return { status: 200, headers: {}, body: '{}' };
    },
  };
}
const strip = (url) => (url.endsWith(REQ_PATH) ? url.slice(0, -REQ_PATH.length) : url);

const rows = [];
const errInfo = (e) =>
  e && typeof e === 'object'
    ? { name: e.constructor?.name ?? typeof e, category: 'category' in e ? e.category : null }
    : { name: typeof e, category: null };
const fullText = (e) => {
  const i = errInfo(e);
  const msg = e && typeof e === 'object' && 'message' in e ? String(e.message) : String(e);
  return `${i.name}${i.category === null ? '' : `[${i.category}]`}: ${msg}`;
};
const isReject = (e) => e instanceof WopError && e.category === 'configuration';
const whereThrown = (e) => {
  const m = /\/(src\/[^):\s]+:\d+):\d+/.exec(String(e?.stack ?? ''));
  return m ? m[1] : '';
};
function rec(id, path, inputJson, status, o) {
  rows.push({
    id,
    path,
    inputJson,
    status,
    msg: o.msg ?? '',
    norm: o.norm ?? '',
    calls: o.calls ?? 0,
    delivered: o.delivered ?? 0,
    fetch: o.fetch ?? 0,
    where: o.where ?? '',
    at: o.err ? whereThrown(o.err) : '',
    urls: o.urls ?? [],
    err: o.err ?? null,
    note: o.note ?? '',
  });
}
function syncPath(id, path, inputJson, fn) {
  try {
    rec(id, path, inputJson, 'accept', { norm: fn(), where: 'sync' });
  } catch (e) {
    rec(id, path, inputJson, isReject(e) ? 'reject' : 'error', { msg: fullText(e), where: 'sync', err: e });
  }
}
// 真实入口：fromConfig → (execute|send)。slot = 探针候选在调用序列中的下标
async function clientPath(id, path, inputJson, failFirst, slot, body) {
  const t = scripted(failFirst);
  const f0 = fetchCalls;
  const ctx = { where: 'construct' };
  let sdkError = null;
  try {
    sdkError = await body(t, ctx);
  } catch (e) {
    sdkError = e;
  }
  const fetch = fetchCalls - f0;
  const fUrls = fetchUrls.slice(f0);
  const calls = t.urls.length + fetch;
  const slotUrl = t.urls[slot] ?? fUrls[slot - t.urls.length];
  if (calls > 0) {
    // 校验放行，请求已交给传输层 / HTTP 客户端；归一地址取探针槽位实际收到的 URL
    let norm = slotUrl === undefined ? '' : strip(slotUrl);
    let note = '';
    if (slotUrl === undefined) {
      note = '探针槽位无调用（与更靠前候选归一后重复被去重，或覆盖被忽略）';
    }
    rec(id, path, inputJson, 'accept', { norm, calls, delivered: t.delivered, fetch, urls: [...t.urls, ...fUrls], note });
  } else if (sdkError !== null) {
    rec(id, path, inputJson, isReject(sdkError) ? 'reject' : 'error', { msg: fullText(sdkError), where: ctx.where, err: sdkError });
  } else {
    rec(id, path, inputJson, 'error', { msg: 'QA-HARNESS-BUG: 放行但零调用', where: ctx.where });
  }
}
// 运行一次 SDK 调用并返回其抛出的错误（不吞错：错误由 clientPath 判定并记录）
async function attempt(fn) {
  try {
    await fn();
    return null;
  } catch (e) {
    return e;
  }
}

let canaries = [];
const tmpDir = join(outDir, `tmp-cfg-${label}`);
rmSync(tmpDir, { recursive: true, force: true });
mkdirSync(tmpDir, { recursive: true });
try {
  for (const [id, inputJson] of all) {
    const value = JSON.parse(inputJson);
    syncPath(id, 'unit', inputJson, () => validateGatewayUrl(value, 'serverRoot'));
    syncPath(id, 'json', inputJson, () => parseConfigJson(JSON.stringify(base({ serverRoot: value }))).serverRoot);
    syncPath(id, 'build', inputJson, () => buildConfig(base({ serverRoot: value })).serverRoot);
    const file = join(tmpDir, `${id}.json`);
    writeFileSync(file, JSON.stringify(base({ serverRoot: value })), 'utf8');
    syncPath(id, 'file', inputJson, () => load(file).serverRoot);
    const jsonBackups = (list) => parseConfigJson(JSON.stringify(base({ backupServerRoots: list }))).backupServerRoots;
    const buildBackups = (list) => buildConfig(base({ backupServerRoots: list })).backupServerRoots;
    syncPath(id, 'backup0-json', inputJson, () => jsonBackups([value, BK_OK])[0]);
    syncPath(id, 'backup1-json', inputJson, () => jsonBackups([BK_OK, value])[1]);
    syncPath(id, 'backup0-build', inputJson, () => buildBackups([value, BK_OK])[0]);
    syncPath(id, 'backup1-build', inputJson, () => buildBackups([BK_OK, value])[1]);
    // 直接构造：fromConfig({...serverRoot, transport}) + execute
    await clientPath(id, 'ctor', inputJson, 0, 0, async (t, ctx) => {
      const client = WopClient.fromConfig(base({ serverRoot: value, transport: t }));
      ctx.where = 'execute';
      return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
    });
    for (const name of ['override', 'override-send']) {
      await clientPath(id, name, inputJson, 0, 0, async (t, ctx) => {
        const client = WopClient.fromConfig(base({ transport: t }));
        ctx.where = 'execute';
        return attempt(() =>
          client[name === 'override' ? 'execute' : 'send']('POST', REQ_PATH, '{"a":1}', { serverRoot: value }),
        );
      });
    }
    // 默认 fetch 传输：放行 → fetch 守卫被触发；拒绝 → fetch 0 次
    await clientPath(id, 'override-default', inputJson, 0, 0, async (t, ctx) => {
      const client = WopClient.fromConfig(base());
      ctx.where = 'execute';
      return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}', { serverRoot: value }));
    });
    // 候选序 backup0: primary(连接失败) → probe → ok；backup1: primary(连接失败) → ok(连接失败) → probe
    await clientPath(id, 'backup0', inputJson, 1, 1, async (t, ctx) => {
      const client = WopClient.fromConfig(base({ backupServerRoots: [value, BK_OK], transport: t }));
      ctx.where = 'execute';
      return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
    });
    await clientPath(id, 'backup1', inputJson, 2, 2, async (t, ctx) => {
      const client = WopClient.fromConfig(base({ backupServerRoots: [BK_OK, value], transport: t }));
      ctx.where = 'execute';
      return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
    });
    // 构造后改写：程序化路径下 client.config.backupServerRoots 与调用方数组是同一引用
    await clientPath(id, 'backup-mutated', inputJson, 1, 1, async (t, ctx) => {
      const config = base({ transport: t });
      const client = WopClient.fromConfig(config);
      ctx.where = 'execute';
      config.backupServerRoots.push(value);
      return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
    });
  }

  // T5 备用网关下标：三份 JSON（首项非法 / 第二项非法 / 数组含类型错误）
  const BAD = 'http://bk-bad.example.com/gateway';
  const GOOD = 'https://bk-good.example.com/gateway';
  const t5 = [
    ['T5-first', [BAD, GOOD]],
    ['T5-second', [GOOD, BAD]],
    ['T5-type-number', [GOOD, 123]],
    ['T5-type-null', [GOOD, null]],
    ['T5-type-object', [GOOD, { url: BAD }]],
    ['T5-type-nested', [GOOD, [BAD]]],
    ['T5-type-boolean', [GOOD, true]],
    ['T5-not-array', BAD],
  ];
  for (const [id, list] of t5) {
    const inputJson = JSON.stringify(list);
    const json = JSON.stringify(base({ backupServerRoots: list }));
    syncPath(id, 'json', inputJson, () => parseConfigJson(json).backupServerRoots);
    const file = join(tmpDir, `${id}.json`);
    writeFileSync(file, json, 'utf8');
    syncPath(id, 'file', inputJson, () => load(file).backupServerRoots);
  }

  // 金丝雀（阳性对照）：合法地址在同一 harness 下确实会投递到预期地址
  const OK1 = 'https://ok1.example.com/gateway';
  const OK2 = 'https://ok2.example.com/gateway';
  canaries = [];
  const canary = async (name, expectNorm, expectCalls, failFirst, slot, body) => {
    const before = rows.length;
    await clientPath(`CANARY-${name}`, 'canary', JSON.stringify(slot === 0 ? OK1 : OK2), failFirst, slot, body);
    const r = rows[before];
    const ok = r.status === 'accept' && r.norm === expectNorm && r.calls === expectCalls;
    canaries.push({ name, ok, status: r.status, norm: r.norm, calls: r.calls });
  };
  await canary('override', OK1, 1, 0, 0, async (t, ctx) => {
    const client = WopClient.fromConfig(base({ transport: t }));
    ctx.where = 'execute';
    return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}', { serverRoot: OK1 }));
  });
  await canary('backup1', OK2, 3, 2, 2, async (t, ctx) => {
    const client = WopClient.fromConfig(base({ backupServerRoots: [BK_OK, OK2], transport: t }));
    ctx.where = 'execute';
    return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
  });
  await canary('override-default', OK1, 1, 0, 0, async (t, ctx) => {
    const client = WopClient.fromConfig(base());
    ctx.where = 'execute';
    return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}', { serverRoot: OK1 }));
  });
  await canary('backup-mutated', OK2, 2, 1, 1, async (t, ctx) => {
    const config = base({ transport: t });
    const client = WopClient.fromConfig(config);
    ctx.where = 'execute';
    config.backupServerRoots.push(OK2);
    return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
  });
  const BADURL = 'http://canary-bad.example.com/gateway';
  const expectReject = async (name, failFirst, slot, body) => {
    const before = rows.length;
    await clientPath(`CANARY-${name}`, 'canary', JSON.stringify(BADURL), failFirst, slot, body);
    const r = rows[before];
    canaries.push({ name, ok: r.status === 'reject' && r.calls === 0 && r.msg !== '', status: r.status, norm: r.norm, calls: r.calls });
  };
  await expectReject('ctor-bad', 0, 0, async (t, ctx) => {
    const client = WopClient.fromConfig(base({ serverRoot: BADURL, transport: t }));
    ctx.where = 'execute';
    return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
  });
  await expectReject('override-bad', 0, 0, async (t, ctx) => {
    const client = WopClient.fromConfig(base({ transport: t }));
    ctx.where = 'execute';
    return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}', { serverRoot: BADURL }));
  });
  for (const [name, list, slot] of [
    ['backup0-bad', [BADURL, BK_OK], 1],
    ['backup1-bad', [BK_OK, BADURL], 2],
  ]) {
    await expectReject(name, slot, slot, async (t, ctx) => {
      const client = WopClient.fromConfig(base({ backupServerRoots: list, transport: t }));
      ctx.where = 'execute';
      return attempt(() => client.execute('POST', REQ_PATH, '{"a":1}'));
    });
  }
} finally {
  rmSync(tmpDir, { recursive: true, force: true });
  console.info = realInfo;
  console.log = realLog;
  globalThis.fetch = realFetch;
}

const main = rows.filter((r) => !r.id.startsWith('CANARY-') && !r.id.startsWith('T5-') && MAIN_ENTRIES.includes(r.path));
const extra = rows.filter((r) => !r.id.startsWith('CANARY-') && !r.id.startsWith('T5-') && !MAIN_ENTRIES.includes(r.path));
const tsv = (r) => [r.id, r.path, r.status, r.msg, r.status === 'accept' ? r.norm : '', r.calls].join('\t');
const detail = (r) =>
  [
    r.id,
    r.path,
    r.inputJson,
    r.status,
    JSON.stringify(r.status === 'accept' ? r.norm : r.msg),
    r.urls.length - r.fetch,
    r.delivered,
    r.fetch,
    r.where,
    JSON.stringify(r.urls),
    r.err ? JSON.stringify({ ...errInfo(r.err), at: r.at }) : '',
    r.note,
  ].join('\t');
writeFileSync(join(outDir, `probe-${label}.tsv`), main.map(tsv).join('\n') + '\n', 'utf8');
writeFileSync(join(outDir, `probe-${label}-extra.tsv`), extra.map(tsv).join('\n') + '\n', 'utf8');
writeFileSync(join(outDir, `probe-${label}-detail.tsv`), rows.map(detail).join('\n') + '\n', 'utf8');

const counts = {};
for (const r of main) counts[`${r.status}`] = (counts[`${r.status}`] ?? 0) + 1;
const badCanary = canaries.filter((c) => !c.ok);
const rejectWithCalls = rows.filter((r) => r.status === 'reject' && r.calls !== 0).length;
console.log(
  `${label}: probes=${all.length} rows=${rows.length} main=${main.length} extra=${extra.length} ` +
    `main-status=${JSON.stringify(counts)} fetch-guard-total=${fetchCalls} reject-with-calls=${rejectWithCalls}`,
);
console.log(`canaries: ${JSON.stringify(canaries)}`);
process.exit(badCanary.length > 0 ? 3 : 0);
