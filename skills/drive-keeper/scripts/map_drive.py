#!/usr/bin/env python3
"""Map a drive: one TSV row per file (path, size, modified date).

Read only. It changes nothing on the drive.
Map every drive once. Then you can search and compare the maps,
even when the drive sits unplugged in a drawer.

usage: map_drive.py ROOT OUT.tsv
"""
import datetime
import os
import sys

SKIP_DIRS = {'.Spotlight-V100', '.Trashes', '.fseventsd', '.TemporaryItems',
             '.DocumentRevisions-V100', '$RECYCLE.BIN', 'System Volume Information'}
JUNK = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.localized'}


def main(argv):
    if len(argv) != 3:
        print('usage: map_drive.py ROOT OUT.tsv')
        return 2
    root, out = os.path.abspath(argv[1]), argv[2]
    if not os.path.isdir(root):
        print('not a folder:', root)
        return 2
    count = total = odd = 0
    errors = []
    tmp = out + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('# root=%s mapped=%s\n' % (
            root, datetime.datetime.now().isoformat(timespec='seconds')))
        f.write('path\tsize\tmodified\n')
        for dirpath, dirnames, filenames in os.walk(root, onerror=errors.append):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                if name in JUNK or name.startswith('._'):
                    continue
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, root)
                if '\t' in rel or '\n' in rel:
                    odd += 1
                    continue
                try:
                    st = os.lstat(full)
                except OSError as e:
                    errors.append(e)
                    continue
                if not os.path.isfile(full) or os.path.islink(full):
                    continue
                mod = datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds')
                f.write('%s\t%d\t%s\n' % (rel, st.st_size, mod))
                count += 1
                total += st.st_size
    os.replace(tmp, out)
    print('mapped %d files, %.1f GB -> %s' % (count, total / 1e9, out))
    if odd:
        print('skipped %d files with a tab or new line in the name' % odd)
    if errors:
        print('could not read %d items (first: %s)' % (len(errors), errors[0]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
