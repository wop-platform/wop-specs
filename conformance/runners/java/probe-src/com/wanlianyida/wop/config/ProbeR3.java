package com.wanlianyida.wop.config;

import com.wanlianyida.wop.RequestDraft;
import com.wanlianyida.wop.SecurityLevel;
import com.wanlianyida.wop.Transport;
import com.wanlianyida.wop.TransportCall;
import com.wanlianyida.wop.TransportResponse;
import com.wanlianyida.wop.VerifyResult;
import com.wanlianyida.wop.WopClient;
import com.wanlianyida.wop.WopError;
import com.wanlianyida.wop.WopRequestOptions;
import com.wanlianyida.wop.WopSdkException;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.List;

/**
 * QA R3 探针：每个探针走 9 个入口，输出 6 列 TSV（编号 入口 状态 消息全文 归一化地址 投递次数）。
 * 放在 config 包里是为了直接调用包内可见的 ConfigJsonParser。
 * 用法：ProbeR3 <out.tsv> <detail.tsv> <t5.tsv> <probe files...>
 */
public class ProbeR3 {

    static final String LEGAL = "https://gw.example.com/gateway";
    static final String LEGAL2 = "https://b.example.com/gateway";
    static final String SUITE = "WOP-RSA3072-SHA256";
    static final String PATH = "/gateway/order/create";

    static String PRIV;
    static String PUB;
    static CountingTransport mock = new CountingTransport();
    static WopSdkConfig base;
    static WopClient client;
    static List<String> detail = new ArrayList<>();

    static class CountingTransport implements Transport {
        int calls;
        String lastRoot;

        public TransportResponse send(RequestDraft draft) {
            return send(draft, null);
        }

        public TransportResponse send(RequestDraft draft, TransportCall call) {
            calls++;
            if (call != null) {
                lastRoot = call.serverRoot();
            }
            return new TransportResponse(200, Collections.<String, String>emptyMap(), new byte[0]);
        }

        public boolean supportsTransportCall() {
            return true;
        }
    }

    interface Call {
        Outcome call() throws Throwable;
    }

    static class Outcome {
        String normalized = "";
        int calls = -1;
        String note = "";
        String extra = "";
    }

    static String[] run(Call c, String id, String entry) {
        mock.calls = 0;
        mock.lastRoot = null;
        try {
            Outcome o = c.call();
            int calls = o.calls < 0 ? mock.calls : o.calls;
            detail.add(id + "\t" + entry + "\taccept\t-\t" + o.extra);
            return new String[]{"accept", o.note, o.normalized, String.valueOf(calls)};
        } catch (Throwable t) {
            // WopError 与 WopSdkException 是平行的两个 RuntimeException 子类，配置拒绝抛的是 WopError
            boolean sdk = t instanceof WopError || t instanceof WopSdkException;
            String cls = t.getClass().getName();
            String msg = t.getMessage() == null ? "" : t.getMessage();
            int calls = mock.calls;
            if (calls > 0) {
                detail.add(id + "\t" + entry + "\taccept-after-delivery\t" + cls + "\t" + t.getClass().getSimpleName());
                return new String[]{"accept", "POST-DELIVERY " + cls + ": " + msg,
                        mock.lastRoot == null ? "" : mock.lastRoot, String.valueOf(calls)};
            }
            detail.add(id + "\t" + entry + "\t" + (sdk ? "reject" : "error") + "\t" + cls + "\t"
                    + topFrame(t));
            return new String[]{sdk ? "reject" : "error", (sdk ? "" : cls + ": ") + msg, "", String.valueOf(calls)};
        }
    }

    static String topFrame(Throwable t) {
        for (StackTraceElement s : t.getStackTrace()) {
            if (s.getClassName().startsWith("com.wanlianyida")) {
                return s.getClassName() + "." + s.getMethodName() + ":" + s.getLineNumber();
            }
        }
        return "";
    }

