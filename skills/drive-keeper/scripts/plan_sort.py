#!/usr/bin/env python3
"""Plan where each item in an inbox folder goes. Read only.

It looks at each top-level file and folder in INBOX:
  - a name that looks like a secret  -> HOLD (move it to your password manager)
  - the first rule that matches      -> MOVE to that rule's folder
  - no rule matches                  -> ASK (the agent proposes a place)

It writes a list. Nothing moves until a person types y in the ok column
and apply_list.py runs with --go.

RULES.tsv: one rule per line, `pattern<TAB>destination folder`.
  pattern: a name pattern, any case (*.pdf, *invoice*, IMG_*.jpg)
  destination: a folder; {year} and {month} come from the item's date
  Lines that start with # are notes.

usage: plan_sort.py INBOX RULES.tsv OUT.tsv
"""
import datetime
import fnmatch
import os
import re
import sys

JUNK = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.localized', 'Icon\r'}
SECRET = re.compile(
    r'password|passwd|passphrase|recovery|seed.?phrase|private.?key|secret|'
    r'api.?key|backup.?codes|2fa|\.env$|\.pem$|\.kdbx$|wallet', re.I)


def read_rules(path):
    rules = []
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip('\n')
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            parts = line.split('\t')
            if len(parts) < 2 or not parts[1].strip():
                raise SystemExit('rules line %d needs: pattern<TAB>folder' % n)
            rules.append((parts[0].strip().lower(), parts[1].strip()))
    return rules


def main(argv):
    if len(argv) != 4:
        print('usage: plan_sort.py INBOX RULES.tsv OUT.tsv')
        return 2
    inbox, rules_path, out = os.path.abspath(argv[1]), argv[2], argv[3]
    rules = read_rules(rules_path)
    rows = []
    for name in sorted(os.listdir(inbox)):
        if name in JUNK or name.startswith('._'):
            continue
        src = os.path.join(inbox, name)
        when = datetime.datetime.fromtimestamp(os.path.getmtime(src))
        if SECRET.search(name):
            rows.append(('', 'HOLD', src, '', 'looks like a secret: save it in your password manager first'))
            continue
        for pattern, dest in rules:
            if fnmatch.fnmatch(name.lower(), pattern):
                folder = dest.replace('{year}', '%04d' % when.year).replace('{month}', '%02d' % when.month)
                dst = os.path.join(folder, name)
                if os.path.lexists(dst):
                    rows.append(('', 'ASK', src, '', 'rule %s fits, but that name is taken in %s' % (pattern, folder)))
                else:
                    rows.append(('', 'MOVE', src, dst, 'rule ' + pattern))
                break
        else:
            rows.append(('', 'ASK', src, '', 'no rule fits'))
    with open(out, 'w', encoding='utf-8') as f:
        f.write('ok\taction\tsrc\tdst\twhy\n')
        for r in rows:
            f.write('\t'.join(r) + '\n')
    counts = {}
    for r in rows:
        counts[r[1]] = counts.get(r[1], 0) + 1
    print('planned %d items: %s -> %s' % (
        len(rows), ', '.join('%s %d' % kv for kv in sorted(counts.items())) or 'none', out))
    print('nothing moved. Type y in the ok column of each row you approve.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
