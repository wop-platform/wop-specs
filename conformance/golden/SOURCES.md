# 金标来源

由 `conformance/run` 在各仓 `origin/main` 上自跑产出，不手工编辑。先把 `CONFORMANCE_SDK_CLONES_DIR` 指向六个 SDK 主 clone 所在目录，再跑：

```sh
CONFORMANCE_SDK_CLONES_DIR=<六个 SDK 主 clone 所在目录> conformance/run --jobs 2
cp "$TMPDIR"/conformance-golden-full/{ts,python,go,java,dotnet,php}.tsv conformance/golden/
```

跑的日期：2026-12-20 13:09:41–13:12:40（CST），并发 2；PHP 金标在 wop-php-sdk#48 合入后先于 13:33:19–13:33:41 按 origin/main 重跑（21s），再于 13:48 用 CI 同版 PHP 8.4.29（Linux 容器 `php:8.4-cli`）复跑定稿（2350 行；本机 macOS PHP 8.4/8.5/8.6 的 `parse_url` 会把非 ASCII path 字节替换成 `_`，G07 中文路径拒绝消息会因 `json_encode` 失败写成空串，与 CI Linux 不一致）。跑时 `uptime`：首轮 `13:09  up 25 days, 16:28, 27 users, load averages: 12.90 18.39 18.61`；PHP 重跑 `13:33  up 25 days, 16:52, 26 users, load averages: 17.03 18.89 18.43`。首轮跑 ts/python/go/java/dotnet（ts 主 clone fetch 瞬时失败未产出），随后补跑 ts 与 php。

java 金标 2026-12-22 按 wop-java-sdk PR #74（`nonts-fix-java` head `c222f7331a`，`fix(config): 网关 URL 校验保留路径原始百分号编码`）在本地重跑更新：仅 A11 9 行（`https://gw.example.com/path x` → `...path%20x`）与 Y31 9 行（`https://gw.example.com/../gateway` → `.../%2e%2e/gateway`）变化，其余 2097 行逐字节不变，运行 `conformance/run --sdk java=<pr74 tree>` 得绿（无跨仓不一致）。

## 各仓 main 提交

