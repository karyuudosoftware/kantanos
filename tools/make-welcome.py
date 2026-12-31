#!/usr/bin/env python3
"""Generates KantanOS Tools (the long list of settings and helpers, shown by the yafti GTK front
end that the Bazzite base already ships; it used to be the Welcome app). Output replaces
/usr/share/yafti/yafti.yml in the image. The Welcome tour is /usr/libexec/kantanos/welcome.

Run from anywhere:  python tools/make-welcome.py
"""
import json, os, shlex

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                   "system_files", "usr", "share", "yafti", "yafti.yml")

# (flatpak id, name, description)
OFFICE = [
    ("org.libreoffice.LibreOffice", "LibreOffice", "Word processor, spreadsheets and presentations. Opens and saves Microsoft Office files."),
    ("com.github.dail8859.NotepadNext", "NotepadNext", "A Notepad++ style text editor that runs natively."),
    ("org.mozilla.thunderbird", "Thunderbird", "Email and calendar."),
]
CREATIVE = [
    ("org.kde.krita", "Krita", "Digital painting and drawing."),
    ("org.gimp.GIMP", "GIMP", "Photo editing."),
    ("org.inkscape.Inkscape", "Inkscape", "Vector illustration."),
    ("org.kde.kdenlive", "Kdenlive", "Video editing."),
    ("org.darktable.Darktable", "darktable", "Photo library and RAW developing."),
    ("org.audacityteam.Audacity", "Audacity", "Audio recording and editing."),
    ("org.blender.Blender", "Blender", "3D modelling and animation."),
]
MEDIA = [
    ("org.videolan.VLC", "VLC", "Plays almost any video or audio file."),
    ("org.kde.haruna", "Haruna", "A simple, modern video player."),
    ("org.kde.elisa", "Elisa", "Music player."),
]
CHAT = [
    ("org.signal.Signal", "Signal", "Private messaging."),
    ("org.telegram.desktop", "Telegram", "Messaging."),
    ("com.github.IsmaelMartinez.teams_for_linux", "Microsoft Teams", "Teams for work or school, in its own window (the community Teams for Linux app)."),
    ("com.discordapp.Discord", "Discord", "Voice, video and text chat for friends and gaming groups."),
    ("com.rtosta.zapzap", "WhatsApp (ZapZap)", "WhatsApp in its own window, with notifications. Link it to your phone once by scanning the code with WhatsApp (Settings → Linked devices)."),
]
GAMES = [
    ("com.heroicgameslauncher.hgl", "Heroic Games Launcher", "Epic Games Store, GOG and Amazon Prime Gaming. Games you install appear in Game Mode by themselves, with their box art."),
]
TOOLS = [
    ("io.github.shundhammer.qdirstat", "QDirStat", "See which folders use the most space, as a sorted list (like TreeSize on Windows)."),
    ("com.jeffser.Alpaca", "Alpaca (AI chat on this PC)", "Chat with an AI that runs on this PC: recipes, letters, checking documents, questions. Private and free. To share the Helper's AI, add the instance http://127.0.0.1:11434 in Alpaca's settings."),
    ("org.gnome.DejaDup", "Déjà Dup Backups", "Automatic backups of your files to Google Drive, OneDrive, the NAS or a USB drive, and getting them back. The simplest choice."),
    ("org.gnome.World.PikaBackup", "Pika Backup", "Backups as often as every hour to the NAS or a USB drive, with older versions of every file to go back to."),
]

# Gaming mice, keyboards and coloured lights (instead of Logitech G Hub, Razer Synapse, iCUE).
# The parts that talk to the devices (ratbagd, OpenRGB's device rules) are already in the image.
GADGETS = [
    ("org.freedesktop.Piper", "Piper (gaming mouse)", "Set up a gaming mouse: what each button does, pointer speed (DPI) and its lights. Works with most Logitech, Razer, SteelSeries and Roccat mice."),
    ("io.github.pwr_solaar.solaar", "Solaar (Logitech wireless)", "For Logitech wireless mice and keyboards: see their battery level, pair a new one to the little USB receiver, and change their settings."),
    ("org.openrgb.OpenRGB", "OpenRGB (coloured lights)", "Change or switch off the coloured lights on your keyboard, mouse, PC case, memory and graphics card from one place, for most brands."),
]



