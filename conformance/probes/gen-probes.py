import json
import os

X = [
    "https:/user:pw@host",
    "https:///user:pw@host",
    "http:/u:p@host?x=1",
    "https:u:p@host",
    "https://user:pw@",
    "https://u:p@[::1/gateway",
    "https://u:p@gw example.com/gateway",
    "https://u:p@gw.example.com:abc/gateway",
    "https://u:p@gw.example.com:99999/gateway",
    "https://user:pw@host",
    "//u:p@gateway",
    "u:p@gateway",
    "https:\\\\u:p@gateway",
    "https://u:p@evil.example.com/gateway",
    "https://user:pw@@gateway",
    "https://u:p@gw.example.com:abc",
    "https://u:p@gw.example.com/pa th",
    "https://u:p@my_host/gateway",
    "https://u:p@gw..example.com/gateway",
    "https://u:p@gw.example.com:8443:9/gateway",
    "  https://u:p@  ",
    "https://u:p@[::1]abc/gateway",
    "https://:p@host",
    "https://u:@host",
    "https://user:pw@[::1",
    "https://user:pw@host:99999",
    "https://user:pw@host:abc/gateway",
    "HTTPS://user:pw@host",
    "https://us%40er:p%40w@host",
    "https://user:p%3Aw@host",
    "https://u:p@host?a=b@c",
    "https://u:p@host/path@x",
    "https://u:p@host#a@b",
    "https://u:p@host?x=1#f",
    "https://u:p@host:8443",
    "https://u:p@gw.example.com\\\\evil.example.com\\\\gateway",
    "https://u:p@gw.example.com/pa%40th",
    "https://u:p@gw.example.com\\@evil.example.com/gateway",
    "https://u:p@host#",
    "https://u:p@host?",
    "https://u:p@gw.example.com:0/gateway",
    "https://u:p@127.0.0.1:99999/gateway",
    "https://u:p@[::ffff:1.2.3.4]/gateway",
    "https://u:p@0x7f.1/gateway",
    "https://u:p@host:8443\\gateway",
]

Y = [
    "foo://",
    "https://",
    "https:example.com/gateway",
    "https:\\\\gw.example.com\\gateway",
    "ht\ttps://gw.example.com/gateway",
    "\u0001https://gw.example.com/gateway",
    "https://my_host/gateway",
    "https://gw..example.com/gateway",
    "https://gw.example.com:8443:9/gateway",
    "https://[::1]abc/gateway",
    "https://[::1/gateway?x=1",
    "http://gw.example.com:abc/gateway",
    "https://gw.example.com:abc",
    "https:///gateway",
    "  https:///gateway  ",
    "https://////gateway",
    "ftp://",
    "https://gw.example.com:99999/gateway?",
    "https://gw example.com/gateway#f",
    "https://gw.example.com\\\\evil.example.com/gateway",
    "https://gw.example.com:443:443/gateway",
    "HTTP://gw.example.com/gateway",
    "Https://gw.example.com/gateway",
    "https://EXAMPLE.com/gateway",
    "https://gw.example.com/../gateway",
    "https://gw.example.com/./gateway",
    "https://GW.EXAMPLE.COM:8443/gateway/",
    "https://gw.example.com/gateway\n",
    "https://gw.example.com/gw\tyard",
    "  https://gw.example.com:abc/gateway  ",
    "https://gw.example.com/%2e%2e/gateway",
    "https://gw.example.com/gateway?",
    "https://gw.example.com/gateway#",
]


def dump(path, prefix, rows):
    assert all("@" in r for r in rows) if prefix == "X" else all("@" not in r for r in rows)
    with open(path, "w", encoding="utf-8") as f:
        for i, r in enumerate(rows, 1):
            f.write("%s%02d\t%s\n" % (prefix, i, json.dumps(r, ensure_ascii=False)))
    print(path, len(rows))


here = os.path.dirname(os.path.abspath(__file__))
dump(os.path.join(here, "probes-X.tsv"), "X", X)
dump(os.path.join(here, "probes-Y.tsv"), "Y", Y)
