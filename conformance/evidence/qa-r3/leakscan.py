import json
import re
import sys
import collections
from urllib.parse import unquote

# usage: leakscan.py <lang> <after.tsv>
lang, pa = sys.argv[1], sys.argv[2]
probe_input = {}
for f in ("/tmp/qa-ui/probes.jsonl", "/tmp/qa-ui/r2/probes-D.tsv", "/tmp/qa-r3/probes-X.tsv", "/tmp/qa-r3/probes-Y.tsv"):
    for l in open(f, encoding="utf-8").read().splitlines():
        if "\t" in l:
            i, v = l.split("\t", 1)
            probe_input[i] = json.loads(v)

rows = []
for l in open(pa, encoding="utf-8").read().splitlines()[1:]:
    c = l.split("\t")
    if len(c) >= 4:
        rows.append(c)


def cred_of(raw):
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:(//)?", raw.strip())
    rest = raw.strip()[m.end():] if m else raw.strip()
    auth = re.split(r"[/?#\\]", rest)[0]
    if "@" not in auth:
        return None, False  # no '@' in authority
    return auth[: auth.rindex("@")], True


st = collections.Counter()
at_msgs = collections.Counter()
leaks = []
accepted = collections.Counter()
delivered = 0
for c in rows:
    pid, path, status, msg = c[0], c[1], c[2], c[3]
    raw = probe_input.get(pid, "")
    if "@" not in raw:
        continue
    cred, in_auth = cred_of(raw)
    st[status] += 1
    if status == "accept":
        accepted[pid] += 1
        continue
    if status != "reject":
        continue
    if "@" in msg:
        at_msgs[pid] += 1
    if cred:
        toks = set()
        for t in re.split(r"[:;]", cred):
            for x in (t, unquote(t)):
                if len(x) >= 2:
                    toks.add(x)
        for t in toks:
            if t in msg:
                leaks.append((pid, path, t, msg[:120]))
                break
    if len(c) > 5 and c[5] not in ("0", ""):
        delivered += 1

print(lang, "rows(with AT in raw):", sum(st.values()), dict(st))
print("  accepted (probe:entries):", dict(accepted))
print("  reject msgs containing '@' (probe:rows):", dict(at_msgs))
print("  credential token found in reject msg:", len(leaks))
for x in leaks[:8]:
    print("    LEAK", x)
print("  reject rows with delivery>0:", delivered)
