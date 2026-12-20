#!/usr/bin/env python3
"""从 Go harness 的 raw jsonl 写六列 TSV（带表头，235 条探针 × 15 条路径）。

usage: analyze.py <raw.jsonl> <out.tsv>
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE_FILES = [
    os.path.join(HERE, '..', '..', 'probes', name)
    for name in ('official-A-B-C.jsonl', 'D.tsv', 'probes-X.tsv', 'probes-Y.tsv', 'probes-STUZ.tsv')
]

raw_path, out_path = sys.argv[1:3]

inputs = collections.OrderedDict()
for f in PROBE_FILES:
    before = len(inputs)
    for l in open(f, encoding='utf-8'):
        if l.strip():
            i, j = l.rstrip('\n').split('\t', 1)
            assert i not in inputs, 'duplicate probe id ' + i
            inputs[i] = json.loads(j)
    assert len(inputs) > before, 'empty probe file ' + f

# 路径顺序 = 入口 1→5，最后是导出校验函数
PATHS = ['load.serverRoot',
         'client.serverRoot', 'fromconfig.serverRoot',
         'load.backup[0]', 'client.backup[0]', 'fromconfig.backup[0]', 'validate.backup[0]',
         'request.Execute', 'request.Do', 'request.BuildRequest',
         'load.backup[1]', 'client.backup[1]', 'fromconfig.backup[1]', 'validate.backup[1]',
         'validate.serverRoot']


def esc(x):
    out = []
    for ch in x:
        o = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '\t':
            out.append('\\t')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif o < 0x20 or o == 0x7f:
            out.append('\\u%04x' % o)
        else:
            out.append(ch)
    return ''.join(out)


table = {}
for l in open(raw_path, encoding='utf-8'):
    r = json.loads(l)
    if r['id'] != 'SELF':
        table[(r['id'], r['path'])] = r

with open(out_path, 'w', encoding='utf-8') as f:
    f.write('编号\t入口\t状态\t消息全文\t归一化地址\t投递次数\n')
    for i in inputs:
        for p in PATHS:
            r = table[(i, p)]
            msg = esc(r.get('msg', '')) if r['status'] != 'accept' else ''
            norm = ''
            if r['status'] == 'accept' and r.get('norm') is not None:
                norm = json.dumps(r['norm'], ensure_ascii=False)
            f.write('\t'.join([i, p, r['status'], msg, esc(norm), str(r['calls'])]) + '\n')