    public static void main(String[] args) throws Exception {
        Path out = Path.of(args[0]);
        Path outDetail = Path.of(args[1]);
        Path outT5 = Path.of(args[2]);

        KeyPairGenerator kpg = KeyPairGenerator.getInstance("RSA");
        kpg.initialize(3072);
        KeyPair kp = kpg.generateKeyPair();
        PRIV = Base64.getEncoder().encodeToString(kp.getPrivate().getEncoded());
        PUB = Base64.getEncoder().encodeToString(kp.getPublic().getEncoded());

        base = new WopSdkConfig.Builder()
                .appKey("app_001").suite(SUITE).merchantPrivateKey(PRIV).platformPublicKey(PUB)
                .serverRoot(LEGAL).transport(mock).build();
        client = WopClient.fromConfig(base);

        List<String[]> probes = new ArrayList<>();
        for (int i = 3; i < args.length; i++) {
            for (String line : Files.readAllLines(Path.of(args[i]), StandardCharsets.UTF_8)) {
                if (line.isEmpty()) {
                    continue;
                }
                int tab = line.indexOf('\t');
                probes.add(new String[]{line.substring(0, tab), line.substring(tab + 1)});
            }
        }

        List<String> rows = new ArrayList<>();
        for (String[] pr : probes) {
            final String id = pr[0];
            final String v = parseJsonString(pr[1]);

            rows.add(row(id, "json-serverRoot", run(() -> {
                Outcome o = new Outcome();
                o.normalized = ConfigJsonParser.parse(configJson(jsonEncode(v), "[]")).serverRoot();
                o.calls = 0;
                return o;
            }, id, "json-serverRoot")));

            rows.add(row(id, "builder-serverRoot", run(() -> {
                Outcome o = new Outcome();
                o.normalized = builder().serverRoot(v).build().serverRoot();
                o.calls = 0;
                return o;
            }, id, "builder-serverRoot")));

            rows.add(row(id, "client-builder-serverRoot", run(() -> {
                Outcome o = new Outcome();
                WopClient.builder().appKey("app_001").suite(SUITE).merchantPrivateKey(PRIV)
                        .platformPublicKey(PUB).serverRoot(v).transport(mock).build();
                // WopClient 不暴露归一化地址：build() 内部委托的就是下面这个 builder（WopClient.Builder.build 第 761 行起）
                o.normalized = builder().serverRoot(v).build().serverRoot();
                o.calls = 0;
                o.extra = "normalized 取自同源 WopSdkConfig.Builder";
                return o;
            }, id, "client-builder-serverRoot")));

            rows.add(row(id, "json-backup0", run(() -> {
                Outcome o = new Outcome();
                o.normalized = ConfigJsonParser.parse(configJson(jsonEncode(LEGAL),
                        "[" + jsonEncode(v) + "," + jsonEncode(LEGAL2) + "]")).backupServerRoots().get(0);
                o.calls = 0;
                return o;
            }, id, "json-backup0")));

            rows.add(row(id, "builder-backup0", run(() -> {
                Outcome o = new Outcome();
                o.normalized = builder().backupServerRoots(Arrays.asList(v, LEGAL2)).build()
                        .backupServerRoots().get(0);
                o.calls = 0;
                return o;
            }, id, "builder-backup0")));

            rows.add(row(id, "request-buildRequest", run(() -> {
                Outcome o = new Outcome();
                WopRequestOptions opts = WopRequestOptions.builder().serverRoot(v).build();
                client.buildRequest("POST", PATH, new byte[0], SecurityLevel.L0, opts);
                o.normalized = WopRequestContext.resolve(base, opts).primaryServerRoot();
                o.calls = 0;
                o.extra = "normalized 取自 WopRequestContext.resolve(base, options).primaryServerRoot()";
                return o;
            }, id, "request-buildRequest")));

            rows.add(row(id, "request-execute", run(() -> {
                Outcome o = new Outcome();
                WopRequestOptions opts = WopRequestOptions.builder().serverRoot(v).build();
                VerifyResult r = client.execute("POST", PATH, new byte[0], SecurityLevel.L0, opts);
                o.normalized = mock.lastRoot != null ? mock.lastRoot
                        : WopRequestContext.resolve(base, opts).primaryServerRoot();
                o.extra = "VerifyResult.ok=" + r.ok();
                return o;
            }, id, "request-execute")));

            rows.add(row(id, "json-backup1", run(() -> {
                Outcome o = new Outcome();
                o.normalized = ConfigJsonParser.parse(configJson(jsonEncode(LEGAL),
                        "[" + jsonEncode(LEGAL2) + "," + jsonEncode(v) + "]")).backupServerRoots().get(1);
                o.calls = 0;
                return o;
            }, id, "json-backup1")));

            rows.add(row(id, "builder-backup1", run(() -> {
                Outcome o = new Outcome();
                o.normalized = builder().backupServerRoots(Arrays.asList(LEGAL2, v)).build()
                        .backupServerRoots().get(1);
                o.calls = 0;
                return o;
            }, id, "builder-backup1")));
        }
        Files.write(out, rows, StandardCharsets.UTF_8);
        Files.write(outDetail, detail, StandardCharsets.UTF_8);
        System.out.println("java.version=" + System.getProperty("java.version")
                + " probes=" + probes.size() + " rows=" + rows.size());

        Files.write(outT5, t5(), StandardCharsets.UTF_8);
    }

