# QA 取证 R3：网关地址拒绝文案——合并后复检，公共任务书

你是 QA 的取证 worker。只跑命令、留证据、按格式回报。除本任务书和你的分仓附件（`/tmp/qa-r3/spec-<lang>.md`）明确写到的以外，不做分析、不做修复、不下通过/不通过的结论。

## 硬性限制

- 只读。不提交，不推送，不动任何远端分支、PR、MR，不改任何已有工作区：`~/sources/open-platform/<repo>` 的主检出、`~/orca/workspaces/` 和 `~/team-os/workspaces/` 下的目录一律不动。
- 不调用 compress（bili / context-mode 的压缩），也不调 ctx_execute。
- 证据只写 `/tmp/qa-r3/<lang>/`（先 `mkdir -p`），不写进仓库工作区。大输出重定向到文件，终端只打印摘要。
- 每次跑测试或构建前，把 `date -u` 和 `uptime` 追加到 `/tmp/qa-r3/<lang>/env.log`。
- 全机同时最多 2 个 worker 跑测试或构建。跑测试套件、构建时用 `/tmp/qa-r3/bin/with-slot.sh <lang> -- <命令>` 包起来，它自己排队。等了多久写进回报。
- 单条命令可能超过 10 分钟：放到后台跑（`nohup … > 日志 2>&1 &`，再轮询日志），不要因为前台超时就重跑。
- 回报时限：2026-12-19 17:55 UTC 前。到点有什么报什么，没跑完的写明「未跑完」和当时进度。

## 第 0 步：就位

1. 你的 Orca 工作区是本仓的一个 worktree。在里面 `git checkout --detach <M>`（合入后的 main，提交号见附件），把 `git rev-parse HEAD` 和 `git status --porcelain`（应为空）记进 `/tmp/qa-r3/<lang>/env.log`。对不上就停下回报。
2. 再建一个对照用的临时 detached worktree，指向合入前的 main：
   `git worktree add --detach "$TMPDIR/qa-r3-<lang>-before" <P>`
3. 两个提交的对象都在本地对象库里，不要 fetch。

## 第 1 步：合入后 main 上的测试

在 Orca 工作区（M）按仓库 `.github/workflows` 里 PR 触发的 job，本地复跑主链路：安装依赖、lint / 格式 / typecheck、全量测试、构建。带覆盖率的步骤本地不跑覆盖率，只跑测试；多版本矩阵只跑仓库 CI 的默认版本。每条命令记原文、退出码、关键输出行（用例数、失败数），写进 `/tmp/qa-r3/<lang>/ci.log`。失败照实记，不要修。

## 第 2 步：探针

### 输入

格式都是 `编号<TAB>JSON 字符串`：

- 官方 68 条：`/tmp/qa-ui/probes.jsonl`（A 组 17 条合法地址，B 组 17 条不含 `@` 的异常地址，C 组 34 条含 `@` 的地址）
- QA D 组 18 条：`/tmp/qa-ui/r2/probes-D.tsv`
- 本轮新增：`/tmp/qa-r3/probes-X.tsv`（45 条含 `@` 的畸形或带凭据地址）、`/tmp/qa-r3/probes-Y.tsv`（33 条不含 `@` 的地址）

共 164 条，一条不落。

### 入口

每个 SDK 都要走这五条入口：

1. JSON 配置加载的 `serverRoot`
2. 程序化构造（builder / fromConfig 等）的 `serverRoot`
3. `backupServerRoots[0]`：首项放探针，其余项用合法地址
4. 请求级 `serverRoot` 覆盖
5. `backupServerRoots[1]`：第二项放探针，首项合法

拒绝时必须断言零投递：传输层或 HTTP 客户端的调用次数为 0。接受时记下归一化后的地址。

### 上一轮的脚本

上一轮（R2）的探针脚本可以直接改造：脚本在 `/tmp/qa-ui/r2/work/<lang>/`，怎么跑、输出什么格式见 `/tmp/qa-ui/r2/results/<lang>/report.md`。先读这两处再动手。脚本里写死的提交号和路径换成这次的，输出目录换成 `/tmp/qa-r3/<lang>/`。

### 输出

在 P、M 两个检出上各跑一遍全部探针乘全部入口，写两个 TSV，列依次是：`编号  入口  状态  消息全文  归一化地址  投递次数`。状态取 `accept`、`reject`、`error`；崩溃或异常记 `error` 并附异常全文。

- `/tmp/qa-r3/<lang>/probe-before.tsv`（P）
- `/tmp/qa-r3/<lang>/probe-after.tsv`（M）

再用脚本比对，写 `/tmp/qa-r3/<lang>/compare.md`。每张表先写总条数和不同或违规的行数，再逐条列明细（编号、入口、输入、P 的消息、M 的消息）。

- T1 原串不含 `@` 的全部探针（A、B、Y 组）：P 与 M 的状态、消息是否逐字相同。列出所有不同。
- T2 A 组 17 条：P 与 M 是否都接受，归一化地址是否相同。列出所有不同。
- T3 含 `@` 的探针（C、D、X 组）在 M 上：逐条逐入口列状态与消息。消息里含 `@`，或含凭据片段的，单独标出来。凭据片段指原串最后一个 `@` 之前 authority 段里任一非空子串出现在消息里，例如 `user`、`pw`、`user:pw`、`u:p`、`%40`。只报 host 的那一句里的 host 不算凭据。D 组里不含 `@` 的行按 T1 处理。
- T4 状态从 P 到 M 变化的探针（接受变拒绝、拒绝变接受）。全部列出。
- T5 备用网关下标：准备三份 JSON，`backupServerRoots` 首项非法、第二项非法、数组里有类型错误（若该语言对类型错误报下标）。在 P 和 M 上分别取报错全文，写明报的是 `backupServerRoots[0]` 还是 `[1]`。
- T6 原串不含 `@`、但消息从 P 到 M 变了的行数。

不要为了让表好看去改探针输入、删行或过滤。表里有多少不同就写多少。

## 第 3 步：分仓专项

见 `/tmp/qa-r3/spec-<lang>.md`。

## 收尾

- 删掉你建的临时 worktree：`git worktree remove --force "$TMPDIR/qa-r3-<lang>-before"`，然后 `git worktree prune`。确认 `git worktree list` 里没有你建的目录。
- Orca 工作区保持 detached 在 M、没有未提交改动。不要删它。

## 回报

最后一条消息只写这些，不要写结论：

- 各步是否完成，证据文件路径
- T1 到 T6 每张表的总条数、不同或违规的行数
- 等槽位的时间，没做完的事
