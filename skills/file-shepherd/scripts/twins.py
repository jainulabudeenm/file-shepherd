#!/usr/bin/env python3
"""Find twins: files with the same bytes, under one or more folders.

Read only. Same name means nothing; same bytes (SHA-256) means a twin.
It reads only files that share a size with another file, so it is fast.

usage: twins.py OUT.tsv FOLDER [FOLDER ...]
Output columns: group, size, sha256, path. Each group is one set of twins.
"""
import collections
import hashlib
import os
import sys

JUNK = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.localized'}
SKIP_DIRS = {'.Spotlight-V100', '.Trashes', '.fseventsd', '.TemporaryItems',
             '.DocumentRevisions-V100', '$RECYCLE.BIN', 'System Volume Information'}
CHUNK = 8 * 1024 * 1024


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                return h.hexdigest()
            h.update(b)


def walk(roots):
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                if name in JUNK or name.startswith('._'):
                    continue
                full = os.path.join(dirpath, name)
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                yield full


def main(argv):
    if len(argv) < 3:
        print('usage: twins.py OUT.tsv FOLDER [FOLDER ...]')
        return 2
    out, roots = argv[1], [os.path.abspath(r) for r in argv[2:]]
    by_size = collections.defaultdict(list)
    seen = set()
    for p in walk(roots):
        real = os.path.realpath(p)
        if real in seen:
            continue
        seen.add(real)
        size = os.path.getsize(p)
        if size > 0:
            by_size[size].append(p)
    groups = []
    for size, paths in sorted(by_size.items(), reverse=True):
        if len(paths) < 2:
            continue
        by_sha = collections.defaultdict(list)
        for p in paths:
            try:
                by_sha[sha256(p)].append(p)
            except OSError as e:
                print('could not read', p, e)
        for sha, same in by_sha.items():
            if len(same) > 1:
                groups.append((size, sha, sorted(same)))
    extra = sum(len(s) - 1 for _, _, s in groups)
    waste = sum(size * (len(s) - 1) for size, _, s in groups)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('group\tsize\tsha256\tpath\n')
        for i, (size, sha, same) in enumerate(groups, 1):
            for p in same:
                f.write('%d\t%d\t%s\t%s\n' % (i, size, sha, p))
    print('%d twin groups, %d extra copies, %.2f GB in extra copies -> %s'
          % (len(groups), extra, waste / 1e9, out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
