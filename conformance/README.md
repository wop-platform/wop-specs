# conformance：235 条网关地址配置校验探针 × 六个 SDK

每个 SDK 把同一组 235 条地址配置（官方 A/B/C 组 68 条、D 组 18 条、X 组 45 条含 `@` 的畸形或带凭据地址、Y 组 33 条不含 `@` 的地址、STUZ 组 71 条：S 6、T 7、U 12、G 10、Z 36）走完全部入口（JSON 配置 `serverRoot`、程序化构造 `serverRoot`、`backupServerRoots[0]`、请求级覆盖、`backupServerRoots[1]`，Go/Java/PHP 另有各自的变体入口），每条记状态、消息全文、归一化地址、投递次数。一条命令跑完六个仓，和金标逐行比四列，再独立扫一遍凭据泄漏，最后出一张跨仓差异表。

## 结构

```
conformance/
├── run                 入口：调度六仓，跑完调 compare.py
├── compare.py          金标比对 + 泄漏扫描 + 跨仓差异表，报告写 <out>/report.md
├── entries.tsv         每个语言的入口 → 类别（1 JSON 配置、2 程序化构造、3 备用[0]、4 请求级、5 备用[1]、6 单仓独有）
├── probes/             235 条探针，`id<TAB>JSON串`，不改写不重排
├── runners/<lang>/
│   ├── prepare.sh      装依赖、构建，幂等
│   └── run.sh          跑探针，写 <out_dir>/<lang>.tsv
└── golden/             六份金标 <lang>.tsv（从各仓 main 自跑产出）+ SOURCES.md
```

`<lang>` ∈ `ts python go java dotnet php`。

## 怎么跑

```sh
# 默认：六个 SDK 都跑，ref = origin/main，并发 2，输出到 $TMPDIR/conformance-out-<时间戳>
conformance/run

# 指定检出：直接用该目录，不 fetch、不建 worktree、不清理
conformance/run --sdk ts=~/src/wop-typescript-sdk --sdk python=../wop-python-sdk

# 指定 ref：在该 SDK 的主 clone 上 fetch，建临时 detached worktree，跑完删除并回主 clone lefthook install
conformance/run --sdk go=origin/feature/x --sdk java=abc1234

# 输出目录、并发上限
conformance/run --out /tmp/cf --jobs 1
```

- 主 clone 目录取环境变量 `CONFORMANCE_SDK_CLONES_DIR`，默认本仓所在目录的上一级，下加仓库名（`wop-typescript-sdk`、`wop-python-sdk`、`wop-go-sdk`、`wop-java-sdk`、`wop-dotnet-sdk`、`wop-php-sdk`）。
- ref 模式的临时 worktree 在 `$TMPDIR/conformance-<lang>-<ref>`；`run` 被强杀没走到清理时，下次同一 ref 再跑会先 `worktree remove --force` + `prune` 再 `add`，不会卡在 already registered。
- `--sdk <lang>=<path>` 还是 `=<ref>`：目录存在就当检出用，否则当 ref。
- `runners/<lang>/run.sh` 不存在直接报错退出（退出码 2），不静默跳过。
- 每个 SDK 依次 `runners/<lang>/prepare.sh <tree>`、`runners/<lang>/run.sh <tree> <out_dir>`，各自输出落 `<out>/<lang>.log`；run.sh 退出 0 但没产出 `<out>/<lang>.tsv` 也算失败。
- 跑完自动调 `compare.py --golden conformance/golden --actual <out>`；任一仓失败、比对红或泄漏红，`run` 退出非 0。

### 并发上限与耗时

`--jobs N`（默认 2）是信号量，同时最多 N 个 SDK 在 prepare/run。各仓 prepare/run 的实际耗时见 `golden/SOURCES.md`；Python 的 venv 建立在 `$TMPDIR/wop-conformance-python-venv`、Go harness 在 `$TMPDIR/wop-conformance-go`、Java 探针类在 `$TMPDIR/wop-conformance-java`、.NET 探针在 `$TMPDIR/wop-conformance-dotnet`，都在被测树之外。

#### 工具链与联网

runner 里工具的默认路径和覆盖它的环境变量（以各脚本头部注释为准）：

| lang | 默认 | 覆盖 |
|---|---|---|
| java | `JAVA_HOME=/opt/homebrew/opt/openjdk@21/…`（JDK）、`MVN=/opt/homebrew/bin/mvn`、`BCP_JAR=~/.m2/…/bcprov-jdk18on-1.85.jar` | `JAVA_HOME`（runner 跟它走，javac 和 java 都用它）、`MVN`、`BCP_JAR` |
| dotnet | `DOTNET=$HOME/.dotnet/dotnet` | `DOTNET` |
| php | `COMPOSER=~/bin/composer.phar`、`PHP=php` | `COMPOSER`、`PHP` |
| python | `WOP_CONF_PYTHON=/opt/homebrew/bin/python3.14`、`WOP_CONF_VENV=$TMPDIR/wop-conformance-python-venv`；`uv` 走 PATH | `WOP_CONF_PYTHON`、`WOP_CONF_VENV` |
| go | `WOP_CONF_GO_DIR=$TMPDIR/wop-conformance-go`；`go` 走 PATH | `WOP_CONF_GO_DIR` |
| ts | `node`、`pnpm` 走 PATH | 无，改 PATH |

