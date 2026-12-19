#!/usr/bin/env python3
"""Find a file in your drive maps. The drives do not need to be plugged in.

Every word must appear in the path (any order, any case).

usage: find_file.py WORD [WORD ...] [--maps FOLDER]
       (default maps folder: $DRIVE_MAPS, else ./drive-maps)
"""
import glob
import os
import sys

LIMIT = 200


def read_map(path):
    root = ''
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.startswith('# root='):
                root = line[7:].split(' mapped=')[0]
                continue
            if line.startswith('#') or line.startswith('path\t'):
                continue
            parts = line.rstrip('\n').split('\t')
            if len(parts) >= 3:
                yield root, parts[0], int(parts[1]), parts[2]


def human(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1000:
            return '%.0f %s' % (n, unit)
        n /= 1000.0
    return '%.1f TB' % n


def main(argv):
    args = argv[1:]
    maps = os.environ.get('DRIVE_MAPS', 'drive-maps')
    if '--maps' in args:
        i = args.index('--maps')
        maps = args[i + 1]
        del args[i:i + 2]
    words = [w.lower() for w in args]
    if not words:
        print('usage: find_file.py WORD [WORD ...] [--maps FOLDER]')
        return 2
    files = sorted(glob.glob(os.path.join(maps, '*.tsv')))
    if not files:
        print('no maps in', maps, '(make them with map_drive.py)')
        return 2
    hits = 0
    for m in files:
        name = os.path.basename(m)[:-4]
        for root, rel, size, mod in read_map(m):
            low = rel.lower()
            if all(w in low for w in words):
                hits += 1
                if hits <= LIMIT:
                    print('%s\t%s\t%s\t%s' % (name, human(size), mod[:10], os.path.join(root, rel)))
    if hits > LIMIT:
        print('... %d more. Add a word to narrow it.' % (hits - LIMIT))
    print('%d found' % hits)
    return 0 if hits else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