    static WopSdkConfig.Builder builder() {
        return new WopSdkConfig.Builder().appKey("app_001").suite(SUITE)
                .merchantPrivateKey(PRIV).platformPublicKey(PUB).serverRoot(LEGAL).transport(mock);
    }

    static String configJson(String serverRoot, String backupsJson) {
        return "{\"appKey\":\"app_001\",\"suite\":\"" + SUITE + "\",\"merchantPrivateKey\":\"" + PRIV
                + "\",\"platformPublicKey\":\"" + PUB + "\",\"serverRoot\":" + serverRoot
                + ",\"backupServerRoots\":" + backupsJson + "}";
    }

    static String row(String id, String entry, String[] r) {
        return id + "\t" + entry + "\t" + r[0] + "\t" + cell(r[1]) + "\t" + cell(r[2]) + "\t" + r[3];
    }

    /** T5：备用网关下标。JSON 入口 + builder 入口各取报错全文。 */
    static List<String> t5() {
        List<String> rows = new ArrayList<>();
        String[][] cases = {
                {"T5-1 首项非法", "[" + quote("ftp://b0.example.com/gateway") + "," + quote(LEGAL2) + "]",
                        "ftp://b0.example.com/gateway", LEGAL2},
                {"T5-2 第二项非法", "[" + quote(LEGAL2) + "," + quote("ftp://b1.example.com/gateway") + "]",
                        LEGAL2, "ftp://b1.example.com/gateway"},
                {"T5-3 第二项类型错误(数字)", "[" + quote(LEGAL2) + ",123]", LEGAL2, "123"},
                {"T5-3b 首项类型错误(数字)", "[123," + quote(LEGAL2) + "]", "123", LEGAL2},
                {"T5-4 首项非法且带凭据", "[" + quote("http://u:p@b0.example.com/gateway") + "," + quote(LEGAL2) + "]",
                        "http://u:p@b0.example.com/gateway", LEGAL2},
                {"T5-5 第二项非法且带凭据", "[" + quote(LEGAL2) + "," + quote("http://u:p@b1.example.com/gateway") + "]",
                        LEGAL2, "http://u:p@b1.example.com/gateway"},
        };
        for (String[] c : cases) {
            final String backups = c[1];
            String[] j = run(() -> {
                Outcome o = new Outcome();
                o.normalized = ConfigJsonParser.parse(configJson(quote(LEGAL), backups)).backupServerRoots().toString();
                o.calls = 0;
                return o;
            }, c[0], "json");
            rows.add(c[0] + "\tjson\t" + j[0] + "\t" + cell(j[1]) + "\t" + cell(j[2]) + "\t" + j[3]);
            final String b0 = c[2];
            final String b1 = c[3];
            String[] b = run(() -> {
                Outcome o = new Outcome();
                o.normalized = builder().backupServerRoots(Arrays.asList(b0, b1)).build().backupServerRoots().toString();
                o.calls = 0;
                return o;
            }, c[0], "builder");
            rows.add(c[0] + "\tbuilder\t" + b[0] + "\t" + cell(b[1]) + "\t" + cell(b[2]) + "\t" + b[3]);
        }
        return rows;
    }

    static String quote(String s) {
        return jsonEncode(s);
    }

    static String parseJsonString(String literal) {
        if (literal == null || literal.length() < 2 || literal.charAt(0) != '"'
                || literal.charAt(literal.length() - 1) != '"') {
            throw new IllegalArgumentException("not a JSON string literal: " + literal);
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 1; i < literal.length() - 1; i++) {
            char c = literal.charAt(i);
            if (c != '\\') {
                sb.append(c);
                continue;
            }
            char n = literal.charAt(++i);
            switch (n) {
                case '"': sb.append('"'); break;
                case '\\': sb.append('\\'); break;
                case '/': sb.append('/'); break;
                case 'b': sb.append('\b'); break;
                case 'f': sb.append('\f'); break;
                case 'n': sb.append('\n'); break;
                case 'r': sb.append('\r'); break;
                case 't': sb.append('\t'); break;
                case 'u': sb.append((char) Integer.parseInt(literal.substring(i + 1, i + 5), 16)); i += 4; break;
                default: throw new IllegalArgumentException("bad escape at " + i + ": " + literal);
            }
        }
        return sb.toString();
    }

    static String jsonEncode(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\b': sb.append("\\b"); break;
                case '\f': sb.append("\\f"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        return sb.append('"').toString();
    }

    /** TSV 单元格转义：反斜杠、tab、换行、其余控制字符，保证一行一条记录；比对脚本按同一规则还原。 */
    static String cell(String s) {
        if (s == null) {
            return "";
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\\': sb.append("\\\\"); break;
                case '\t': sb.append("\\t"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                default:
                    if (c < 0x20 || c == 0x7f) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        return sb.toString();
    }
}
