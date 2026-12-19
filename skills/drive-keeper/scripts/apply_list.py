#!/usr/bin/env python3
"""Move or copy the rows a person approved. Checks every byte. Never overwrites.

Reads a list with the columns ok, action, src, dst (plan_sort.py makes one).
Only rows with y in the ok column and MOVE or COPY as the action are done.

Safety:
  - Test run by default. Nothing changes without --go.
  - A target that already exists is never overwritten. The row fails instead.
  - Same drive: a rename. No bytes are copied, so nothing can be lost.
  - Other drive: copy to NAME.part-copy, read the copy back, compare SHA-256,
    then rename it into place. The source is deleted only after that check.
  - Every action is written to a log.

usage: apply_list.py LIST.tsv [--go] [--copy] [--log FILE]
  --copy  copy every approved row, even MOVE rows (the source stays)
"""
import argparse
import datetime
import hashlib
import os
import shutil
import sys

OK = {'y', 'yes', 'x', 'ok'}
JUNK = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.localized', 'Icon\r'}
CHUNK = 8 * 1024 * 1024


def is_junk(name):
    return name in JUNK or name.startswith('._')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                return h.hexdigest()
            h.update(b)


def read_list(path):
    with open(path, encoding='utf-8') as f:
        lines = [l.rstrip('\n') for l in f if l.strip() and not l.startswith('#')]
    head = [h.strip().lower() for h in lines[0].split('\t')]
    for need in ('ok', 'src', 'dst'):
        if need not in head:
            raise SystemExit('the list needs a column named ' + need)
    rows = []
    for l in lines[1:]:
        cells = l.split('\t') + [''] * len(head)
        rows.append({h: cells[i].strip() for i, h in enumerate(head)})
    return rows


def same_drive(src, dst):
    p = os.path.dirname(os.path.abspath(dst))
    while not os.path.exists(p):
        p = os.path.dirname(p)
    return os.stat(src).st_dev == os.stat(p).st_dev


def copy_checked(s, d):
    """Copy s to d through a part file; compare SHA-256 before it takes its name."""
    os.makedirs(os.path.dirname(d), exist_ok=True)
    part = d + '.part-copy'
    h = hashlib.sha256()
    with open(s, 'rb') as fi, open(part, 'xb') as fo:
        while True:
            b = fi.read(CHUNK)
            if not b:
                break
            h.update(b)
            fo.write(b)
        fo.flush()
        os.fsync(fo.fileno())
    if sha256(part) != h.hexdigest():
        os.remove(part)
        raise RuntimeError('the copy reads back different bytes')
    try:
        shutil.copystat(s, part)
    except OSError:
        st = os.stat(s)
        os.utime(part, (st.st_atime, st.st_mtime))
    if os.path.lexists(d):
        os.remove(part)
        raise RuntimeError('target appeared during the copy')
    os.rename(part, d)


def folder_files(src):
    out = []
    for dirpath, dirnames, filenames in os.walk(src):
        for name in filenames:
            if not is_junk(name):
                full = os.path.join(dirpath, name)
                out.append(os.path.relpath(full, src))
    return sorted(out)


def remove_empty_tree(top):
    """Remove folders that hold only junk. Stops at anything real."""
    for dirpath, dirnames, filenames in os.walk(top, topdown=False):
        if any(not is_junk(n) for n in filenames):
            continue
        for n in filenames:
            os.remove(os.path.join(dirpath, n))
        try:
            os.rmdir(dirpath)
        except OSError:
            pass


def main(argv):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument('list')
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--copy', action='store_true')
    ap.add_argument('--log')
    a = ap.parse_args(argv[1:])
    log_path = a.log or os.path.splitext(a.list)[0] + '-done.log'
    log = open(log_path, 'a', encoding='utf-8') if a.go else None
    done = failed = 0

    def note(result, s, d, why=''):
        stamp = datetime.datetime.now().isoformat(timespec='seconds')
        line = '%s\t%s\t%s\t%s' % (result, s, d, why)
        print(('' if a.go else 'would ') + line)
        if log:
            log.write(stamp + '\t' + line + '\n')
            log.flush()

    for row in read_list(a.list):
        if row.get('ok', '').lower() not in OK:
            continue
        action = (row.get('action') or 'MOVE').upper()
        s, d = row['src'], row['dst']
        if action not in ('MOVE', 'COPY'):
            note('SKIP', s, d, 'action %s is not MOVE or COPY' % action)
            continue
        copy = a.copy or action == 'COPY'
        if not s or not d:
            note('FAIL', s, d, 'empty src or dst')
            failed += 1
            continue
        if not os.path.lexists(s):
            note('FAIL', s, d, 'source is gone')
            failed += 1
            continue
        if os.path.lexists(d):
            note('FAIL', s, d, 'target exists; never overwrite')
            failed += 1
            continue
        if os.path.abspath(d).startswith(os.path.abspath(s) + os.sep):
            note('FAIL', s, d, 'target is inside the source')
            failed += 1
            continue
        try:
            if not copy and same_drive(s, d):
                if a.go:
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    os.rename(s, d)
                note('RENAMED', s, d)
            elif os.path.isfile(s):
                if a.go:
                    copy_checked(s, d)
                    if not copy:
                        os.remove(s)
                note('COPIED' if copy else 'MOVED', s, d, 'sha256 checked')
            else:
                rels = folder_files(s)
                if a.go:
                    for rel in rels:
                        copy_checked(os.path.join(s, rel), os.path.join(d, rel))
                    if not copy:
                        for rel in rels:
                            os.remove(os.path.join(s, rel))
                        remove_empty_tree(s)
                note('COPIED' if copy else 'MOVED', s, d, '%d files, sha256 checked' % len(rels))
            done += 1
        except Exception as e:
            note('FAIL', s, d, str(e))
            failed += 1
    if log:
        log.close()
    print('%s: %d done, %d failed%s' % (
        'done' if a.go else 'test run only, nothing was changed', done, failed,
        ('; log: ' + log_path) if a.go else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
