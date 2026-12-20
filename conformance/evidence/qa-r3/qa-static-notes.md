# QA R3 静态核对笔记（2026-12-19 17:00–17:05 UTC，QA 本人）

## 合并不丢改动（SHA 级）

| PR | merge commit | 父提交 | 树等同性 |
|---|---|---|---|
| wop-specs#42 | b02c5bad | dfa95b7 + 7e082b95 | 真合并；`git merge-tree --write-tree dfa95b7 7e082b95` → 1c1cc62d == merge 树（自动合并，无手工改动）；相对 dfa95b7 只动 wop-sdk-config-spec.md（+17/−11）；相对 head 只多 main 侧 #41 的 apiEnv/apiVer 一行（wop-sdk-spec.md + config-spec L332），与本批无关 |
| wop-typescript-sdk#94 | e9c3012b | f17aa13 + 7958938c | merge 树 b42698b9 == head 树 |
| wop-php-sdk#44 | 754c33e6 | 单父 b8a7e75（squash） | merge 树 beafb3f7 == head 树 88ce8a4c |
| wop-dotnet-sdk#75 | 27ac0026 | c2d5835 + 0377eb91 | merge 树 0fb43b57 == head 树 |
| wop-java-sdk#71 | b2641f30 | 53a20e5 + ca5cccb4 | merge 树 e2ae0961 == head 树 |
| wop-go-sdk#51 | 48676ad0 | 86628ed + 0fe14446 | merge 树 193eece8 == head 树（#51 分支含两提交：c48ae93 首轮 + 0fe1444 二轮 README 文案与 0 起索引） |
| wop-go-sdk#52 | e0cb6de3 | 48676ad + dd28ad87 | 真合并；auto-merge 树 4b98a968 == merge 树；相对 head 只多 #51 的 README.md/README.en.md（+17 行） |
| wop-python-sdk#64 | 446be285 | 单父 f5dbb62（squash） | merge 树 2904d9d9 == head 树 dca5346b |

远端 main 当前 SHA 与上表 merge commit 逐仓一致（git ls-remote / gh api）。

## CI（gh api check-runs，merge commit）

- specs 4/4 success；TS 18/18 success；PHP 6/6 success；dotnet 11/11 success；java 13 success + 1 skipped；go#51 4/4、go#52 4/4 success；python #64 20 success + 1 skipped。
- python #65（head 5d158096，OPEN/MERGEABLE/CLEAN，base main，6 files +151/−16，1 commit）：22 checks 绿 + 3 skipped（Chief 16:48Z 报；我 gh pr view 核对 state/head/mergeable）。

## Python #65 ≡ 本地 ea9230f

- `tree(ea9230f)` = `tree(5d158096)` = f3fdf26496acd1b809dcd7e4700dd13e4b61078e（逐字节相同）
- `git show | git patch-id --stable` 两者都是 7a07694a01a6
- 5d158096 的父是 446be285（现 main）；ea9230f 的父是 dca5346b（#64 的旧 head）

## 规格（b02c5bad，docs/specs/wop-sdk-config-spec.md）

- L220/226：非法 URL 行补「解析不出非空 host 且原串含 `@` 时不回显地址，仅 `<字段> 不是合法 URL`」
- L221/222/223/225/227：回显剥离 userinfo；backupServerRoots 示例改 `[0]`/`[1]`
- L224：新增 userinfo 行：`\`<字段> 不得含 userinfo: <host>\``，host 不含 userinfo/scheme/path/端口；解析不出 host 时 `不得含 userinfo`（不带 host），优先于「不是合法 URL」；空 `https://@host` 放行、`https://:@host` 拒绝
- L234 通则：只报 host；其余回显剥离 userinfo 后地址；解析不出非空 host 的地址：原串含 `@` 不回显只报类别，原串不含 `@` 照旧回显原地址；类别按现有判定顺序
- L236：`backupServerRoots[i]` 的 i 是数组下标从 0 起，六 SDK 一致；同数组类型错误同下标
- L357 §6.3、L491 K 表、L724+ 附录 A.8/B 同步

## 各仓源码（main 上）