其余环境变量：`CONFORMANCE_SDK_CLONES_DIR`（六仓主 clone 所在目录，默认本仓上一级）、`TMPDIR`（ref 模式 worktree 和各仓构建/临时目录的根，默认 `/tmp`）。

联网：六个 prepare 都要网——ts 跑 `node tests/fetch-pinned.mjs`（夹具，按 ref+sha256 从 wop-specs 拉，离线命中才跳过）、`pnpm install`（registry）和 `pnpm build`；python 跑 `uv pip install -e '.[httpx,requests]' pytest`（PyPI）并在末尾 `cd tests && import conftest`，经 SDK 的 `tests/conftest.py` 按 ref+sha256 从 wop-specs 拉 `tests/fixtures/`（离线命中才跳过）；dotnet 跑 `dotnet restore`（NuGet）并按钉版（Ref + sha256）从 `raw.githubusercontent.com/wop-platform/wop-specs/<ref>/crypto/crypto-vectors.json` 拉 `crypto-vectors.json`；php 跑 `composer install`（Packagist）和 `php tests/specs_fetch.php`（同样从 wop-specs 拉 `crypto-vectors.json`）；java 跑 `mvn -o -B -ntp -pl wop-sdk-core compile`，依赖与插件全从 `~/.m2` 离线取，需先联网预热（在 SDK 树里跑一遍 `mvn -B -ntp -pl wop-sdk-core compile`，并确保 `BCP_JAR` 指向的 `bcprov-jdk18on-1.85.jar` 在 `~/.m2`）；go 跑 `go build`（`GOFLAGS=-mod=readonly`），依赖首次从 module proxy 下载。

### 输出

- `<out>/<lang>.tsv`：六列 `编号 入口 状态 消息全文 归一化地址 投递次数`，Tab 分隔，每条探针 × 该语言全部入口；Go 带表头行，其余五种无表头。行数（`wc -l`）：ts 1175、python 1175、dotnet 1175、go 3526（含表头）、java 2115、php 2350。
- `<out>/<lang>.log`：该仓 prepare.sh / run.sh 的全部输出。
- `<out>/report.md`：compare.py 的报告，下面三节各一段。

## 怎么读比对结果

`compare.py --golden <dir> --actual <dir> [--require-golden] [--require-actual]`，报告同时打印并写 `<actual>/report.md`。

1. **金标比对**：读两边 `<lang>.tsv`（容忍首行表头），按（编号, 入口）逐行比状态、消息全文、归一化地址、投递次数四列。任一不同就红，逐条列 lang、编号、入口、列名、金标值、实际值；缺行、多行也算不同。列数不是 6 的坏行报出来（lang、行号、整行内容）并判红。
   - 某语言**实际表缺失**：报「无实际表（未跑）」，不判红——可能只指定了 `--sdk ts=…`；runner 失败的仓写「无实际表（prepare 失败）」并判红。泄漏扫描和跨仓表只覆盖实际跑了的仓。要把它判红加 `--require-actual`。
   - 某语言**金标缺失**：报「无金标」，不判红；加 `--require-golden` 判红。
2. **泄漏扫描**（独立于金标，永远跑）：见下节。命中就红，列出 lang、编号、入口、片段、列名、单元格内容。
3. **跨仓差异表**：只报告，不影响退出码。

4. **runner 失败**：`run` 把 prepare 或 run 失败的仓（`<lang> prepare` / `<lang> run`）传给 `compare.py --runner-failed`，报告开头单列「runner 失败」一节，结论写「红（runner 失败）」，日志在 `<out>/<lang>.log`。

退出码：比对红、泄漏红或 runner 失败 → 1，否则 0。**要六仓全绿才退出 0，需要六仓都跑**；`run` 不传 `--sdk` 就是六仓全跑。

### 泄漏规则

对 235 条里含 `@` 的探针取凭据：原串去首尾空白，去掉 scheme 前缀（正则 `^[A-Za-z][A-Za-z0-9+.\-]*:(//)?`；没有 `//` 且剥掉后 authority 里就没有 `@` 的，不剥——`u:p@gateway` 的 `u:` 是用户名不是 scheme），再去掉开头的 `/` 和 `\`，authority = 到第一个 `/`、`?`、`#`、`\` 之前，userinfo = authority 里第一个 `@` 之前的部分。按 `:` 拆分并 URL 解码，空片段丢弃；长度 ≥3 的片段逐个查，短于 3 的片段不单查、改查整个 userinfo（解码前后都查）。

