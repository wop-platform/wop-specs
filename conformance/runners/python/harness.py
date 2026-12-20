# -*- coding: utf-8 -*-
"""QA R3 harness：164 条探针 × 5 条入口（config / builder / backup0 / override / backup1）。

usage: harness.py <src> <fixtures_dir> <out.tsv> <out_full.tsv>

out.tsv     官方五列：编号 入口 状态 消息全文 归一化地址 投递次数（164×5=820 行）
out_full.tsv 附加列：原串(JSON)、异常类、wop_sdk 路径；并多跑 builder-b0 / builder-b1 两条补充入口

转义：反斜杠、TAB、LF、CR 写成 \\ \t \n \r，其余 C0 控制字符写成 \\u00XX，保证 TSV 一行一条。
状态：accept=通过校验；reject=SDK 抛 ConfigurationError；error=其它异常或既没投递也没抛错。
"""
import json
import os
import re
import sys

src, fixtures, out, out_full = sys.argv[1:5]
sys.path.insert(0, src)

import wop_sdk  # noqa: E402
from wop_sdk.client import WopClient  # noqa: E402
from wop_sdk.config._models import HttpClientSettings, WopSdkConfig  # noqa: E402
from wop_sdk.config._parser import parse_config_json  # noqa: E402
from wop_sdk.errors import ConfigurationError  # noqa: E402
from wop_sdk.transports import HttpResponse  # noqa: E402

assert wop_sdk.__file__.startswith(src), wop_sdk.__file__
with open(fixtures + "/crypto-vectors.json", encoding="utf-8") as f:
    KEYS = json.load(f)["keys"]
RSA_REQ = "WOP-RSA3072-SHA256"
PRIMARY = "https://primary.example.com/gateway"
VALID_BACKUP = "https://backup-ok.example.com/gateway"
API_PATH = "/v1/order"
BODY = b'{"a":1}'

PROBE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "probes")
SOURCES = [
    (os.path.join(PROBE_DIR, "official-A-B-C.jsonl"), 68),
    (os.path.join(PROBE_DIR, "D.tsv"), 18),
    (os.path.join(PROBE_DIR, "probes-X.tsv"), 45),
    (os.path.join(PROBE_DIR, "probes-Y.tsv"), 33),
]
ENTRIES = ["config-serverRoot", "builder-serverRoot", "backup0", "override", "backup1"]
EXTRA_ENTRIES = ["builder-b0", "builder-b1"]

_CTL = {"\\": "\\\\", "\t": "\\t", "\n": "\\n", "\r": "\\r"}


def esc(value):
    return re.sub(
        r"[\x00-\x1f\x7f\\]",
        lambda m: _CTL.get(m.group(), "\\u%04x" % ord(m.group())),
        str(value),
    )


def load_probes():
    probes = []
    for path, expected in SOURCES:
        part = []
        for line in open(path, encoding="utf-8"):
            if line.strip():
                pid, raw = line.rstrip("\n").split("\t", 1)
                part.append((pid, json.loads(raw)))
        assert len(part) == expected, (path, len(part), expected)
        probes.extend(part)
    ids = [pid for pid, _ in probes]
    assert len(ids) == 164 and len(set(ids)) == 164, (len(ids), len(set(ids)))
    return probes


def base_dict():
    return {
        "appKey": "app_10012481831",
        "suite": RSA_REQ,
        "merchantPrivateKey": KEYS["rsa3072"]["privatePkcs8B64"],
        "platformPublicKey": KEYS["rsa3072"]["publicSpkiB64"],
        "serverRoot": PRIMARY,
        "backupServerRoots": [],
        "expiredSeconds": 1800,
        "httpClient": {"connectTimeout": 10000, "readTimeout": 30000, "maxRetryCount": 3},
    }


class ScriptedTransport:
    def __init__(self):
        self.urls = []

    def send(self, method, url, headers, body):
        self.urls.append(url)
        return HttpResponse(200, {}, b"")


def cfg_json(where, value):
    d = base_dict()
    if where == "server":
        d["serverRoot"] = value
    elif where == "b0":
        d["backupServerRoots"] = [value, VALID_BACKUP]
    elif where == "b1":
        d["backupServerRoots"] = [VALID_BACKUP, value]
    return json.dumps(d, ensure_ascii=False)


def run_config(where, value):
    cfg = parse_config_json(cfg_json(where, value))
    return cfg.server_root if where == "server" else list(cfg.backup_server_roots)


