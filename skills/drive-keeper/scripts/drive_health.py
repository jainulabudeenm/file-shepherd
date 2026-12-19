#!/usr/bin/env python3
"""Read a drive's health (SMART) and say when to buy a new one.

Needs smartmontools 7 or newer (`brew install smartmontools` on a Mac,
`apt install smartmontools` on Linux; Linux may need sudo).
Many USB cases hide health data. If nothing comes back, try --type sat,
or read the drive on a computer that connects it directly
(on Windows, CrystalDiskInfo shows the same values).

It adds one row per drive to a log, so the next run can see if bad spots grow.
It logs the model, never the serial number.

usage: drive_health.py DEVICE [DEVICE ...] [--type sat] [--log FILE]
  DEVICE: disk4 or /dev/disk4 on a Mac, /dev/sda or /dev/nvme0 on Linux
"""
import datetime
import json
import os
import subprocess
import sys

COLS = ['date', 'device', 'model', 'overall', 'reallocated', 'pending', 'uncorrectable',
        'spare_pct', 'used_pct', 'media_errors', 'temp_c', 'power_on_hours', 'verdict']


def read(device, kind):
    if not device.startswith('/dev/'):
        device = '/dev/' + device
    cmd = ['smartctl', '-j', '-a'] + (['-d', kind] if kind else []) + [device]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
    except FileNotFoundError:
        raise SystemExit('smartctl not found. Install smartmontools first.')
    try:
        return json.loads(out)
    except ValueError:
        return {}


def attr(data, num):
    for a in data.get('ata_smart_attributes', {}).get('table', []):
        if a.get('id') == num:
            return a.get('raw', {}).get('value')
    return None


def last_reallocated(log, model):
    if not os.path.exists(log):
        return None
    prev = None
    with open(log, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\n').split('\t')
            if len(p) == len(COLS) and p[2] == model and p[4].isdigit():
                prev = int(p[4])
    return prev


def verdict(r, prev):
    """The buy rules. Each line is one reason; the worst word wins."""
    why = []
    if r['overall'] == 'FAILED':
        why.append('BUY NOW: the drive reports its own health check failed')
    if (r['pending'] or 0) > 0 or (r['uncorrectable'] or 0) > 0:
        why.append('BUY NOW: unreadable spots (pending or uncorrectable); copy the data off first')
    if (r['media_errors'] or 0) > 0:
        why.append('BUY NOW: the SSD reports media errors')
    if r['spare_pct'] is not None and r['spare_pct'] < 10:
        why.append('BUY NOW: SSD spare blocks below 10%')
    if r['used_pct'] is not None and r['used_pct'] >= 90:
        why.append('BUY SOON: SSD wear at %d%% of its rated life' % r['used_pct'])
    if r['reallocated'] and prev is not None and r['reallocated'] > prev:
        why.append('BUY SOON: bad spots grew from %d to %d since the last check' % (prev, r['reallocated']))
    elif r['reallocated']:
        why.append('WATCH: %d bad spots already swapped out; check again in 3 months' % r['reallocated'])
    if r['temp_c'] is not None and r['temp_c'] >= 55:
        why.append('PAUSE: %d C is hot; stop big jobs and let it cool' % r['temp_c'])
    return why or ['OK']


def main(argv):
    args = argv[1:]
    kind = log = None
    if '--type' in args:
        i = args.index('--type'); kind = args[i + 1]; del args[i:i + 2]
    if '--log' in args:
        i = args.index('--log'); log = args[i + 1]; del args[i:i + 2]
    log = log or 'drive-health-log.tsv'
    if not args:
        print('usage: drive_health.py DEVICE [DEVICE ...] [--type sat] [--log FILE]')
        return 2
    worst = 0
    for dev in args:
        d = read(dev, kind)
        nv = d.get('nvme_smart_health_information_log', {})
        status = d.get('smart_status', {})
        if not status and not nv and not d.get('ata_smart_attributes'):
            print('%s: health not readable. The USB case may hide it. Try --type sat, '
                  'or read it on a computer that connects the drive directly.' % dev)
            worst = max(worst, 1)
            continue
        r = {
            'model': d.get('model_name', '?'),
            'overall': 'PASSED' if status.get('passed') else ('FAILED' if 'passed' in status else '?'),
            'reallocated': attr(d, 5),
            'pending': attr(d, 197),
            'uncorrectable': attr(d, 198),
            'spare_pct': nv.get('available_spare'),
            'used_pct': nv.get('percentage_used'),
            'media_errors': nv.get('media_errors'),
            'temp_c': d.get('temperature', {}).get('current'),
            'power_on_hours': d.get('power_on_time', {}).get('hours'),
        }
        reasons = verdict(r, last_reallocated(log, r['model']))
        r.update(date=datetime.date.today().isoformat(), device=dev, verdict=' | '.join(reasons))
        new = not os.path.exists(log)
        with open(log, 'a', encoding='utf-8') as f:
            if new:
                f.write('\t'.join(COLS) + '\n')
            f.write('\t'.join('' if r[c] is None else str(r[c]) for c in COLS) + '\n')
        print('%s (%s): %s' % (dev, r['model'], r['verdict']))
        if any(x.startswith('BUY') for x in reasons):
            worst = 3
    return worst


if __name__ == '__main__':
    sys.exit(main(sys.argv))
