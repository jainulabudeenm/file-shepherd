#!/usr/bin/env python3
"""Tests for the file-shepherd scripts. Each test builds its own temp folders.

run: python3 -I tests/test_scripts.py
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(HERE, '..', 'skills', 'file-shepherd', 'scripts')


def run(script, *args, cwd=None):
    p = subprocess.run([sys.executable, '-I', os.path.join(S, script)] + list(args),
                       capture_output=True, text=True, cwd=cwd)
    return p.returncode, p.stdout + p.stderr


def write(path, data=b'x'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def slurp(path, mode='r'):
    with open(path, mode, **({} if 'b' in mode else {'encoding': 'utf-8'})) as f:
        return f.read()


def tsv(path, rows):
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write('\t'.join(r) + '\n')


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = os.path.realpath(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def p(self, *parts):
        return os.path.join(self.d, *parts)


class MapFindMirror(Base):
    def test_map_skips_junk_and_find_works(self):
        write(self.p('drive', 'Photos', 'beach.jpg'), b'abc')
        write(self.p('drive', '.DS_Store'))
        write(self.p('drive', 'Photos', '._beach.jpg'))
        os.makedirs(self.p('maps'))
        code, out = run('map_drive.py', self.p('drive'), self.p('maps', 'drive.tsv'))
        self.assertEqual(code, 0, out)
        text = slurp(self.p('maps', 'drive.tsv'))
        self.assertIn('Photos/beach.jpg\t3\t', text)
        self.assertNotIn('DS_Store', text)
        self.assertNotIn('._beach', text)
        code, out = run('find_file.py', 'BEACH', '--maps', self.p('maps'))
        self.assertEqual(code, 0, out)
        self.assertIn('beach.jpg', out)
        code, out = run('find_file.py', 'nothere', '--maps', self.p('maps'))
        self.assertEqual(code, 1)

    def test_mirror_yes_and_no(self):
        write(self.p('a', 'x.txt'), b'1')
        write(self.p('b', 'x.txt'), b'1')
        run('map_drive.py', self.p('a'), self.p('a.tsv'))
        run('map_drive.py', self.p('b'), self.p('b.tsv'))
        code, out = run('mirror_check.py', self.p('a.tsv'), self.p('b.tsv'), '--bytes')
        self.assertEqual(code, 0, out)
        self.assertIn('EXACT MIRROR:    YES', out)
        write(self.p('a', 'y.txt'), b'2')
        run('map_drive.py', self.p('a'), self.p('a.tsv'))
        code, out = run('mirror_check.py', self.p('a.tsv'), self.p('b.tsv'))
        self.assertEqual(code, 1)
        self.assertIn('HAS EVERY MASTER FILE: NO', out)

    def test_mirror_catches_same_size_other_bytes(self):
        write(self.p('a', 'x.txt'), b'1')
        write(self.p('b', 'x.txt'), b'2')
        run('map_drive.py', self.p('a'), self.p('a.tsv'))
        run('map_drive.py', self.p('b'), self.p('b.tsv'))
        code, out = run('mirror_check.py', self.p('a.tsv'), self.p('b.tsv'), '--bytes')
        self.assertEqual(code, 1, out)


class Twins(Base):
    def test_twins_by_bytes_not_name(self):
        write(self.p('r', 'one.jpg'), b'same')
        write(self.p('r', 'sub', 'other-name.jpg'), b'same')
        write(self.p('r', 'diff.jpg'), b'diff')
        code, out = run('twins.py', self.p('t.tsv'), self.p('r'))
        self.assertEqual(code, 0, out)
        self.assertIn('1 twin groups, 1 extra copies', out)


class PlanAndApply(Base):
    def make_plan(self):
        write(self.p('inbox', 'invoice-march.pdf'), b'pdf')
        write(self.p('inbox', 'bank recovery codes.txt'), b'secret')
        write(self.p('inbox', 'mystery.bin'), b'?')
        tsv(self.p('rules.tsv'), [['# notes are fine'], ['*invoice*', self.p('Docs', 'Invoices', '{year}')]])
        code, out = run('plan_sort.py', self.p('inbox'), self.p('rules.tsv'), self.p('plan.tsv'))
        self.assertEqual(code, 0, out)
        return [l.split('\t') for l in slurp(self.p('plan.tsv')).splitlines()][1:]

    def test_plan_rule_secret_ask(self):
        rows = {os.path.basename(r[2]): r for r in self.make_plan()}
        self.assertEqual(rows['invoice-march.pdf'][1], 'MOVE')
        self.assertRegex(rows['invoice-march.pdf'][3], r'Invoices/\d{4}/invoice-march.pdf$')
        self.assertEqual(rows['bank recovery codes.txt'][1], 'HOLD')
        self.assertEqual(rows['mystery.bin'][1], 'ASK')

    def test_apply_needs_tick_and_go(self):
        rows = self.make_plan()
        tsv(self.p('plan.tsv'), [['ok', 'action', 'src', 'dst', 'why']] + rows)
        run('apply_list.py', self.p('plan.tsv'), '--go')
        self.assertTrue(os.path.exists(self.p('inbox', 'invoice-march.pdf')), 'no tick, no move')
        for r in rows:
            r[0] = 'y'
        tsv(self.p('plan.tsv'), [['ok', 'action', 'src', 'dst', 'why']] + rows)
        code, out = run('apply_list.py', self.p('plan.tsv'))
        self.assertIn('nothing was changed', out)
        self.assertTrue(os.path.exists(self.p('inbox', 'invoice-march.pdf')), 'test run must not move')
        code, out = run('apply_list.py', self.p('plan.tsv'), '--go')
        self.assertFalse(os.path.exists(self.p('inbox', 'invoice-march.pdf')))
        self.assertTrue(os.path.exists(self.p('inbox', 'bank recovery codes.txt')), 'HOLD rows never move')
        self.assertTrue(os.path.exists(self.p('inbox', 'mystery.bin')), 'ASK rows with no dst never move')

    def test_never_overwrite(self):
        write(self.p('src', 'a.txt'), b'new')
        write(self.p('dst', 'a.txt'), b'old')
        tsv(self.p('l.tsv'), [['ok', 'action', 'src', 'dst'], ['y', 'MOVE', self.p('src', 'a.txt'), self.p('dst', 'a.txt')]])
        code, out = run('apply_list.py', self.p('l.tsv'), '--go')
        self.assertEqual(code, 1)
        self.assertEqual(slurp(self.p('dst', 'a.txt'), 'rb'), b'old')
        self.assertTrue(os.path.exists(self.p('src', 'a.txt')))

    def test_copy_folder_checked(self):
        write(self.p('src', 'f', 'one.txt'), b'1')
        write(self.p('src', 'f', 'deep', 'two.txt'), b'2')
        tsv(self.p('l.tsv'), [['ok', 'action', 'src', 'dst'], ['y', 'COPY', self.p('src', 'f'), self.p('dst', 'f')]])
        code, out = run('apply_list.py', self.p('l.tsv'), '--go')
        self.assertEqual(code, 0, out)
        self.assertEqual(slurp(self.p('dst', 'f', 'deep', 'two.txt'), 'rb'), b'2')
        self.assertTrue(os.path.exists(self.p('src', 'f', 'one.txt')), 'COPY keeps the source')
        self.assertFalse(any(n.endswith('.part-copy') for _, _, ns in os.walk(self.p('dst')) for n in ns))


class SafeDelete(Base):
    def test_keep_without_twin_delete_with_twin(self):
        write(self.p('old', 'has-twin.jpg'), b'photo')
        write(self.p('old', 'only-copy.jpg'), b'unique')
        write(self.p('old', '.DS_Store'), b'j')
        write(self.p('master', 'renamed.jpg'), b'photo')
        tsv(self.p('del.tsv'), [['ok', 'path'], ['y', self.p('old')]])
        code, out = run('safe_delete.py', self.p('del.tsv'), '--twins-in', self.p('master'), '--go')
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.p('old', 'has-twin.jpg')))
        self.assertTrue(os.path.exists(self.p('old', 'only-copy.jpg')), 'no twin, must keep')
        self.assertIn('KEEP', out)

    def test_two_copies_on_the_list_do_not_vouch_for_each_other(self):
        write(self.p('a', 'x.jpg'), b'same')
        write(self.p('b', 'x.jpg'), b'same')
        tsv(self.p('del.tsv'), [['ok', 'path'], ['y', self.p('a', 'x.jpg')], ['y', self.p('b', 'x.jpg')]])
        code, out = run('safe_delete.py', self.p('del.tsv'), '--twins-in', self.d, '--go')
        self.assertTrue(os.path.exists(self.p('a', 'x.jpg')))
        self.assertTrue(os.path.exists(self.p('b', 'x.jpg')))

    def test_twin_only_for_and_hold(self):
        write(self.p('d', 'holiday.jpg'), b'a')
        write(self.p('d', 'family', 'mum.jpg'), b'b')
        tsv(self.p('del.tsv'), [['ok', 'path'], ['y', self.p('d')]])
        code, out = run('safe_delete.py', self.p('del.tsv'), '--twin-only-for', 'family',
                        '--hold', self.p('hold'), '--go')
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.p('d', 'holiday.jpg')))
        self.assertTrue(os.path.exists(os.path.join(self.p('hold'), self.p('d', 'holiday.jpg').lstrip('/'))), 'held, not deleted')
        self.assertTrue(os.path.exists(self.p('d', 'family', 'mum.jpg')), 'protected and no twin')

    def test_test_run_changes_nothing(self):
        write(self.p('a', 'x.jpg'), b'same')
        write(self.p('b', 'x.jpg'), b'same')
        tsv(self.p('del.tsv'), [['ok', 'path'], ['y', self.p('a', 'x.jpg')]])
        code, out = run('safe_delete.py', self.p('del.tsv'), '--twins-in', self.p('b'))
        self.assertIn('nothing was changed', out)
        self.assertTrue(os.path.exists(self.p('a', 'x.jpg')))


class Health(Base):
    def test_buy_rules(self):
        sys.path.insert(0, S)
        import drive_health as h
        base = dict(overall='PASSED', reallocated=0, pending=0, uncorrectable=0, spare_pct=None,
                    used_pct=None, media_errors=None, temp_c=35)
        self.assertEqual(h.verdict(base, None), ['OK'])
        self.assertTrue(h.verdict(dict(base, pending=1), None)[0].startswith('BUY NOW'))
        self.assertTrue(h.verdict(dict(base, reallocated=8), 8)[0].startswith('WATCH'))
        self.assertTrue(h.verdict(dict(base, reallocated=9), 8)[0].startswith('BUY SOON'))
        self.assertTrue(h.verdict(dict(base, spare_pct=5), None)[0].startswith('BUY NOW'))


if __name__ == '__main__':
    unittest.main(verbosity=1)