- TS `src/config/url.ts`：hasAt → 解析失败时不回显；`!url.hostname && hasAt` → 不是合法 URL；rawUserInfo 正则先清洗（去首部 ≤U+0020、去 \t\n\r、scheme 后任意个 / 或 \）→ `:@` 变形拒；echo() 剥 userinfo 用 url.href；userinfo 拒绝 `不得含 userinfo: ${url.hostname}`
- TS 测试：`解析不出 host：原串含 @ 只报类别，不含 @ 的 foo:// 文案与改动前相同`（foo:///user:pw@host、x:/user:pw@host、foo://）；`:@ 经控制符、制表符、反斜杠或少斜杠变形后仍按非空 userinfo 拒绝`（\u0001https://:@gateway\gateway、ht\ttps://:@gateway、https::@gateway、https:\\:@gateway\gateway）；failover.spec 请求级覆盖 `:@` 用例
- TS README：L124+ 两条破坏性变更；L144 构造路径句改为「backupServerRoots 逐项…（serverRoot 与 backupServerRoots 均拒绝含 userinfo…）；程序化传入的 serverRoot 例外，在首次请求时校验」
- PHP：`backupServerRoots[$index]`（0 起）；解析失败：rawUserInfo 非空 → `不得含 userinfo`（无 host），否则 `不是合法 URL` +（含 @ ? '' : ': '.$trimmed）；stripUserInfo 回显；userinfo → host 去掉畸形端口；WopClient::normalizeGatewayRoot 捕获 WopException 时含 @ 原样上抛（直接构造拒绝）
- PHP 测试：testDirectConstructUserInfoServerRootRejectedBeforeDelivery、testDirectConstructCredentialedMalformed*、testBackupRootUserInfoRejected、testUnparsableUrlWithoutAtEchoesAddress 等
- .NET `ConfigValidator.ValidateGatewayUrl`：TryCreate 失败 → HasNonEmptyUserInfo → `不得含 userinfo`；否则含 @ 不回显、不含 @ 回显；echo 规则；userinfo → host；空/空白 → `不是合法 URL`（去掉 ': '+value，与 main 不同，见下）。README 两条破坏性变更
- Java `ConfigUrlUtils.validateGatewayUrl`：plainEcho；catch → `不是合法 URL`+plainEcho；非 HTTPS/query → host!=null 时剥离重建、否则 plainEcho；userInfo 非空 → `不得含 userinfo`(+: host)；host null → `不是合法 URL`+plainEcho。ConfigValidator.java 与 main 相同（`backupServerRoots[" + i + "]"` 0 起）。README L81+ 破坏性变更
- Go `config/parse.go`：`validateBackupServerRoot(i, …)` 0 起；url.Parse err → echoRaw；scheme=="" || (host=="" && userInfo=="") → `不是合法 URL`+echoSuffix；非 HTTPS/query → echoSuffix；userinfo → host 或空。README（go51 合入）含空备用项、0 起索引、拒绝文案；README.en.md 同步
- Python #65 `_validator.py`：`enumerate(raw.backup_server_roots)` 0 起；echo = 含 @ ? '' : ': '+trimmed；解析异常 → 不是合法 URL{echo}；hostname 存在时 echo 剥 userinfo（netloc 含 @ 时）；hostname 不存在且含 @ → echo 保持 ''。README 新增「破坏性变更」小节

## 待并入的观察（非阻断候选）

- 空白输入 B01 `""` / B02 `"   "` 的「unit / 程序化」路径：TS、.NET 在 main-before 是 `serverRoot 不是合法 URL: <原值>`，二轮返工后是 `serverRoot 不是合法 URL`（无后缀）。Q1 清单里我只列了 B06/B07/B08/B10/B13/B14/B15/B17，未含 B01/B02；R2 时 TS 已如此（当时记为文案变化）。Java 空白仍回显 `: null`/`:    `（e748 列「Java 空值回显…不随本批」）。PHP 空白仍 `: <value>`。Go 空串走 `不是合法 URL: 空值`。Python 空白 `不是合法 URL: <空>`。→ 交报告时说明