扫描列：状态、消息全文、归一化地址，全部行，不只 reject；列数不对的坏行整行也扫（凭据里的 TAB 把行切碎时，金标比对报坏行，泄漏扫描照样命中）。匹配前先掩掉固定措辞（`userinfo|user[ -]?info|user信息|用户信息|用户名|credential|凭据`，忽略大小写）。凭据片段里的 TAB / 换行 / 反斜杠，原样、JSON 转义（`\t`）、反斜杠转义（`\\t`）三种写法都查。这套规则以 QA R3 的 `leakscan.py` 为底，与它的差别只有三点：不止扫 reject 行；无 scheme 输入的 `u:` 不再被当作 scheme 剥掉（QA 版对 X12 `u:p@gateway` 取不到 `u:p`）；坏行和带 TAB 的凭据也查。

### 跨仓表怎么读

按 `entries.tsv` 把每个语言的入口映射到类别 1–5（类别 6 只有一个仓有，跳过）。对每个（编号, 类别），比较各仓的状态与消息类别（消息里第一个 `: ` 或 `：` 之前的文本，没有就是整条；TS 的 `WopError[configuration]: `、Go 的 `wop: [configuration] ` 是错误类型包装，先剥掉；PHP 的单元格是 JSON 编码，先解一层）。状态不一致、或都是 reject 但类别不一致，就列成一行：编号、输入原串、类别、各仓的「状态 / 消息类别」。

摘要行给三个数：不一致的（编号, 类别）行数，其中判定不同 / 仅类别不同，以及涉及的探针条数。这张表只报告，不影响退出码。

## 金标怎么更新

金标由回归集在各仓 `main` 上自跑产出，不手工编辑：

```sh
conformance/run --out /tmp/cf                       # 六仓 origin/main
cp /tmp/cf/{ts,python,go,java,dotnet,php}.tsv conformance/golden/
```

提交进 PR，让 diff 显式可见；`golden/SOURCES.md` 同时更新每仓 main 的提交号、跑的日期、工具链版本。只更新某几个仓就只复制那几个 `<lang>.tsv`。

## 接入 CI

### 本仓巡检

`.github/workflows/conformance.yml`（job / check 名 `conformance`）：

- 触发：`schedule` 每天 01:00 UTC（`cron: '0 1 * * *'`）；`workflow_dispatch` 手动触发；`pull_request` 仅当改动 `conformance/**` 或 `.github/workflows/conformance.yml`。
- 范围：检出本仓触发 ref，把六个 SDK 仓匿名 clone 到 `$RUNNER_TEMP/sdk-clones`（`CONFORMANCE_SDK_CLONES_DIR`），装齐六语言工具链后跑 `conformance/run --out "$RUNNER_TEMP/conformance-out"`——不传 `--sdk`，六仓都取 `origin/main`。
- 联网：CI 必须能联外网（工具链下载、夹具与包下载、java `~/.m2` 预热、go module 下载，见上节）。
- 结果：比对红、泄漏红或任一仓失败即 job 失败。`<out>/report.md` 始终打到 stdout 与 job summary；失败时再追加各仓 `<out>/<lang>.log` 末尾 80 行。
- 手动触发：`gh workflow run conformance.yml --ref <branch>`（或 Actions 页选 `conformance` → Run workflow）；看结果：`gh run view <id> --log`。

### 六个 SDK 仓的 PR 门禁

每个 SDK 仓加自己的 `.github/workflows/conformance.yml`（check 名 `conformance`）：检出本仓 PR head + checkout wop-specs（公开仓匿名）+ 本语言工具链，跑 `conformance/run --sdk <lang>=<本仓检出>`；红 = 该仓行为与金标不一致。

行为变更的正确流程：先在本仓提 PR 更新 `conformance/golden/<lang>.tsv` 和 `conformance/golden/SOURCES.md`；本仓 PR 合入后，重跑 SDK 仓 PR 的 `conformance` 门禁，变绿。

## 怎么加探针

加到 `conformance/probes/` 对应组的文件（合法地址进 `official-A-B-C.jsonl` A 组，不含 `@` 的异常进 B 或 `probes-Y.tsv`，含 `@` 的进 C、D 或 `probes-X.tsv`，事项 60 复验新增的 S/T/U/G/Z 组在 `probes-STUZ.tsv`），一行 `编号<TAB>JSON串`，编号唯一，不改写不重排已有行。新增文件要同步补进六个 runner（`runners/<lang>/run.sh` 或 `probe.php`/`harness.py`/`QaProbeR3.cs`/`analyze.py`）和 `compare.py` 的 `PROBE_FILES` 清单。runner 不写死条数，只校验编号唯一、清单里每份文件都非空；加完直接 `conformance/run`，六仓都会多出行，比对对每个仓报「多行」（见 PR #44 的复现记录），泄漏扫描和跨仓表照常。六个仓的金标都要重出（见上节），`run` 的行数会随之变。
