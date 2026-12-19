# File Shepherd

A Claude skill that sorts years of files spread over old drives into one checked home, keeps 3
copies of it, and helps you never do the big cleanup again.

I built it while sorting my own drives: old hard disks, SSDs, phone backups and laptop dumps,
with the same photos copied five times under different names. Free tools could find duplicates
or copy folders. None of them would let me hand the job to an AI without the fear of losing
the one copy of something I cared about. So this skill is mostly about trust.

## What it promises

- **Nothing moves, gets renamed or deleted without your tick** on that exact list.
- **Every script does a test run first.** Nothing changes without `--go`.
- **A file is deleted only when a byte-identical twin exists elsewhere.** Same name means
  nothing. Same SHA-256 fingerprint means a twin. Two copies on the same delete list never
  vouch for each other.
- **Nothing is overwritten.** A taken name stops the move.
- **Copies between drives are read back and checked** before the original goes.
- **Secrets are held, not sorted.** Files that look like passwords or recovery codes are
  flagged for your password manager.
- **Every action is logged.**

## What it does

1. **Maps every drive** into a small text file, so you can find a file while the drive sits
   in a drawer.
2. **Finds twins by bytes**, across drives.
3. **Sorts an inbox with your rules first.** Claude places only the leftovers and tells you
   why. You tick the list. When Claude places the same kind of file twice, it offers a new
   rule, so each sort asks less.
4. **Deletes safely**, with an optional holding folder for backup drives.
5. **Keeps 3 copies the same:** a master drive, a mirror drive, and an encrypted cloud copy
   (with `rclone copy`, which never deletes in the cloud). A check answers YES or NO: is the
   mirror a true mirror?
6. **Reads drive health** and tells you when to buy a new drive, with the facts on how long
   an unplugged SSD really keeps data.

Then it sets up a small habit: one inbox, one ticked list a week, and a few dated checks a year.

## Install

In Claude Code, as a plugin, in one step (Claude Code 2.1.275 or later):

```
/plugin install file-shepherd --marketplace jainulabudeenm/file-shepherd
```

Or in two steps:

```
/plugin marketplace add jainulabudeenm/file-shepherd
/plugin install file-shepherd
```

Or from npm, for Claude Code or Claude.ai:

```
npx file-shepherd
```

Add `--project` to install into the current repo instead of your home folder.

## Use

Tell Claude your drives are a mess, or ask "where is my old tax file?", or "is this drive
dying?". It starts by mapping, never by deleting.

The scripts also work on their own. They are plain Python 3 with nothing to install:

```
python3 skills/file-shepherd/scripts/map_drive.py /Volumes/MyDrive maps/mydrive.tsv
python3 skills/file-shepherd/scripts/find_file.py tax 2019 --maps maps
python3 skills/file-shepherd/scripts/twins.py twins.tsv /Volumes/MyDrive /Volumes/OldDrive
```

Drive health needs `smartmontools` (`brew install smartmontools`).

## Limits

- Moving between drives keeps the bytes and the modified date, but not Finder tags.
  Moves within one drive keep everything.
- Many USB cases hide drive health. The skill says so instead of guessing.
- Tested on macOS. It should work on Linux. Windows paths are untested.

## Tests

```
python3 -I tests/test_scripts.py
```

## License

MIT. See [`LICENSE`](LICENSE).
