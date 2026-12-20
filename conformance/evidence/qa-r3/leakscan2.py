import re, sys, collections
from urllib.parse import unquote
lang, pa = sys.argv[1], sys.argv[2]
pin = {}
for f in ("/tmp/qa-ui/probes.jsonl", "/tmp/qa-ui/r2/probes-D.tsv", "/tmp/qa-r3/probes-X.tsv", "/tmp/qa-r3/probes-Y.tsv"):
    for l in open(f, encoding="utf-8").read().splitlines():
        if "\t" in l:
            i, v = l.split("\t", 1)
            pin[i] = v.strip().strip('"')
rows = [c for c in (l.split("\t") for l in open(pa, encoding="utf-8").read().splitlines()[1:]) if len(c) >= 4]
def cred_of(raw):
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:(//)?", raw)
    rest = raw[m.end():] if m else raw
    auth = re.split(r"[/?#\\]", rest)[0]
    return (auth[: auth.rindex("@")], True) if "@" in auth else (None, False)
FIX = re.compile(r"userinfo|user[ -]?info|user信息|用户信息|用户名|credential|凭据", re.I)
leaks = collections.Counter(); samples = {}; other_at = collections.Counter(); x31 = []
for c in rows:
    pid, path, status, msg = c[0], c[1], c[2], c[3]
    raw = pin.get(pid, "")
    if "@" not in raw or status != "reject":
        continue
    cred, _ = cred_of(raw)
    masked = FIX.sub("", msg)
    if cred:
        toks = set()
        for t in re.split(r"[:;]", cred):
            for x in (t, unquote(t)):
                if len(x) >= 2:
                    toks.add(x)
        hit = [t for t in toks if t in masked]
        if hit:
            k = (pid, tuple(sorted(hit)))
            leaks[k] += 1
            samples.setdefault(k, (path, msg.replace("@", " AT ")[:150]))
    if "@" in msg and pid not in ("X31", "X33"):
        other_at[pid] += 1
    if pid in ("X31", "X33") and len(x31) < 4:
        x31.append((pid, raw.replace("@", " AT "), path, msg.replace("@", " AT ")[:140]))
print(lang, "cred-token hits outside fixed wording:", sum(leaks.values()), dict(leaks) if len(leaks) < 12 else len(leaks))
for k, v in list(samples.items())[:6]:
    print("   ", k[0], k[1], v)
print(lang, "reject msgs with AT (not X31/X33):", dict(other_at))
for x in x31[:2]:
    print("   ", x)
