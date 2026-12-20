using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using Wop.Sdk;

/// <summary>QA R3 探针（wop-dotnet-sdk）：235 条探针 × 5 入口；拒绝时断言零投递（计数用 HttpMessageHandler）。
/// usage: QaProbeR3 &lt;label&gt; &lt;outDir&gt; &lt;crypto-vectors.json&gt; &lt;conformance/probes 目录&gt;</summary>
static class QaProbeR3
{
    static readonly JsonSerializerOptions Json = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    // 五个探针文件（官方 A/B/C、D、X、Y、STUZ）：顺序固定；所在目录 conformance/probes/ 由 args[3] 传入。
    static readonly string[] ProbeFileNames = { "official-A-B-C.jsonl", "D.tsv", "probes-X.tsv", "probes-Y.tsv", "probes-STUZ.tsv" };
    const string Primary = "https://primary.example.com/gateway";
    const string BackupA = "https://backup0.example.com/gateway";
    const string BackupB = "https://backup1.example.com/gateway";
    const string ApiPath = "/v1/order";

    static JsonElement _keys;
    static int _seq;
    static int _escaped;

    static string K(string field) => _keys.GetProperty("rsa3072").GetProperty(field).GetString()!;
    static string J(string s) => JsonSerializer.Serialize(s, Json);
    static string J(IReadOnlyList<string> xs) => JsonSerializer.Serialize(xs, Json);

