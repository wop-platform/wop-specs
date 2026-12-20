# 金标来源

由 `conformance/run` 在各仓 `origin/main` 上自跑产出，不手工编辑。先把 `CONFORMANCE_SDK_CLONES_DIR` 指向六个 SDK 主 clone 所在目录，再跑：

```sh
CONFORMANCE_SDK_CLONES_DIR=<六个 SDK 主 clone 所在目录> conformance/run --jobs 2
cp "$TMPDIR"/conformance-golden-full/{ts,python,go,java,dotnet,php}.tsv conformance/golden/
```

跑的日期：2026-12-20 10:09:56–10:11:50（CST），并发 2。跑时 `uptime`：`10:09  up 25 days, 13:28, 26 users, load averages: 24.29 43.32 35.10`（本机另有其他构建在跑，load 1 分钟均值 24–61）。

## 各仓 main 提交

| lang | 仓库 | origin/main | 标题 |
|---|---|---|---|
| ts | wop-typescript-sdk | `5ea7c993` | Merge pull request #95 from wop-platform/fix/20261220-reject-no-slash-scheme |
| python | wop-python-sdk | `cca2df21` | fix(config): 空 host 网关地址按类别拒绝，不回显地址 (#66) |
| go | wop-go-sdk | `9ef649fa` | fix(config): 网关地址拒绝消息照旧回显不含 @ 的原串 (#53) |
| java | wop-java-sdk | `b2641f30` | Merge pull request #71 from wop-platform/fix/20261219-userinfo-host-only |
| dotnet | wop-dotnet-sdk | `27ac0026` | Merge pull request #75 from wop-platform/fix-gateway-url-reject |
| php | wop-php-sdk | `420f7144` | docs(readme): backupServerRoots 类型错误沿用解析器失败文案 (#45) |

## 耗时（并发 2）

| lang | 总 | prepare | run | 行数 |
|---|---|---|---|---|
| ts | 11s | 5s | 1s | 820 |
| python | 100s | 3s | 94s | 820 |
| go | 6s | 1s | 1s | 2461（含表头） |
| java | 7s | 3s | 1s | 1476 |
| dotnet | 92s | 5s | 84s | 820 |
| php | 12s | 7s | 1s | 1640 |
| **总计** | **114s** | | | 8037 |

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
| php | 8.6.0 (cli) NTS |
| composer | 2.10.3（`~/bin/composer.phar`） |
| OS | macOS 27.2.0 arm64 |

## 与 QA R3 合并后表的差异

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