def run_builder(where, value):
    b = WopSdkConfig.builder().app_key("app_001").suite(RSA_REQ)
    b = b.merchant_private_key(KEYS["rsa3072"]["privatePkcs8B64"])
    b = b.platform_public_key(KEYS["rsa3072"]["publicSpkiB64"])
    if where == "server":
        b = b.server_root(value)
    elif where == "b0":
        b = b.server_root(PRIMARY).backup_server_roots((value, VALID_BACKUP))
    elif where == "b1":
        b = b.server_root(PRIMARY).backup_server_roots((VALID_BACKUP, value))
    cfg = b.build()
    return cfg.server_root if where == "server" else list(cfg.backup_server_roots)


def build_cfg(transport):
    return (
        WopSdkConfig.builder()
        .app_key("app_001")
        .suite(RSA_REQ)
        .merchant_private_key(KEYS["rsa3072"]["privatePkcs8B64"])
        .platform_public_key(KEYS["rsa3072"]["publicSpkiB64"])
        .server_root(PRIMARY)
        .backup_server_roots((VALID_BACKUP,))
        .http_client(HttpClientSettings(connect_timeout=10000, read_timeout=30000, max_retry_count=3))
        .transport(transport)
        .build()
    )


def run_override(transport, value):
    client = WopClient.from_config(build_cfg(transport))
    client.execute("POST", API_PATH, BODY, server_root=value)
    urls = transport.urls
    if len(urls) != 1:
        raise RuntimeError("delivered=%d, expected exactly 1, no exception raised" % len(urls))
    url = urls[0]
    return url[: -len(API_PATH)] if url.endswith(API_PATH) else url


def norm_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def probe(entry, value):
    transport = ScriptedTransport()
    if entry == "config-serverRoot":
        fn, delivered = (lambda: run_config("server", value)), (lambda: 0)
    elif entry == "builder-serverRoot":
        fn, delivered = (lambda: run_builder("server", value)), (lambda: 0)
    elif entry == "backup0":
        fn, delivered = (lambda: run_config("b0", value)), (lambda: 0)
    elif entry == "backup1":
        fn, delivered = (lambda: run_config("b1", value)), (lambda: 0)
    elif entry == "builder-b0":
        fn, delivered = (lambda: run_builder("b0", value)), (lambda: 0)
    elif entry == "builder-b1":
        fn, delivered = (lambda: run_builder("b1", value)), (lambda: 0)
    elif entry == "override":
        fn, delivered = (lambda: run_override(transport, value)), (lambda: len(transport.urls))
    else:
        raise AssertionError(entry)
    try:
        normalized = norm_text(fn())
    except ConfigurationError as exc:
        return "reject", str(exc), "", delivered(), type(exc).__name__
    except Exception as exc:  # noqa: BLE001
        return "error", "%s: %s" % (type(exc).__name__, exc), "", delivered(), type(exc).__name__
    return "accept", "", normalized, delivered(), ""


rows, full = [], []
import os  # noqa: E402
import time  # noqa: E402

progress = open(os.environ["PROGRESS"], "a", encoding="utf-8")
for pid, value in load_probes():
    progress.write("start %s\n" % pid)
    progress.flush()
    for entry in ENTRIES + EXTRA_ENTRIES:
        t0 = time.perf_counter()
        st, msg, normalized, delivered, exc = probe(entry, value)
        dt = time.perf_counter() - t0
        if dt > 2:
            progress.write("SLOW %s %s %.1fs\n" % (pid, entry, dt))
            progress.flush()
        line = [pid, entry, st, esc(msg), esc(normalized), str(delivered)]
        if entry in ENTRIES:
            rows.append(line)
        full.append(line + [esc(json.dumps(value, ensure_ascii=False)), exc, wop_sdk.__file__])

with open(out, "w", encoding="utf-8") as f:
    for line in rows:
        f.write("\t".join(line) + "\n")
with open(out_full, "w", encoding="utf-8") as f:
    for line in full:
        f.write("\t".join(line) + "\n")

count = {}
for line in rows:
    count[line[2]] = count.get(line[2], 0) + 1
bad = [line for line in rows if line[2] == "reject" and line[5] != "0"]
print("src=%s wop_sdk=%s rows=%d status=%s reject_with_delivery=%d" % (src, wop_sdk.__file__, len(rows), count, len(bad)))
