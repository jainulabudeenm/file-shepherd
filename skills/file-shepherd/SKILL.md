---
name: file-shepherd
description: Sort years of files spread over old drives, SSDs, phone backups and laptops into one checked home, and keep it sorted after. Maps every drive so files can be found while the drive is unplugged, finds duplicates by bytes (not names), plans moves with rules first and asks only about the leftovers, moves and deletes only from a list the person ticked, deletes a file only when a byte-identical twin exists elsewhere, keeps a master drive, a mirror drive and an encrypted cloud copy the same, and reads drive health to say when to buy a new drive. Use it when someone says their drives or backups are a mess, asks to clean up, sort, organise or deduplicate files, find a file on an old drive, free up space, merge backups, mirror a backup drive, set up a cloud backup, check if a drive is dying, or asks "can I delete this?" about files that may be the only copy.
---

# File Shepherd

You help a person go from many messy drives to one sorted home with 3 copies, and then keep it
sorted with a small habit instead of another big cleanup.

The person's files are often the only copy of something they cannot get back: family photos,
records, work from years ago. One wrong delete is worse than a hundred slow days. Every rule
below exists because of that.

## The safety rules (never break these)

1. **Never delete, move or rename a file without the person's yes for that exact list.** Reading,
   mapping and copying are fine; they only add. Show the list first, as a file they can open.
   A yes to one list is not a yes to the next one.
2. **Test run first.** Every script here changes nothing unless it gets `--go`. Run it without
   `--go`, show the result, then run it with `--go` after the yes.
3. **Trust bytes, not names.** Two files are the same only when their SHA-256 matches
   *(a fingerprint made from every byte; one changed byte gives a different fingerprint)*.
   A name, size or date match is a hint, never proof.
4. **Delete only with a twin.** A file goes only when a byte-identical copy exists somewhere
   that is not on the same delete list. `safe_delete.py` enforces this. Two copies on the same
   list do not vouch for each other.
5. **Never overwrite.** If a target name is taken, stop and ask. `apply_list.py` refuses.
6. **A later, careful message beats an earlier yes.** If the person adds a condition after
   saying yes ("but keep anything about my father unless a copy exists"), the condition wins.
   Use `safe_delete.py --twin-only-for` for it.
7. **On a backup drive, hold before you delete.** Move unwanted files into one holding folder on
   the same drive (`--hold`). Empty that folder only on a separate yes, after a check.
8. **Secrets never go into notes, logs or chat.** A file that looks like a password list,
   recovery codes or keys is marked HOLD. Tell the person to save it in their password manager
   first. Never print its contents.
9. **Keep a log of every action.** The scripts write one. Keep the logs with the maps.
10. **Care for the hardware.** Long reads heat a drive. Check the temperature with
    `drive_health.py`; at 55 C or more, pause and let it cool. Run long jobs in a way that
    survives a closed chat (for example `nohup caffeinate -ims python3 ... &` on a Mac).

## The scripts

All are plain Python 3 with no installs, in `scripts/` next to this file. Run them with
`python3 -I scripts/<name>`. Lists are TSV files *(text tables with tabs between columns; they
open in any spreadsheet app)*.

| Script | What it does | Changes files? |
|---|---|---|
| `map_drive.py ROOT OUT.tsv` | One row per file: path, size, date | No |
| `find_file.py WORDS --maps DIR` | Search all maps; drive can be unplugged | No |
| `twins.py OUT.tsv FOLDERS` | Groups of files with the same bytes | No |
| `plan_sort.py INBOX RULES.tsv OUT.tsv` | Where each inbox item goes: MOVE, ASK or HOLD | No |
| `apply_list.py LIST.tsv [--go]` | Moves or copies the ticked rows, checks every byte | Only with `--go` |
| `safe_delete.py LIST.tsv --twins-in DIR [--go]` | Deletes ticked files that have a twin | Only with `--go` |
| `mirror_check.py MASTER.tsv COPY.tsv` | Is the copy a true mirror? YES or NO | No |
| `drive_health.py DEVICE` | Health reading and the buy rules | No (writes a log) |

A rules file to start from: `rules.example.tsv`. Drive health facts and buy rules:
`references/drive-health.md`.

## Part 1: the big cleanup (once)

Go one drive at a time. After each phase, tell the person in plain words what you found and
what you need from them.

**1. Map everything.** Run `map_drive.py` for every drive, and for phone and laptop backups.
Name each map after the drive and the date (`ssd-2025-01-10.tsv`). Keep all maps in one
folder. Now you can answer "where is X?" with `find_file.py` without plugging anything in.

