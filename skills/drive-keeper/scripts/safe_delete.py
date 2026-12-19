#!/usr/bin/env python3
"""Delete only what a person approved, and only when a byte twin exists elsewhere.

Reads a list with the columns ok and path. Only rows with y in ok count.
A folder row means every file inside it.

For each file:
  - junk (.DS_Store, ._ files, Thumbs.db, 0-byte files): no twin needed
  - every other file needs a twin: a file with the same bytes (SHA-256)
    somewhere under --twins-in that is NOT on the delete list itself
  - no twin found -> KEEP. The file is not touched.
  --twin-only-for REGEX: only paths that match need a twin. Use it when the
    person said "delete all of it, but keep anything about X unless a copy exists".

Safety:
  - Test run by default. Nothing changes without --go.
  - Before each delete it checks again: same size, and the twin is still there.
  - --hold FOLDER moves files into a holding folder on the same drive instead
    of deleting them. Empty that folder later, on a separate yes.
  - Every action is written to a log.

usage: safe_delete.py LIST.tsv [--twins-in FOLDER ...] [--twin-only-for REGEX]
                      [--hold FOLDER] [--go] [--log FILE]
"""
import argparse
import collections
import datetime
import hashlib
import os
import re
import sys

OK = {'y', 'yes', 'x', 'ok'}
JUNK = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.localized', 'Icon\r'}
SKIP_DIRS = {'.Spotlight-V100', '.Trashes', '.fseventsd', '.TemporaryItems',
             '.DocumentRevisions-V100', '$RECYCLE.BIN', 'System Volume Information'}
CHUNK = 8 * 1024 * 1024
_sha = {}


def sha256(path):
    if path not in _sha:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            while True:
                b = f.read(CHUNK)
                if not b:
                    break
                h.update(b)
        _sha[path] = h.hexdigest()
    return _sha[path]


def is_junk(path):
    name = os.path.basename(path)
    return name in JUNK or name.startswith('._') or os.path.getsize(path) == 0


def read_list(path):
    with open(path, encoding='utf-8') as f:
        lines = [l.rstrip('\n') for l in f if l.strip() and not l.startswith('#')]
    head = [h.strip().lower() for h in lines[0].split('\t')]
    if 'ok' not in head or 'path' not in head:
        raise SystemExit('the list needs columns named ok and path')
    for l in lines[1:]:
        cells = l.split('\t') + [''] * len(head)
        row = {h: cells[i].strip() for i, h in enumerate(head)}
        if row['ok'].lower() in OK and row['path']:
            yield row['path']


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('list')
    ap.add_argument('--twins-in', action='append', default=[])
    ap.add_argument('--twin-only-for')
    ap.add_argument('--hold')
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--log')
    a = ap.parse_args(argv[1:])
    only = re.compile(a.twin_only_for, re.I) if a.twin_only_for else None
    hold = os.path.abspath(a.hold) if a.hold else None

    # 1. Expand approved rows into files.
    files, folders = [], []
    for p in read_list(a.list):
        p = os.path.abspath(p)
        if os.path.isdir(p) and not os.path.islink(p):
            folders.append(p)
            for dirpath, _, names in os.walk(p):
                files += [os.path.join(dirpath, n) for n in names]
        elif os.path.lexists(p):
            files.append(p)
        else:
            print('gone already:', p)
    doomed = {os.path.realpath(f) for f in files}

    # 2. Size index of possible twins. Files on the delete list and in the hold folder never count.
    need = [f for f in files if not is_junk(f) and (only is None or only.search(f))]
    index = collections.defaultdict(list)
    if need and a.twins_in:
        sizes = {os.path.getsize(f) for f in need}
        for root in a.twins_in:
            for dirpath, dirnames, names in os.walk(os.path.abspath(root)):
                dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
                for n in names:
                    c = os.path.join(dirpath, n)
                    if os.path.islink(c) or not os.path.isfile(c):
                        continue
                    real = os.path.realpath(c)
                    if real in doomed or (hold and real.startswith(hold + os.sep)):
                        continue
                    size = os.path.getsize(c)
                    if size in sizes:
                        index[size].append(c)

    def find_twin(f):
        for c in index.get(os.path.getsize(f), []):
            try:
                if sha256(c) == sha256(f):
                    return c
            except OSError:
                pass
        return None

    # 3. Decide and act.
    log_path = a.log or os.path.splitext(a.list)[0] + '-deleted.log'
    log = open(log_path, 'a', encoding='utf-8') if a.go else None
    gone = kept = failed = 0
    gone_bytes = 0
    need_set = set(need)
    for f in sorted(files):
        size = os.path.getsize(f)
        twin = None
        if f in need_set:
            twin = find_twin(f)
            if not twin:
                print('KEEP\t%s\tno byte twin found' % f)
                kept += 1
                continue
        why = ('twin: ' + twin) if twin else ('junk' if is_junk(f) else 'approved, no twin needed')
        verb = 'HELD' if hold else 'DELETED'
        if a.go:
            try:
                if os.path.getsize(f) != size:
                    raise RuntimeError('size changed since the check')
                if twin and (not os.path.isfile(twin) or os.path.getsize(twin) != size):
                    raise RuntimeError('the twin changed or is gone')
                if hold:
                    target = os.path.join(hold, f.lstrip(os.sep))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    if os.stat(os.path.dirname(target)).st_dev != os.stat(f).st_dev:
                        raise RuntimeError('the hold folder must be on the same drive')
                    if os.path.lexists(target):
                        raise RuntimeError('already in the hold folder')
                    os.rename(f, target)
                else:
                    os.remove(f)
            except Exception as e:
                print('FAIL\t%s\t%s' % (f, e))
                failed += 1
                continue
            log.write('%s\t%s\t%s\t%d\t%s\n' % (
                datetime.datetime.now().isoformat(timespec='seconds'), verb, f, size, why))
            log.flush()
        print('%s%s\t%s\t%s' % ('' if a.go else 'would ', verb, f, why))
        gone += 1
        gone_bytes += size
    if a.go:
        for top in folders:
            for dirpath, _, _ in os.walk(top, topdown=False):
                try:
                    os.rmdir(dirpath)
                except OSError:
                    pass
        log.close()
    print('%s: %d files (%.2f GB) %s, %d kept (no twin), %d failed%s' % (
        'done' if a.go else 'test run only, nothing was changed', gone, gone_bytes / 1e9,
        'held' if hold else 'deleted', kept, failed, ('; log: ' + log_path) if a.go else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