def task(title, doing, done, command, failed="That didn't work.", show=False, ask="", restart=False):
    """A task in a small window (task-window) instead of a terminal: "Working…", then the result."""
    args = ["/usr/libexec/kantanos/task-window", "--title", title, "--doing", doing, "--done", done,
            "--failed", failed]
    args += ["--show-output"] if show else []
    args += ["--ask", ask] if ask else []
    args += ["--restart"] if restart else []
    return "nohup setsid " + shlex.join(args + ["--"] + command) + " >&/dev/null"


def q(text):
    return json.dumps(text, ensure_ascii=False)     # JSON strings are valid YAML strings


# The Welcome engine highlights (and focuses) the option whose id equals the status token,
# and words the status chip from the token: "uninstall" -> "Not installed", "install" ->
# "Installed". So the Install button gets the id "uninstall": it is the suggested button
# while the app is missing. "Remove" never matches, so nothing is pushed once installed.
def app(fid, name, desc):
    slug = fid.split(".")[-1].lower()
    return f"""      - id: {q(slug)}
        title: {q(name)}
        description: {q(desc)}
        default: false
        status_script: {q(f"kantan-app status {fid}")}
        options:
          - id: "uninstall"
            label: {q(f"Install {name}")}
            script: {q("/usr/libexec/kantanos/install-window install " + shlex.join([fid, "--name", name]))}
          - id: "remove-app"
            label: {q(f"Remove {name}")}
            script: {q("/usr/libexec/kantanos/install-window uninstall " + shlex.join([fid, "--name", name]))}
"""


def action(aid, title, desc, script):
    return f"""      - id: {q(aid)}
        title: {q(title)}
        description: {q(desc)}
        default: false
        script: {q(script)}
"""


def screen(title, desc, body, hidden=False):
    head = f"  - title: {q(title)}\n    description: {q(desc)}\n"
    if hidden:
        head += "    hidden: true\n"
    return head + "    actions:\n" + body


doc = "title: KantanOS Tools\nscreens:\n"
doc += screen("Welcome!", "Get started with KantanOS", "".join([
    action("store", "Open the App Store", "Find and install apps, with star ratings and sizes shown first. It also finds apps like NordVPN that come from their makers. Downloaded .rpm files and AppImages install with a double-click.",
           "nohup setsid /usr/libexec/kantanos/app-store >&/dev/null"),
    action("tour", "Show the Welcome tour again", "Kan-chan's short tour of KantanOS.",
           "nohup setsid /usr/libexec/kantanos/welcome >&/dev/null"),
    action("japanese", "Type in Japanese", "Japanese input is already installed. Press Ctrl+Space in any text box to switch between English and Japanese.",
           "nohup setsid fcitx5-configtool >&/dev/null"),
    action("phone", "Connect your Android phone", "See phone notifications on the PC, share files and the clipboard, use the phone as a remote. Install KDE Connect on the phone from the Play Store, then pair it here.",
           "nohup setsid kdeconnect-app >&/dev/null"),
    action("android", "Android apps", "Run Android apps on this PC in their own windows, listed in your apps menu (with ARM phone-app support built in). Set up once (downloads about 1 GB), then double-click any .apk file to install it.",
           "nohup setsid kantan-android setup >&/dev/null"),
    action("home", "Smart home", "See and change the house temperature from the top bar, for example a Google Nest thermostat, through Home Assistant (free; runs in your home or on this PC).",
           "nohup setsid kantan-home >&/dev/null"),
    action("nas", "Connect your NAS", "Make the shared folders on your NAS (for example a TrueNAS box) work like normal folders in every app. Asks for the NAS user name and password once.",
           "nohup setsid /usr/libexec/kantanos/nas-connect --window >&/dev/null"),
    action("wake", "Wake this PC from another device", "Shows the details a wake-up app needs to switch this PC on over the network (Wake-on-LAN).",
           task("Wake this PC from another device", "Looking up this PC's network details",
                "Details for your wake-up app", ["ujust", "kantan-wake-info"], show=True,
                failed="Wake-on-LAN needs a network cable")),
    action("update", "Check for updates", "Update KantanOS and your apps. A restart applies system updates; the previous version stays available as a fallback.",
           "nohup setsid /usr/libexec/kantanos/update-window >&/dev/null"),
    action("undo-update", "Undo the last update", "If something stopped working after an update, go back to the version from before it. Takes effect when the PC restarts. Needs the PC's password.",
           task("Undo the last update", "Getting the previous version ready", "The previous version is ready. Restart the PC to go back to it.",
                ["pkexec", "bootc", "rollback"], restart=True,
                failed="It couldn't go back (the PC's password wasn't given, or there is no earlier version on this PC).",
                ask="Go back to the version of KantanOS from before the last update? Your files and apps stay as they are; only KantanOS itself goes back. This happens when the PC restarts.")),
    action("about", "About KantanOS", "Which version of KantanOS this is, and details about this PC.",
           "nohup setsid kinfocenter >&/dev/null"),
]), hidden=True)
import looks as _looks  # tools/looks.py: the table of colour styles

