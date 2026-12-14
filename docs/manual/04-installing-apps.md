# 4. Installing apps

## The App Store (the easy way)

Open the **App Store** on the dock and type what you're looking for ("photo editor", "Spotify",
"NordVPN"). Each app shows its size and star rating before you click **Install**. Most apps
people want are here.

## Downloaded files: just double-click

KantanOS recognizes the files you download from websites and installs each the right way:

| You downloaded | What happens |
|---|---|
| `.flatpakref`, `.flatpak` | Installed like an App Store app |
| `.AppImage` | Put in your Applications folder and added to the app menu |
| `.rpm` (made for Fedora) | Added to KantanOS; ready after a restart. It asks for the PC's password |
| `.deb` (made for Ubuntu) | Installed in KantanOS's hidden Ubuntu helper, then added to the app menu |
| `.tar.gz`, `.tar.xz` with an app inside | Unpacked into your Applications folder and added to the app menu |
| `.sh`, `.run` (a setup program) | See below |
| `.exe`, `.msi` (Windows) | See "Windows programs" below |

## Setup programs (.sh and .run files)

Some makers give you a **setup program** instead of an app file, for example remote support
tools, printer and scanner drivers, or game servers. Double-click it, or right-click it in Files
and choose **Run installer as administrator (trusted makers only)**.

KantanOS asks for the PC's password, then runs it in a safe copy of the system: the setup
program thinks it's installing as usual, but nothing touches KantanOS's own system part. When it
finishes, KantanOS moves what it installed to a place that stays through updates, puts it in the
app menu, starts its icon next to the clock and its background part, if it has them.

- If the setup program asks a question ("Install? [y/N]"), type the answer in the box at the
  bottom of the window and press Enter.
- If it says it's "already installed" but you can't find it, an earlier try left files behind.
  Click **Clean up and retry**: KantanOS puts them aside (it doesn't delete them) and tries again.
- Some setup programs try to install system packages (with `dnf`, `rpm` or `apt`). KantanOS stops
  those and tells you; look for the app in the App Store or download its `.rpm` file instead.
- To remove a program later: app menu → **Setup programs** → **Uninstall**.

**Only run setup programs from makers you trust.** They run as the PC's administrator.

## Windows programs

Double-click a Windows installer (`.exe` or `.msi`). KantanOS asks how to open it:

- **Quick start** uses Wine, a free helper that understands many Windows programs. It starts in
  seconds, but not every program works.
- **Real Windows** runs a real Windows 11, hidden in the background, set up once with your own
  license. Almost every program works, and each opens as a normal window.

Games with anti-cheat protection (some online shooters) need a PC that runs Windows itself.