    sealed class CountingHandler : HttpMessageHandler
    {
        public int Count;
        public readonly List<string> Urls = new();

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Count++;
            Urls.Add(request.RequestUri?.AbsoluteUri ?? "<null>");
            return Task.FromResult(new HttpResponseMessage(System.Net.HttpStatusCode.OK)
            {
                Content = new ByteArrayContent(Array.Empty<byte>()),
            });
        }
    }

    sealed class Row
    {
        public string Id = "", Entry = "", Status = "", Msg = "", Norm = "";
        public int Count;
        public string Note = "";
    }

    static string Esc(string s)
    {
        var r = s.Replace("\\", "\\\\").Replace("\t", "\\t").Replace("\n", "\\n").Replace("\r", "\\r");
        if (r != s) _escaped++;
        return r;
    }

    static string Tsv(Row r) => $"{r.Id}\t{r.Entry}\t{r.Status}\t{Esc(r.Msg)}\t{Esc(r.Norm)}\t{r.Count}\n";

    static (string Status, string Msg, string Note) Cls(Exception e)
    {
        if (e is WopException w)
            return ("reject", w.Message, "WopException code=" + w.ErrorCode + " type=" + e.GetType().FullName);
        return ("error", e.ToString(), "type=" + e.GetType().FullName);
    }

    static string ConfigJson(string serverRoot, string? backupsRaw, bool withServerRoot = true)
    {
        var sb = new StringBuilder();
        sb.Append("{\n  \"appKey\": \"demo-app\",\n  \"suite\": \"WOP-RSA3072-SHA256\",\n");
        sb.Append("  \"merchantPrivateKey\": ").Append(J(K("privatePkcs8B64"))).Append(",\n");
        sb.Append("  \"platformPublicKey\": ").Append(J(K("publicSpkiB64"))).Append(",\n");
        if (withServerRoot)
            sb.Append("  \"serverRoot\": ").Append(J(serverRoot)).Append(",\n");
        if (backupsRaw != null)
            sb.Append("  \"backupServerRoots\": ").Append(backupsRaw).Append(",\n");
        sb.Append("  \"expiredSeconds\": 1800\n}\n");
        return sb.ToString();
    }

    static WopSdkConfig LoadViaFile(string json)
    {
        var path = Path.Combine(Path.GetTempPath(), "qa-r3-dn-" + Environment.ProcessId + "-" + (++_seq) + ".json");
        File.WriteAllText(path, json, new UTF8Encoding(false));
        try { return WopConfigLoader.Load(path); }
        finally { try { File.Delete(path); } catch { } }
    }

    static WopClientBuilder BaseBuilder() => WopClient.Builder()
        .AppKey("demo-app")
        .Suite("WOP-RSA3072-SHA256")
        .MerchantPrivateKey(K("privatePkcs8B64"))
        .PlatformPublicKey(K("publicSpkiB64"))
        .MaxRetryCount(3);

    /// <summary>经计数 handler 发一笔；返回投递之后才抛出的异常全文（没抛则 null）。</summary>
    static string? Exec(WopClient client, CountingHandler h, string? serverRoot)
    {
        try
        {
            client.Execute("POST", ApiPath, Encoding.UTF8.GetBytes("{\"a\":1}"), SecurityLevel.L0, null, null, serverRoot);
            return null;
        }
        catch (Exception e) { return "post-delivery exception: " + e; }
    }

    /// <summary>Build() 会把归一化结果写回 builder 的内部属性（WopClient.cs BuildInternal）；读不到返回 null。</summary>
    static object? Internal(object o, string prop) =>
        o.GetType().GetProperty(prop, BindingFlags.Instance | BindingFlags.NonPublic)?.GetValue(o);

    static string NormOf(object? v) => v as string ?? "-";

    static string RootOf(string url) => url.EndsWith(ApiPath, StringComparison.Ordinal)
        ? url.Substring(0, url.Length - ApiPath.Length) : url;

    static void SetFailure(Row r, CountingHandler h, Exception e, bool delivered)
    {
        var c = Cls(e);
        r.Count = h.Count;
        if (delivered && h.Count > 0)
        {
            r.Status = "accept";
            r.Note = c.Note + " | " + c.Msg.Replace("\n", " ").Replace("\r", " ");
        }
        else
        {
            r.Status = c.Status;
            r.Msg = c.Msg;
            r.Note = c.Note;
        }
    }

    // 入口 1 / 3 / 5：JSON 配置加载（serverRoot；backupServerRoots[0]；backupServerRoots[1]）
    static Row EntryConfig(string id, string input, string? backupsRaw, int? backupPos)
    {
        var r = new Row { Id = id, Entry = backupPos switch { null => "config", 0 => "backup0", _ => "backup1" } };
        var h = new CountingHandler();
        try
        {
            var cfg = LoadViaFile(ConfigJson(backupPos.HasValue ? Primary : input, backupsRaw));
            r.Norm = backupPos.HasValue ? cfg.BackupServerRoots[backupPos.Value] : cfg.ServerRoot;
            r.Status = "accept";
            r.Note = Exec(BaseBuilder().GatewayBaseUrl(cfg.ServerRoot).BackupServerRoots(cfg.BackupServerRoots)
                .Build(new HttpClientTransport(h, Primary)), h, null) ?? "";
            r.Count = h.Count;
        }
        catch (Exception e) { SetFailure(r, h, e, r.Status == "accept"); }
        return r;
    }

    // 入口 2：程序化构造 WopClient.Builder().GatewayBaseUrl(...)
    static Row EntryBuilder(string id, string input, IReadOnlyList<string>? backups, int? backupPos)
    {
        var r = new Row { Id = id, Entry = backupPos switch { null => "builder", 0 => "backup0", _ => "backup1" } };
        var h = new CountingHandler();
        try
        {
            var b = BaseBuilder();
            b = backupPos.HasValue ? b.GatewayBaseUrl(Primary).BackupServerRoots(backups!) : b.GatewayBaseUrl(input);
            var client = b.Build(new HttpClientTransport(h, Primary));
            if (backupPos.HasValue)
            {
                var list = (IReadOnlyList<string>?)Internal(b, "BackupServerRootsValue");
                r.Norm = list != null && backupPos.Value < list.Count ? list[backupPos.Value] : "-";
            }
            else r.Norm = NormOf(Internal(b, "GatewayBaseUrlValue"));
            r.Status = "accept";
            r.Note = Exec(client, h, null) ?? "";
            r.Count = h.Count;
        }
        catch (Exception e) { SetFailure(r, h, e, r.Status == "accept"); }
        return r;
    }

    // 入口 4：请求级 serverRoot 覆盖
    static Row EntryOverride(string id, string input)
    {
        var r = new Row { Id = id, Entry = "override" };
        var h = new CountingHandler();
        try
        {
            var client = BaseBuilder().GatewayBaseUrl(Primary).BackupServerRoots(new[] { BackupA })
                .Build(new HttpClientTransport(h, Primary));
            // 这里不经 Exec()：投递前抛出的校验异常必须上抛到外层，才能区分 reject/error
            try
            {
                client.Execute("POST", ApiPath, Encoding.UTF8.GetBytes("{\"a\":1}"), SecurityLevel.L0, null, null, input);
            }
            catch (Exception e) when (h.Count > 0)
            {
                r.Note = "post-delivery exception: " + e.GetType().FullName + ": " + e.Message;
            }
            r.Count = h.Count;
            if (h.Count == 0)
            {
                // 零投递却没抛异常：原样记下，不归 accept
                r.Status = "error";
                r.Msg = "no delivery and no exception";
                return r;
            }
            r.Status = "accept";
            r.Norm = RootOf(h.Urls[0]);
            if (h.Count > 1) r.Note += " | urls=" + J(h.Urls);
        }
        catch (Exception e) { SetFailure(r, h, e, false); }
        return r;
    }

    static void Main(string[] args)
    {
        var label = args[0];
        var outDir = args[1];
        Directory.CreateDirectory(outDir);
        _keys = JsonDocument.Parse(File.OpenRead(args[2])).RootElement.GetProperty("keys");
        var probesDir = args[3];

        var probes = new List<(string Id, string Input)>();
        foreach (var name in ProbeFileNames)
            foreach (var line in File.ReadAllLines(Path.Combine(probesDir, name)))
            {
                if (line.Length == 0) continue;
                var tab = line.IndexOf('\t');
                probes.Add((line.Substring(0, tab), JsonSerializer.Deserialize<string>(line.Substring(tab + 1))!));
            }

        var main = new StringBuilder();
        var extra = new StringBuilder();
        var notes = new StringBuilder();
        var utf8 = new UTF8Encoding(false);
        foreach (var (id, input) in probes)
        {
            main.Append(Tsv(EntryConfig(id, input, null, null)));
            main.Append(Tsv(EntryBuilder(id, input, null, null)));
            main.Append(Tsv(EntryConfig(id, input, J(new[] { input, BackupB }), 0)));
            main.Append(Tsv(EntryOverride(id, input)));
            main.Append(Tsv(EntryConfig(id, input, J(new[] { BackupA, input }), 1)));
            // 附加观察（不进主 TSV）：builder 路径的 backup[0]/[1]、WopSdkConfig.Builder().ServerRoot()
            void Put(StringBuilder sb, Row r)
            {
                sb.Append(r.Id).Append('\t').Append(r.Entry).Append('\t').Append(r.Status).Append('\t')
                  .Append(Esc(r.Msg)).Append('\t').Append(Esc(r.Norm)).Append('\t').Append(r.Count)
                  .Append('\t').Append(Esc(r.Note)).Append('\n');
            }
            Put(extra, EntryBuilder(id, input, new[] { input, BackupB }, 0));
            Put(extra, EntryBuilder(id, input, new[] { BackupA, input }, 1));
            var cb = new Row { Id = id, Entry = "configbuilder" };
            var hc = new CountingHandler();
            try
            {
                var cfg = WopSdkConfig.Builder().AppKey("demo-app").Suite("WOP-RSA3072-SHA256")
                    .MerchantPrivateKey(K("privatePkcs8B64")).PlatformPublicKey(K("publicSpkiB64"))
                    .ServerRoot(input).Build();
                cb.Status = "accept";
                cb.Norm = cfg.ServerRoot;
                cb.Note = Exec(BaseBuilder().GatewayBaseUrl(cfg.ServerRoot).BackupServerRoots(cfg.BackupServerRoots)
                    .Build(new HttpClientTransport(hc, Primary)), hc, null) ?? "";
                cb.Count = hc.Count;
            }
            catch (Exception e) { SetFailure(cb, hc, e, cb.Status == "accept"); }
            Put(extra, cb);
        }
        File.WriteAllText(Path.Combine(outDir, "probe.tsv"), main.ToString(), utf8);
        File.WriteAllText(Path.Combine(outDir, "extra.tsv"), extra.ToString(), utf8);

        // T5：备用网关下标
        var t5 = new StringBuilder();
        const string Bad = "\"https://u:p@evil.example.com/gateway\"";
        const string BadNoAt = "\"https://\"";
        (string Id, string Backups)[] t5cases =
        {
            ("T5-first", "[" + Bad + ", \"https://backup1.example.com/gateway\"]"),
            ("T5-second", "[\"https://backup0.example.com/gateway\", " + Bad + "]"),
            ("T5-type", "[\"https://backup0.example.com/gateway\", 123]"),
            ("T5-first-noat", "[" + BadNoAt + ", \"https://backup1.example.com/gateway\"]"),
            ("T5-second-noat", "[\"https://backup0.example.com/gateway\", " + BadNoAt + "]"),
        };
        foreach (var (tid, backups) in t5cases)
        {
            var r = EntryConfig(tid, Primary, backups, null);
            var idx = System.Text.RegularExpressions.Regex.Matches(r.Msg, @"backupServerRoots\[\d+\]")
                .Select(m => m.Value).Distinct().ToArray();
            t5.Append(tid).Append('\t').Append(Esc(backups)).Append('\t').Append(r.Status).Append('\t')
               .Append(Esc(r.Msg)).Append('\t').Append(Esc(string.Join(",", idx))).Append('\t')
               .Append(r.Count).Append('\n');
        }
        File.WriteAllText(Path.Combine(outDir, "t5.tsv"), t5.ToString(), utf8);

        var libPath = typeof(WopClient).Assembly.Location;
        notes.Append("label=").Append(label).Append('\n');
        notes.Append("runtime=").Append(RuntimeInformation.FrameworkDescription).Append('\n');
        notes.Append("lib=").Append(libPath).Append('\n');
        notes.Append("libVersion=").Append(typeof(WopClient).Assembly.GetName().Version).Append('\n');
        using (var sha = SHA256.Create())
            notes.Append("libSha256=").Append(Convert.ToHexString(sha.ComputeHash(File.ReadAllBytes(libPath)))).Append('\n');
        notes.Append("probes=").Append(probes.Count).Append('\n');
        notes.Append("mainRows=").Append(main.ToString().Split('\n').Length - 1).Append('\n');
        notes.Append("escapedFields=").Append(_escaped).Append('\n');
        File.WriteAllText(Path.Combine(outDir, "notes.txt"), notes.ToString(), utf8);
        Console.WriteLine($"ok label={label} probes={probes.Count} mainRows={main.ToString().Split('\n').Length - 1} escaped={_escaped}");
    }
}
