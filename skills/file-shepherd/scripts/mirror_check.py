#!/usr/bin/env python3
"""Is the copy drive a true mirror of the master drive? Compares two maps.

Read only. Make both maps with map_drive.py first.
Paths are compared after Unicode normalization (NFC), because Mac and
exFAT drives can store the same accented name in two byte forms.

It answers two questions:
  1. Does the copy have every master file, at the same path and size?
  2. Is it an exact mirror (also nothing extra on the copy)?
--bytes also compares the SHA-256 of every shared file. Both drives must be
plugged in, and it reads every byte, so it is slow.

usage: mirror_check.py MASTER.tsv COPY.tsv [--bytes]
"""
import hashlib
import os
import sys
import unicodedata

SHOW = 20
CHUNK = 8 * 1024 * 1024


def read_map(path):
    root, files = '', {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.startswith('# root='):
                root = line[7:].split(' mapped=')[0]
                continue
            if line.startswith('#') or line.startswith('path\t'):
                continue
            parts = line.rstrip('\n').split('\t')
            if len(parts) >= 2:
                files[unicodedata.normalize('NFC', parts[0])] = (parts[0], int(parts[1]))
    return root, files


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                return h.hexdigest()
            h.update(b)


def show(title, items):
    print('%s: %d' % (title, len(items)))
    for p in items[:SHOW]:
        print('   ', p)
    if len(items) > SHOW:
        print('    ... and %d more' % (len(items) - SHOW))


def main(argv):
    args = [x for x in argv[1:] if x != '--bytes']
    if len(args) != 2:
        print('usage: mirror_check.py MASTER.tsv COPY.tsv [--bytes]')
        return 2
    mroot, master = read_map(args[0])
    croot, copy = read_map(args[1])
    print('master: %d files, %.1f GB (%s)' % (len(master), sum(s for _, s in master.values()) / 1e9, mroot))
    print('copy:   %d files, %.1f GB (%s)' % (len(copy), sum(s for _, s in copy.values()) / 1e9, croot))
    missing = sorted(k for k in master if k not in copy)
    differ = sorted(k for k in master if k in copy and master[k][1] != copy[k][1])
    extra = sorted(k for k in copy if k not in master)
    show('missing on the copy', missing)
    show('size differs', differ)
    show('only on the copy', extra)
    bad = []
    if '--bytes' in argv:
        for k in sorted(k for k in master if k in copy and master[k][1] == copy[k][1]):
            a = os.path.join(mroot, master[k][0])
            b = os.path.join(croot, copy[k][0])
            try:
                if sha256(a) != sha256(b):
                    bad.append(k)
            except OSError as e:
                bad.append('%s (%s)' % (k, e))
        show('same size but different bytes', bad)
    has_all = not missing and not differ and not bad
    print('COPY HAS EVERY MASTER FILE: %s' % ('YES' if has_all else 'NO'))
    print('COPY IS AN EXACT MIRROR:    %s' % ('YES' if has_all and not extra else 'NO'))
    return 0 if has_all else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