doc += screen("Look", "Pick a colour style. It changes the wallpaper, colours and icons straight away.", "".join(
    action(f"look-{look_id}", label,
           ("Dark" if dark else "Light") + " style." + (" This is the one KantanOS starts with." if look_id == _looks.DEFAULT else ""),
           f"kantan-look set {look_id}")
    for look_id, (label, _ja, dark, *_rest) in _looks.LOOKS.items()))
doc += screen("Office", "Documents, notes and email", "".join(app(*a) for a in OFFICE))
doc += screen("Creative", "Photos, drawing, video and audio", "".join(app(*a) for a in CREATIVE) + action(
    "artcraft", "ArtCraft", "Free creative and office apps (still in development). Opens the ArtCraft website, where you can get its launcher.",
    "xdg-open https://getartcraft.com/"))
doc += screen("Media & Chat", "Players and messaging", "".join(app(*a) for a in MEDIA + CHAT))
doc += screen("Windows", "Windows programs", "".join([
    action("winimport", "Bring my stuff from Windows", "Copy your Documents, Pictures, Music, Videos, Desktop and Chrome or Edge bookmarks from a Windows drive into KantanOS, without overwriting anything already here.",
           "nohup setsid /usr/libexec/kantanos/windows-import >&/dev/null"),
    action("notepadpp", "Notepad++", "The Windows Notepad++ text editor, downloaded from its official page and installed in your Windows programs.",
           task("Notepad++", "Downloading and installing Notepad++", "Notepad++ is installed. It's in the app menu.",
                ["kantan-windows", "install-notepadpp"], failed="Notepad++ couldn't be installed")),
    action("cdrive", "Open the C: drive", "Program Files and the other folders your Windows programs use. It is also in the Files sidebar as \"C: (Windows)\".",
           "nohup setsid kantan-windows c-drive >&/dev/null"),
    action("winhow", "Install any Windows program", "Download its installer (.exe or .msi) and double-click it in Files. It then appears in the app menu and in search (Win+Space). Most programs work; the rest need the Windows virtual machine below.",
           "nohup setsid xdg-open \"$HOME/Downloads\" >&/dev/null"),
    action("winvm", "Windows virtual machine", "Real Windows 11 inside KantanOS, for programs that don't work otherwise; they open as normal windows. Needs the Windows 11 ISO from Microsoft and a Windows 11 Pro license. Once set up, this opens Windows or lets you manage it.",
           "nohup setsid kantan-windows vm setup >&/dev/null"),
    action("winecfg", "Windows settings", "Advanced: Windows version, drives and graphics settings for your Windows programs (Wine settings).",
           "nohup setsid kantan-windows settings >&/dev/null"),
]))
doc += screen("Games", "Game stores and classic consoles", "".join(app(*a) for a in GAMES) + "".join([
    action("lutris", "EA app, Ubisoft Connect, Battle.net", "Lutris is already installed. Search for the store in Lutris and choose Install; it then adds its games to your library. Games with anti-cheat may not run on Linux.",
           "nohup setsid lutris >&/dev/null"),
    action("gamemode", "Open Game Mode", "Your whole library, full screen, for a controller (Steam Big Picture).",
           "nohup setsid steam steam://open/bigpicture >&/dev/null"),
    action("restartwin", "Restart into Windows", "For games whose anti-cheat only works on real Windows (when Windows is installed on this PC). Windows starts once; the next restart is KantanOS again. Also a tile on the \"What would you like to do?\" screen.",
           "nohup setsid /usr/libexec/kantanos/restart-windows >&/dev/null"),
]))
doc += screen("Tools", "Disk space and system helpers", "".join([
    action("filelight", "Show folder sizes", "See what is filling your drive as a ring chart (Filelight). In Files you can also right-click any folder and choose Show Folder Sizes.",
           "nohup setsid filelight \"$HOME\" >&/dev/null"),
    action("forcequit", "Force quit an app", "End an app that has stopped responding. Shortcut: Ctrl+Alt+Esc.",
           "nohup setsid /usr/libexec/kantanos/force-quit >&/dev/null"),
    action("helper", "Something not working? Ask the KantanOS Helper", "Looks at what went wrong, explains it in plain words and offers safe fixes, asking before each one. Its AI runs on this PC (set it up once in AI settings) or, if you choose, an online service.",
           "nohup setsid /usr/libexec/kantanos/helper >&/dev/null"),
    action("kanchan", "Meet Kan-chan, your PC companion", "Chat with Kan-chan by talking or typing. She remembers what you tell her (you can see, change or delete it all in \"What I remember\"), suggests what to cook and keeps you company. Everything stays on this PC. Adds her to the app menu.",
           "nohup setsid /usr/libexec/kantanos/kanchan --enable >&/dev/null"),
    action("docs", "Letters and documents", "Open a letter, bill or form (PDF, scan or photo) and get it in plain words: what it says, what you need to do and by when, and anything that looks like a scam. Checks your own writing too, and reads anything aloud. The AI runs on this PC.",
           "nohup setsid kantan-docs >&/dev/null"),
    action("pictures", "Picture helper", "Hear what's in a picture: the AI on this PC describes it in plain words (people, place, colours, any writing) and answers questions about it. It can also look through your photos once, so typing \"beach\" or \"birthday cake\" finds them. Photos never leave this PC.",
           "nohup setsid kantan-pictures >&/dev/null"),
    action("recipes", "Recipe book", "Keep the family's recipes in one place: type them in, bring them from a website, or take them from a photo of a cookbook page. Change how many a recipe serves, then cook from big step-by-step pages with timers, read aloud if you like.",
           "nohup setsid kantan-recipes >&/dev/null"),
    action("money", "Money: balances and budget", "See what is in your bank accounts and what you owe on your credit cards, and follow this month's food budget and savings. It reads the statement files you download from your bank's website (or you type the numbers in), and a small widget can show it all on your desktop. Everything stays on this PC: no bank password is asked for and nothing is sent anywhere.",
           "nohup setsid kantan-money >&/dev/null"),
    action("access", "Make the PC easier to see and hear", "Screen reader (reads the screen out loud), everything bigger, bigger text and mouse pointer, a magnifier. Kan-chan can also read your email out loud and remind you about appointments.",
           "nohup setsid /usr/libexec/kantanos/accessibility >&/dev/null"),
    action("claude", "Install Claude (the app)", "Anthropic's AI assistant as a desktop app: chat, write, and get help with code. Needs a Claude account. It's made only for Ubuntu, so KantanOS installs it in its own hidden Ubuntu helper; one click, a few minutes the first time.",
           "nohup setsid /usr/libexec/kantanos/ubuntu-apps claude >&/dev/null"),
    action("claudecode", "Claude Code (for programmers)", "Claude's coding assistant, built into KantanOS and kept up to date with it. It works in a terminal window: this opens one with Claude Code running. Needs a Claude account.",
           "nohup setsid konsole -e claude >&/dev/null"),
    action("backups", "Back up your files (recommended)", "Set it up once: choose a USB drive, your NAS, Google Drive or OneDrive, and your documents, photos, music and videos are backed up every 30 minutes, locked with your own backup key. Getting files back is in the same place.",
           "nohup setsid /usr/libexec/kantanos/backup --setup >&/dev/null"),
    action("cloudfolders", "Connect cloud folders", "Use OneDrive, Google Drive or Dropbox just like normal folders in Files, pinned in the sidebar.",
           "nohup setsid /usr/libexec/kantanos/cloud-folders >&/dev/null"),
    action("printers", "Add a printer or scanner", "Find a printer or scanner on Wi-Fi or USB, set it up with one click and print a test page.",
           "nohup setsid /usr/libexec/kantanos/printer-setup >&/dev/null"),
    action("bluetooth", "Bluetooth adapters", "If you plugged in a USB Bluetooth adapter (for example on an extension cable for better range), turn off the built-in Bluetooth here so controllers, headphones and keyboards use the USB adapter instead. Wi-Fi is not affected.",
           "nohup setsid /usr/libexec/kantanos/bluetooth-adapter >&/dev/null"),
    action("virusscan", "Scan Downloads for viruses", "Checks your Downloads folder with ClamAV. To check anything else, right-click it in Files and choose Scan for viruses.",
           "nohup setsid /usr/libexec/kantanos/virus-scan >&/dev/null"),
    action("viruswatch", "Check new downloads for viruses", "Off unless you turn it on. Each time something finishes downloading it is checked with ClamAV, and you only hear about it when a virus is found. Each check briefly uses about 1 GB of memory, which can slow down an older PC. Here you can turn it on or off.",
           "nohup setsid /usr/libexec/kantanos/virus-scan --auto-setting >&/dev/null"),
    action("quarantine", "Virus quarantine", "Files flagged as viruses are kept here, where they can't be opened. Now and then a safe file is flagged by mistake: if you trust where it came from, you can put it back.",
           "nohup setsid /usr/libexec/kantanos/virus-scan --quarantine >&/dev/null"),
    action("siteblock", "Block bad sites", "KantanOS keeps this PC away from sites known for viruses, scams, tracking and adverts, in every browser. Here you can turn off one kind of blocking (for example shop and deal links), always allow a site you trust, or check why a site won't open. Changes need the PC's password.",
           "nohup setsid /usr/libexec/kantanos/site-blocker >&/dev/null"),
    action("power", "Sleep, screen off and lock", "KantanOS keeps the screen on and the PC awake and unlocked unless you choose otherwise. Here you can have the screen turn off, the PC go to sleep, or lock itself, after a time you pick.",
           "nohup setsid /usr/libexec/kantanos/power-settings >&/dev/null"),
    action("memory", "Memory & performance", "Choose Automatic (on for PCs with 12 GB or less), Always on (save maximum memory for older PCs, VMs or games) or Always off, or free up idle AI and Android memory right now.",
           "nohup setsid /usr/libexec/kantanos/low-memory-settings >&/dev/null"),
    action("shortcuts", "Keyboard shortcuts", "See all the Windows-familiar keyboard shortcuts built into KantanOS (Win+R, Win+Tab, Win+1–9, Ctrl+Shift+Esc and more). Shortcut: Win+/.",
           "nohup setsid /usr/libexec/kantanos/shortcuts-guide >&/dev/null"),
    action("fixdock", "Dock or screen missing?", "Puts the dock back, and lists the screens KantanOS sees (an AV receiver on HDMI can count as a screen). To choose the main screen: System Settings → Display & Monitor.",
           task("Dock or screen missing?", "Putting the dock back", "The dock is back. These are the screens KantanOS sees:",
                ["bash", "-c", "ujust kantan-reset-dock && ujust kantan-display-info"], show=True)),
]) + "".join(app(*a) for a in TOOLS + GADGETS))
doc += screen("Display & Sound", "HDR and surround sound", "".join([
    action("hdr-on", "Turn HDR on", "Enables HDR and wide colour on every connected display that supports it.",
           task("Turn HDR on", "Turning HDR on", "HDR is on for every screen that supports it.", ["ujust", "kantan-hdr-on"], show=True)),
    action("hdr-off", "Turn HDR off", "Switches every display back to standard colour.",
           task("Turn HDR off", "Turning HDR off", "HDR is off.", ["ujust", "kantan-hdr-off"])),
    action("audio-71", "Use 7.1 surround over HDMI", "For an AV receiver. Turn the receiver on first. Heights are added by the receiver's upmixer.",
           task("7.1 surround", "Switching the sound to 7.1 surround", "The sound is now 7.1 surround.", ["ujust", "kantan-audio-71"],
                failed="7.1 surround isn't available", show=True)),
    action("atmos", "Films with Dolby Atmos", "Open films with \"Movie Player (Dolby Atmos)\" (right-click a film → Open With). It sends Dolby Atmos, TrueHD and DTS sound untouched to the receiver, like PotPlayer's pass-through on Windows.",
           "nohup setsid xdg-open \"$HOME/Videos\" >&/dev/null"),
]))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(doc)
print("welcome definition written:", os.path.normpath(OUT))