| lang | 仓库 | origin/main | 标题 |
|---|---|---|---|
| ts | wop-typescript-sdk | `f125d500` | fix(config): 网关 URL 拒绝空主机与 authority 反斜杠 (#96) |
| python | wop-python-sdk | `25f29960` | fix(config): 拒绝 authority 含反斜杠的网关地址，核心破坏性变更补空主机记录 (#67) |
| go | wop-go-sdk | `9ef649fa` | fix(config): 网关地址拒绝消息照旧回显不含 @ 的原串 (#53) |
| java | wop-java-sdk | `c222f7331a` | fix(config): 网关 URL 校验保留路径原始百分号编码（PR #74 head；A11/Y31 两探针 18 行按修复后行为更新） |
| dotnet | wop-dotnet-sdk | `27ac0026` | Merge pull request #75 from wop-platform/fix-gateway-url-reject |
| php | wop-php-sdk | `6065ca2f` | fix(config): 直接构造入口仅保留回环 HTTP 地址回退 (#48) |

## 耗时（并发 2）

| lang | 行数 |
|---|---|
| ts | 1175 |
| python | 1175 |
| go | 3526（含表头） |
| java | 2115 |
| dotnet | 1175 |
| php | 2350 |
| **总计** | **11516** |

python、dotnet 的 run 时间与机器负载强相关（load 60 时 dotnet run 约 110s）。

## 工具链

| 工具 | 版本 |
|---|---|
| node | v26.15.0 |
| pnpm | 10.28.1 |
| python | 3.14.11（`/opt/homebrew/bin/python3.14`，uv 建 venv） |
| uv | 0.13.15 |
| go | go1.27.5 darwin/arm64 |
| java | OpenJDK 21.0.13.1——runner 跟 `JAVA_HOME` 走，这是出金标这台机器的 `JAVA_HOME`（`/opt/homebrew/opt/openjdk@21`）；没设 `JAVA_HOME` 时 prepare.sh 默认也是这个路径 |
| mvn | Apache Maven 3.10.3（`-o` 离线） |
| dotnet | SDK 9.0.317、8.0.424（`~/.dotnet`，探针按 net8.0 构建） |
| php | 8.6.0 (cli) NTS；最终 PHP 金标用 CI 同版 PHP 8.4.29（Linux 容器 `php:8.4-cli`）生成，本机 PHP 8.4.29/8.5.13/8.6.0 的 `parse_url` 对非 ASCII path 行为不同（见上） |
| composer | 2.10.3（`~/bin/composer.phar`） |
| OS | macOS 27.2.0 arm64 |

## 本轮（235 条探针）与上一版金标的差异

新增探针 `probes-STUZ.tsv` 71 条（S 6、T 7、U 12、G 10、Z 36；由 `/tmp/qa-r4/probes-S.tsv` 6 条与 `/tmp/qa-r4/probes-extra.tsv` 71 条去重得到，S01–S06 在两份文件重复）。相对上一版 164 条金标：

- ts：新增 355 行；旧 164 条中 6 个探针（B08、X03、Y14、Y15、Y16、Y20）共 30 行变化，来自 wop-typescript-sdk#96；新增行与 QA R8 实测（`/tmp/qa-r8/item60/ts/out-head/probe-head.tsv` 355 行）逐行一致。
- python：新增 355 行；旧 164 条中 Y20 5 行变化，来自 wop-python-sdk#67；新增行与 QA R8 实测（`/tmp/qa-r8/item60/py/extra-head.tsv` 355 行）逐行一致。
- go：新增 1065 行；旧行零差异。
- java：新增 639 行；旧行零差异。
- dotnet：新增 355 行；旧行零差异。
- php：新增 710 行；旧行变化来自 wop-php-sdk#46 与 #48。按 origin/main `6065ca2f` 重跑：相对上一版金标仅 G07 的 10 个消息全文单元格由空串变为「serverRoot / backupServerRoots[i] 须为 HTTPS 绝对 URL: http://…/中文」。与 QA R8（`/tmp/qa-r8/item60/php/extra-head.tsv`，#46 head 852b5d1，本机 PHP 8.6 实测）相比：T01–T07、G01–G10、Z34 的 3 个 direct 入口由 accept 改为 reject（18 条 × 3 = 54 行，符合 #48 预期）；其余行状态一致，另有 G07 的 7 个非 direct 行因 PHP 8.4 Linux 保留中文消息、本机 PHP 8.6 空串而消息不同；回环地址（A09/A10 等）direct 仍 accept。

## 与 QA R3 合并后表的差异（历史，164 条时）

QA R3 合并后表对应的是合入前的 main（ts e9c3012b、python 710020ed、go e0cb6de3、java b2641f30、dotnet 27ac0026、php 754c33e6）。按（编号, 入口）逐行比四列，差异全部落在合入后的四个 PR 里，java、dotnet 逐字节一致：

| lang | 编号 | 归因 | 入口数 | 变化 |
|---|---|---|---|---|
| ts | C33、X01、X04、X13 | wop-typescript-sdk#95 | 各 5 | 仅消息全文改为「<字段> 不是合法 URL」（原为「不得含 user-info: <host>」） |
| ts | C34、Y03、Y04 | wop-typescript-sdk#95 | 各 5 | accept→reject，归一化清空，投递 override 1→0 / backup0 2→0 / backup1 3→0，消息「<字段> 不是合法 URL」 |
| python | C18 | wop-python-sdk#66 | 5 | accept→reject，归一化清空，override 投递 1→0，消息「<字段> 不是合法 URL」 |
| go | Y22 | wop-go-sdk#53 | 15 | 消息后缀改回原串 `HTTP://gw.example.com/gateway`（原为小写） |
| php | — | wop-php-sdk#45 | — | 只改 README，零差异 |
| java | — | — | — | 零差异 |
| dotnet | — | — | — | 零差异 |

合计 ts 74 列 / 7 条探针、python 16 列 / 1 条、go 15 列 / 1 条，其余 0。六仓泄漏扫描 0 命中。
