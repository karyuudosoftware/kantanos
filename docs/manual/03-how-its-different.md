# 3. How KantanOS is different

## The system part can't be broken

On Windows, any installer can change any part of the system, and over time things get messy.
KantanOS keeps its own system part (the folder `/usr`) **read-only**: nothing can change it while
the PC is running, not even by accident. Your files, settings and apps live in their own places,
which are yours to change.

This is why KantanOS can promise two things:

- **Updates are safe.** A new version is prepared next to the one you're using, then switched to
  when the PC restarts. If anything goes wrong while preparing it, your PC simply carries on with
  the version it had.
- **You can always go back.** The previous version stays on the PC. One click (see chapter 6)
  and the next restart brings it back.

## Updates

KantanOS checks for updates once a day and downloads only what changed. When you restart, you're
on the new version. Apps from the App Store update in the same step. To update right away:
app menu → **KantanOS Tools** → **Check for updates**, which also shows what's new.

## What this means for installing apps

Because the system part can't be changed, some installers made for other Linux systems don't
work the usual way. KantanOS handles that for you: double-click almost anything you download and
it installs the right way (chapter 4).
