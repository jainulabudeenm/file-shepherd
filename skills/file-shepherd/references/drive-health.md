# Drive health: facts, buy rules and care

## How long does an unplugged SSD keep data?

- The standard that sets the floor is JEDEC JESD218. For a **client** SSD *(the kind in
  laptops and portable drives)*, it asks for data to survive **1 year unplugged at 30 C**,
  and that is for a drive that has used up its full rated write life. Source: JEDEC JESD218,
  "Solid-State Drive (SSD) Requirements and Endurance Test Method".
- A new or lightly used drive usually keeps data much longer than that floor. No maker
  promises a number for it, so do not quote one.
- **Heat shortens it a lot.** Store unplugged drives somewhere cool, not in a hot car or a
  sunny shelf.
- **QLC drives** *(4 bits per cell; cheaper, holds charge less well)* are the weakest here.
  The model's spec sheet says if it is QLC.
- **Does plugging it in refresh the data?** Not reliably. Some drives scan and rewrite weak
  cells when powered on and idle; most makers do not document it. Plugging in every 3 months
  is a cheap habit, not a proven fix. The proven fixes are:
  1. rewrite old data (copy it off and back, with a byte check), and
  2. keep another copy (the mirror and the cloud), which matters more than either habit.
- A sign of fading charge: old files read far slower than new ones on the same drive.

## Hard disks (HDD)

- Moving parts. Drops and bumps hurt them most; never move one while it spins.
- Keep them flat, cool, and plugged in only while in use.
- SMART attributes that matter:
  - **05 Reallocated sectors** *(bad spots the disk already swapped for spares)*: a small,
    stable number is a warning. A growing number means the disk is failing.
  - **C5 (197) Current pending sectors** *(spots the disk could not read and is waiting to
    swap)*: any value above 0 is serious.
  - **C6 (198) Offline uncorrectable**: any value above 0 is serious.

## The buy rules (used by drive_health.py)

| Reading | Verdict |
|---|---|
| The drive's own health check says FAILED | BUY NOW |
| Pending (197) or uncorrectable (198) above 0 | BUY NOW, copy the data off first |
| SSD media errors above 0 | BUY NOW |
| SSD available spare below 10% | BUY NOW |
| SSD wear (percentage used) at 90% or more | BUY SOON |
| Reallocated (05) grew since the last check | BUY SOON |
| Reallocated (05) above 0 but stable | WATCH, check again in 3 months |
| Temperature 55 C or more | PAUSE big jobs |

Buy the replacement **before** you need it. Copy the master to it, run `mirror_check.py`, then
retire the old drive.

## When health cannot be read

Many USB cases do not pass SMART data through, so `smartctl` shows nothing. Try
`--type sat`. If that fails, connect the drive directly to a computer (on Windows,
CrystalDiskInfo shows the same attributes). Never guess a value.

## The 3 copies

- **Master** (sorted home), **mirror** (exact copy, kept somewhere else), **cloud** (encrypted,
  off-site).
- A copy you have never restored from is a hope, not a backup. Test a restore once a year.