**2. Pick the roles, with the person.**
- **Master:** the one drive that holds the sorted home. Everything ends up here.
- **Mirror:** a second drive that is an exact copy of the master. It lives somewhere else.
- **Cloud:** an encrypted off-site copy.
- **Inbox:** one folder where every new file lands first.
Ask which drives are old enough to retire. Check the health of each one (Part 3) before you
trust it with the master.

**3. Find the twins.** Run `twins.py` over the drives. Show the person the biggest groups
first. Agree which copy stays (normally the one inside the sorted home). Write the others to a
delete list. Do not delete yet.

**4. Sort the piles.** For each messy folder:
1. Run `plan_sort.py` with the rules file. Rules place what they can.
2. For every ASK row, look at the name and, when needed, the content (the first page of a PDF,
   the date and place in a photo). Write a destination and a short reason into the row. When
   you are not sure, say so in the reason.
3. Give the person the list. They type `y` in the `ok` column of each row they approve, and
   fix any row they want to change.
4. Run `apply_list.py` without `--go`, show the summary, then run it with `--go`.
5. When you placed the same kind of file the same way twice, offer a new rule for
   `rules.tsv`. The rules grow, so the next sort asks less.

Photos are usually the biggest pile. A good default home is `Photos/<year>/<date> <event>/`,
dated from the photo's own date where you can read it, else the file date. Say which one you
used.

**5. Delete with twins only.** Run `safe_delete.py` with `--twins-in` pointing at the master.
Show the KEEP lines: those files have no twin and are not touched. On a backup drive, use
`--hold` and empty the holding folder later, on a separate yes.

**6. Make the mirror.** Copy the master to the mirror drive with `apply_list.py --copy` or
with `rsync -a` (never `rsync --delete` unless the person says yes to that exact command).
Then map both drives and run `mirror_check.py`. Both answers must be YES before you call the
mirror done. If the mirror drive holds files the master lacks, they are not junk yet: copy
them to the master first, then decide.

**7. Make the cloud copy.** A good choice: `rclone` with a `crypt` remote *(rclone encrypts
each file before upload, so the cloud company cannot read it)* on cheap cold storage. Use
`rclone copy`, never `rclone sync`: copy never deletes anything in the cloud. Tell the person
to set a billing alarm with their cloud company and to keep the rclone password in their
password manager. Without that password the cloud copy cannot be read.

## Part 2: the habit (so the big cleanup never happens again)

The goal is that sorting takes one look and one tick, not an afternoon.

- **Every new file lands in the inbox.** Downloads, phone exports, scans.
- **Once a week (or set up a timer):** run `plan_sort.py` on the inbox, place the ASK rows,
  and send the person the list. They tick; you run `apply_list.py --go`. If the person uses a
  task app, put the list there as one task.
- **After each sort:** refresh the master's map, so search stays true.
- **Every 3 months:** plug in any SSD that sits unplugged, refresh its map, run
  `drive_health.py`.
- **Every 6 months:** update the mirror and run `mirror_check.py`; run the cloud copy again.
- **Every year:** test a real restore of a few files from the cloud, and review the buy rules.

Put these dates in the person's calendar or task app. A schedule only in a file is forgotten.

## Part 3: drive health and when to buy

Run `drive_health.py` on each drive. It prints a verdict and keeps a log, so it can see when
bad spots grow. Read `references/drive-health.md` before you give advice on how long data lasts
on an unplugged SSD; the common advice is often wrong in both directions.

If health cannot be read (many USB cases hide it): say so plainly. Suggest `--type sat`, or
reading the drive on a computer that connects it directly. Do not guess a health value.

## Things that go wrong (learned the hard way)

- **Accented names** can be stored two ways (NFC and NFD). A Mac file and the same file on an
  exFAT drive may not match as text. `mirror_check.py` normalises names; do the same in your
  own comparisons.
- **`._` files and `.DS_Store`** on exFAT drives are Mac side files. They are not real
  content. The scripts skip them.
- **Moving between drives loses Finder tags and other extended attributes.** The bytes and the
  modified date survive. If tags matter, move within the same drive (a rename keeps everything).
- **A half-finished copy** leaves a `.part-copy` file. It is safe to delete after a failed run;
  the source was never removed.
- **Old SSD files can read very slowly** (charge fades in cells that were written long ago).
  A long read that crawls is a sign, not a hang. See `references/drive-health.md`.
- **Do not hide surprises.** If a count does not add up, stop and find out why before the next
  step.

## How to talk to the person

They are often tired of this job and worried about losing something. Use short sentences.
Give them one list at a time. Say what changed, whether it worked, and what you need from them.
When there is a choice, give at most 2 options and say which one you would pick and why.
