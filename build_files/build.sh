#!/usr/bin/bash
# KantanOS image build. Runs inside the Bazzite base image at container build time.
set -euxo pipefail

KANTAN_VERSION="${KANTAN_VERSION:-0.1.0}"
KANTAN_EDITION="${KANTAN_EDITION:-full}"
KANTAN_BUILD="${KANTAN_BUILD:-dev}"
KANTAN_IMAGE="${KANTAN_IMAGE:-}"

### 1. System files -----------------------------------------------------------
# The sources live on a Windows drive, so do not trust their permissions.
cp -rT --no-preserve=mode,ownership /ctx/system /
chmod 0755 /usr/libexec/kantanos/* /usr/libexec/kantanos/shims/* /usr/bin/kantan-*

### 2. Packages ---------------------------------------------------------------
# Japanese input (fcitx5 + Mozc), Japanese locale, the Inter UI font, a media player,
# and a graphical disk/partition manager (like Windows Disk Management).
dnf5 -y install \
    fcitx5 fcitx5-mozc fcitx5-qt fcitx5-gtk fcitx5-configtool \
    glibc-langpack-ja langpacks-core-ja \
    rsms-inter-fonts rsms-inter-vf-fonts \
    mpv \
    kde-partitionmanager
# Fonts the same size and shape as Microsoft Office's Calibri and Cambria (Liberation already
# stands in for Arial, Times New Roman and Courier New), so Word files keep their layout in any
# word processor instead of lines and pages moving.
dnf5 -y install google-carlito-fonts google-crosextra-caladea-fonts
fc-match Calibri | grep -q Carlito && fc-match Cambria | grep -q Caladea
# Qt for Python: the "What would you like to do?" screen and Force Quit are written with it.
# Installed explicitly because the base image stopped including it (Nov 2026).
dnf5 -y install python3-pyside6
python3 -c "import PySide6.QtQuick"

# Windows programs (kantan-windows): Wine with its .NET and web-view helpers.
dnf5 -y install wine wine-mono mingw32-wine-gecko mingw64-wine-gecko
# A Windows program started directly (a game double-clicked on a Windows-formatted drive, where
# every file counts as runnable) would go straight to plain Wine. Send it to KantanOS's "how
# should I open this?" window instead (/usr/libexec/kantanos/windows-direct).
WINE_BINFMT=$(grep -l ':/usr/bin/wine:' /usr/lib/binfmt.d/*.conf)
sed -i 's|:/usr/bin/wine:|:/usr/libexec/kantanos/windows-direct:|' $WINE_BINFMT
grep -q ':MZ::/usr/libexec/kantanos/windows-direct:' $WINE_BINFMT
# Windows virtual machine (/usr/libexec/kantanos/windows-vm): QEMU run by the user, a software
# TPM chip, the setup window, and xorriso for the answers disc. Secure Boot firmware
# (edk2-ovmf) and the Remote Desktop client (freerdp) are already in the base.
dnf5 -y install qemu-system-x86-core qemu-img qemu-ui-gtk swtpm swtpm-tools xorriso

# Fedora's Wine 11 keeps its Windows libraries in /usr/lib64/wine-wow64, which the SELinux
# policy does not label yet (it only knows /usr/lib*/wine). Without the textrel label every
# 32-bit Windows program, most installers included, is refused ("failed to set protection").
# (written as /usr/lib/...: the policy treats /usr/lib64 as the same place as /usr/lib)
WINE_FC='/usr/lib/wine-wow64(/.*)?'
if command -v semanage >/dev/null; then
    semanage fcontext -a -t textrel_shlib_t "$WINE_FC" 2>/dev/null || semanage fcontext -m -t textrel_shlib_t "$WINE_FC"
else
    echo "$WINE_FC    system_u:object_r:textrel_shlib_t:s0" >> /etc/selinux/targeted/contexts/files/file_contexts.local
fi
matchpathcon /usr/lib64/wine-wow64/wine/i386-windows/ntdll.dll | grep -q textrel_shlib_t
# Wine's own menu entries (Notepad, Wordpad, Regedit, uninstaller...) clutter search and
# beat installed programs like Notepad++; KantanOS Welcome → Windows covers what matters.
for f in /usr/share/applications/wine-*.desktop; do
    [ -f "$f" ] || continue
    grep -q '^NoDisplay=' "$f" && sed -i 's/^NoDisplay=.*/NoDisplay=true/' "$f" || sed -i '/^\[Desktop Entry\]/a NoDisplay=true' "$f"
done

# Local AI for the KantanOS Helper: Ollama with its Vulkan backend (runs on NVIDIA, AMD and
# Intel graphics). Off until the user turns it on in the Helper (kantanos-ollama user
# service); the model is downloaded then, into their home folder.
# Ollama's own Linux build, the newest release at build time (the image is built daily):
# Fedora's package lags months behind, and models from Ollama's library then refuse to
# download ("requires a newer version of Ollama"). Checked against the release's
# sha256sum.txt. Only the CPU and Vulkan parts are kept; the CUDA parts (2.5 GB) aren't used.
# The newest version comes from where the "latest" page redirects to: GitHub's API refuses
# builders that ask too often (403, a shared limit for all of GitHub's build machines).
OLLAMA_LATEST=$(curl -fsSLI --retry 3 -o /dev/null -w '%{url_effective}' \
    https://github.com/ollama/ollama/releases/latest)
OLLAMA_TAG=${OLLAMA_LATEST##*/}
case "$OLLAMA_TAG" in v[0-9]*) ;; *) echo "Ollama version not found ($OLLAMA_LATEST)"; exit 1 ;; esac
OLLAMA_DL="https://github.com/ollama/ollama/releases/download/$OLLAMA_TAG"
curl -fsSL --retry 3 -o /tmp/ollama.tar.zst "$OLLAMA_DL/ollama-linux-amd64.tar.zst"
curl -fsSL --retry 3 -o /tmp/ollama-sums.txt "$OLLAMA_DL/sha256sum.txt"
OLLAMA_SUM=$(grep -E '[ /]ollama-linux-amd64\.tar\.zst$' /tmp/ollama-sums.txt | cut -d' ' -f1)
echo "$OLLAMA_SUM  /tmp/ollama.tar.zst" | sha256sum -c -
mkdir -p /tmp/ollama /usr/share/licenses/ollama
tar --zstd -xf /tmp/ollama.tar.zst -C /tmp/ollama
rm -rf /tmp/ollama/lib/ollama/cuda_* /tmp/ollama/lib/ollama/rocm*
install -m 755 /tmp/ollama/bin/ollama /usr/bin/ollama
rm -rf /usr/lib/ollama
cp -a /tmp/ollama/lib/ollama /usr/lib/ollama
mv /usr/lib/ollama/*LICENSE* /usr/lib/ollama/*NOTICE* /usr/share/licenses/ollama/
curl -fsSL --retry 3 -o /usr/share/licenses/ollama/LICENSE "https://raw.githubusercontent.com/ollama/ollama/$OLLAMA_TAG/LICENSE"
echo "$OLLAMA_TAG" > /usr/share/licenses/ollama/VERSION
rm -rf /tmp/ollama /tmp/ollama.tar.zst /tmp/ollama-sums.txt
test -f /usr/lib/ollama/vulkan/libggml-vulkan.so
/usr/bin/ollama --version
# Claude Code (Anthropic's coding assistant, run as "claude" in a terminal) comes with the
# system, from Anthropic's own Fedora repository; the daily image build keeps it current.
# The signing key is checked against the fingerprint Anthropic publishes
# (code.claude.com/docs/en/setup) before anything from the repository is trusted.
curl -fsSL --retry 3 -o /tmp/claude-code.asc https://downloads.claude.ai/keys/claude-code.asc
GNUPGHOME=$(mktemp -d) gpg --show-keys --with-colons /tmp/claude-code.asc | grep '^fpr' | cut -d: -f10 | grep -qx 31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
install -D -m 0644 /tmp/claude-code.asc /etc/pki/rpm-gpg/claude-code.asc
cat > /etc/yum.repos.d/claude-code.repo <<'REPO'
[claude-code]
name=Claude Code
baseurl=https://downloads.claude.ai/claude-code/rpm/stable
enabled=1
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/claude-code.asc
REPO
dnf5 -y install claude-code
claude --version
rm -f /tmp/claude-code.asc
# The Helper's voice: Piper text-to-speech on this PC (the voice itself downloads on first use)
dnf5 -y install python3-piper-tts pipewire-utils
python3 -c "import piper"
# ...and Kan-chan's own voice: Kokoro (kokoro-onnx; onnxruntime, numpy and espeak-ng already
# come with Piper). Its voice files download on first use, after asking.
# Japanese is read with misaki (Kokoro's own reader, Apache 2.0) and MeCab's IPA dictionary
# (espeak-ng gets Japanese badly wrong); the Helper stands MeCab in for misaki's fugashi.
dnf5 -y install mecab mecab-ipadic
pip3 install --prefix=/usr --only-binary=:all: --root-user-action=ignore --no-cache-dir \
    kokoro-onnx==0.4.7 misaki==0.7.4 jaconv==0.5.0
python3 -c "from kokoro_onnx import Kokoro; import misaki, jaconv"
echo こんにちは | mecab | grep -q コンニチハ
# ...and her natural voice (Qwen3-TTS, PCs with a strong NVIDIA card): an 8 GB download (12 GB of space), so it downloads
# into the home folder when chosen (natural-voice). uv brings its own Python 3.12 for PyTorch.
dnf5 -y install uv
uv --version
python3 /usr/libexec/kantanos/natural-voice --self-test
# ...and its ears: whisper.cpp speech recognition (CPU build bundled in the Python module;
# the speech model downloads on first use, after asking)
dnf5 -y install python3-pywhispercpp
python3 -c "import pywhispercpp.model, numpy"
# Fedora builds its CPU library for the build server's processor (AVX2 + FMA), which crashes
# on older PCs. Swap in our builds of the same whisper.cpp version: AVX2 for the module
# itself, and AVX-only / no-AVX copies the Helper loads first on older processors.
SITE=$(python3 -c "import os, pywhispercpp; print(os.path.dirname(os.path.dirname(pywhispercpp.__file__)))")
test -e "$SITE/libggml-cpu.so.$(cat /ctx/ggml/VERSION)" || {
    echo "python3-pywhispercpp's ggml is not $(cat /ctx/ggml/VERSION): update build_files/ggml/build-ggml-cpu.sh" >&2
    exit 1
}
install -m 0755 /ctx/ggml/v3/libggml-cpu.so.0 "$(readlink -f "$SITE/libggml-cpu.so.0")"
for v in avx sse42; do
    install -D -m 0755 "/ctx/ggml/$v/libggml-cpu.so.0" "/usr/lib64/kantanos/ggml-cpu/$v/libggml-cpu.so.0"
    ln -sf "$SITE/libggml-base.so.0" "/usr/lib64/kantanos/ggml-cpu/$v/libggml-base.so.0"
done
python3 -c "import pywhispercpp.model"
# ...and its eyes (Kan-chan, only if the person switches it on): OpenCV face detection and
# recognition. The slim pip build (about 170 MB); Fedora's python3-opencv pulls in 730 MB.
pip3 install --prefix=/usr --no-deps --only-binary=:all: --root-user-action=ignore --no-cache-dir \
    opencv-python-headless==5.1.0.95
python3 -c "import cv2; cv2.FaceDetectorYN; cv2.FaceRecognizerSF"
# The face models from the OpenCV model zoo: YuNet (MIT) and SFace (Apache 2.0)
VISION=/usr/share/kantanos/kanchan/vision
mkdir -p "$VISION" /usr/share/licenses/kantanos-kanchan-vision
ZOO=https://github.com/opencv/opencv_zoo/raw/main/models
curl -fsSL --retry 3 -o "$VISION/face_detection_yunet_2023mar.onnx" "$ZOO/face_detection_yunet/face_detection_yunet_2023mar.onnx"
curl -fsSL --retry 3 -o "$VISION/face_recognition_sface_2021dec.onnx" "$ZOO/face_recognition_sface/face_recognition_sface_2021dec.onnx"
curl -fsSL --retry 3 -o /usr/share/licenses/kantanos-kanchan-vision/YuNet-LICENSE "$ZOO/face_detection_yunet/LICENSE"
curl -fsSL --retry 3 -o /usr/share/licenses/kantanos-kanchan-vision/SFace-LICENSE "$ZOO/face_recognition_sface/LICENSE"
sha256sum -c - <<'SUMS'
8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4  /usr/share/kantanos/kanchan/vision/face_detection_yunet_2023mar.onnx
0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79  /usr/share/kantanos/kanchan/vision/face_recognition_sface_2021dec.onnx
SUMS
systemctl disable ollama.service 2>/dev/null || true

# Kan-chan's standard voice (Kokoro, Apache 2.0, about 200 MB) and her speech recognition
# (whisper.cpp "small", MIT, about 190 MB) come with the system, so "Hear it" and "Hold to talk"
# work from the very first start, before anything has downloaded (2026-12-13: the name step
# offered "Hear it" with no voice on the PC yet). The Helper looks here before the home folder.
KVOICE=/usr/share/kantanos/helper/voices
KSPEECH=/usr/share/kantanos/helper/speech
mkdir -p "$KVOICE" "$KSPEECH"
curl -fsSL --retry 3 -o "$KVOICE/kokoro-v1.0.fp16.onnx" \
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.fp16.onnx
curl -fsSL --retry 3 -o "$KVOICE/voices-v1.0.bin" \
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
curl -fsSL --retry 3 -o "$KSPEECH/ggml-small-q5_1.bin" \
    https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin
sha256sum -c - <<'SUMS'
c1610a859f3bdea01107e73e50100685af38fff88f5cd8e5c56df109ec880204  /usr/share/kantanos/helper/voices/kokoro-v1.0.fp16.onnx
bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d  /usr/share/kantanos/helper/voices/voices-v1.0.bin
ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb  /usr/share/kantanos/helper/speech/ggml-small-q5_1.bin
SUMS
chmod 644 "$KVOICE"/* "$KSPEECH"/*

# Picture helper, "Make a picture" / "Fix a photo": stable-diffusion.cpp (MIT), its official
# Linux Vulkan build (NVIDIA, AMD and Intel graphics), pinned and checked. The picture model
# itself (FLUX.2 klein, Apache 2.0) downloads on first use, after asking.
SD_TAG=master-1106-532d2c1
SD_ZIP=sd-master-532d2c1-bin-Linux-Ubuntu-26.04-x86_64-vulkan.zip
curl -fsSL --retry 3 -o /tmp/sd.zip "https://github.com/leejet/stable-diffusion.cpp/releases/download/$SD_TAG/$SD_ZIP"
sha256sum -c - <<'SUMS'
ca30fe17f1735cdfb4c8561b75799070c25cc86a9e5438f4c0e1b163baae4e12  /tmp/sd.zip
SUMS
mkdir -p /usr/lib/kantanos/sd /usr/share/licenses/kantanos-sd
unzip -q -o /tmp/sd.zip -d /usr/lib/kantanos/sd
rm -f /tmp/sd.zip /usr/lib/kantanos/sd/start-server.* /usr/lib/kantanos/sd/sd-server
mv /usr/lib/kantanos/sd/*.txt /usr/share/licenses/kantanos-sd/
chmod 755 /usr/lib/kantanos/sd/sd-cli
LD_LIBRARY_PATH=/usr/lib/kantanos/sd /usr/lib/kantanos/sd/sd-cli --help > /tmp/sd-help.txt
grep -q -- --diffusion-model /tmp/sd-help.txt && rm /tmp/sd-help.txt

# Backups (/usr/libexec/kantanos/backup): restic makes locked, only-what-changed backups;
# rclone lets it use Google Drive and OneDrive.
dnf5 -y install restic rclone

# Easier to see and hear (/usr/libexec/kantanos/accessibility): Orca reads the screen (already in
# the base image; installed here so it can never go missing). Kan-chan's calendar reminders read
# the person's own calendar links with icalendar (repeats worked out with dateutil).
dnf5 -y install orca python3-icalendar python3-dateutil
python3 -c "import icalendar, dateutil.rrule"
# The screen reader speaks with the natural Piper voice (piper-speech, module kantanos-piper)
# instead of espeak-ng's robotic one; espeak-ng stays as the fallback until the voice is there.
sed -i '/^AddModule "espeak-ng"/i AddModule "kantanos-piper"            "sd_generic"   "kantanos-piper.conf"' \
    /etc/speech-dispatcher/speechd.conf
sed -i 's/^# *DefaultModule espeak-ng$/DefaultModule kantanos-piper/' /etc/speech-dispatcher/speechd.conf
grep -q '^AddModule "kantanos-piper"' /etc/speech-dispatcher/speechd.conf
grep -q '^DefaultModule kantanos-piper$' /etc/speech-dispatcher/speechd.conf

# Letters and documents (/usr/bin/kantan-docs): reading scanned letters and photos of pages
# (tesseract; its English and Japanese data are already in the base), PDFs with poppler.
dnf5 -y install tesseract tesseract-langpack-eng tesseract-langpack-jpn poppler-utils
tesseract --list-langs | grep -qx jpn

# KantanIPTV: libmpv draws the picture inside the TV app; ffmpeg (already in Bazzite) records.
dnf5 -y install mpv-libs
# The recorder only starts once a recording is scheduled (path unit wakes the service),
# keeping it out of memory for anyone who hasn't scheduled TV recordings.
systemctl --global enable kantanos-tv-recorder.service kantanos-tv-recorder.path
# Stop Waydroid automatically after 20 minutes frozen/idle to return its memory to the PC.
systemctl --global enable kantanos-android-idle.timer
# Opt-in Darling macOS translation layer nightly updater (system timer; ConditionPathExists
# on /var/opt/darling/.kantanos-state.json keeps it idle until `kantan-macos setup` is run).
systemctl enable kantanos-darling-update.timer

# Game Mode library sync (/usr/libexec/kantanos/games-sync): games installed in Heroic or Lutris
# appear in Steam's Game Mode by themselves (watched for every account; idle otherwise).
systemctl --global enable kantanos-games-sync.path

# Running out of memory: systemd-oomd closes the app using the most of it sooner (the
# settings in /usr/lib/systemd/oomd.conf.d/20-kantanos.conf and the -.slice / user@ drop-ins)
# instead of the whole PC freezing, and this says which app it was, in plain words.
systemctl --global enable kantanos-memory-notice.service
systemctl is-enabled systemd-oomd.service

# PCs with 12 GB of memory or less (8 GB is still common): a bigger squeezed overflow
# (/usr/lib/systemd/zram-generator.conf.d/20-kantanos.conf), the kernel's swap settings for it,
# Firefox unloading tabs you aren't using and the Files index keeping names only
# (/usr/libexec/kantanos/low-memory, at every start; PCs with more memory get none of it).
systemctl enable kantanos-low-memory.service

# Virus scanning: ClamAV, its list of known viruses updated on a daily timer (0 MB resident
# between runs), and "Scan for viruses" in Files (/usr/libexec/kantanos/virus-scan).
dnf5 -y install clamav clamav-update
sed -i 's/^Example/#Example/' /etc/freshclam.conf 2>/dev/null || true
systemctl disable clamav-freshclam.service 2>/dev/null || true
systemctl enable clamav-freshclam-once.timer

# Firewall: the KantanOS zone (only the features that need incoming connections) instead of
# Fedora Workstation's, which allows every port above 1024 and SSH.
sed -i 's/^DefaultZone=.*/DefaultZone=KantanOS/' /etc/firewalld/firewalld.conf
grep -q '^DefaultZone=KantanOS' /etc/firewalld/firewalld.conf
firewall-offline-cmd --check-config >/dev/null

# Windows drives (/usr/libexec/kantanos/windows-drive) instead of Bazzite's NTFS notice: the
# "games belong on a KantanOS drive" note once per drive, and when Windows left a drive asleep
# (Fast Startup) and it opened read-only, a plain message that offers to fix it.
systemctl --global mask ntfs-nag.service
systemctl --global enable kantanos-windows-drive.service
python3 /usr/libexec/kantanos/windows-drive --self-test | grep -qx ok
# Apps made only for Ubuntu (the Claude desktop app, double-clicked .deb files) go in a hidden
# Ubuntu box (ubuntu-apps); this keeps them up to date once a week.
systemctl --global enable kantanos-ubuntu-apps-update.timer
python3 /usr/libexec/kantanos/ubuntu-apps --self-test | grep -qx ok

# Sleep, screen off and lock: off by default (/etc/xdg/powerdevilrc, kscreenlockerrc below);
# power-settings asks each person once after their first login.
python3 /usr/libexec/kantanos/power-settings --self-test | grep -qx ok
# Money (bank and card balances, food budget, savings): the sums and the statement readers
python3 /usr/share/kantanos/money/ledger.py --self-test | grep -qx ok

### 3. Identity ---------------------------------------------------------------
# ID stays "bazzite" so the Universal Blue tooling keeps working; the names change.
BASE_VERSION="$(. /usr/lib/os-release && echo "$OSTREE_VERSION")"
sed -i \
    -e "s|^NAME=.*|NAME=\"KantanOS\"|" \
    -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"KantanOS ${KANTAN_VERSION}\"|" \
    -e "s|^VERSION=.*|VERSION=\"${KANTAN_VERSION} (Bazzite ${BASE_VERSION})\"|" \
    -e "s|^LOGO=.*|LOGO=kantanos|" \
    -e "s|^DEFAULT_HOSTNAME=.*|DEFAULT_HOSTNAME=\"kantanos\"|" \
    -e "s|^BOOTLOADER_NAME=.*|BOOTLOADER_NAME=\"KantanOS ${KANTAN_VERSION}\"|" \
    -e "s|^ANSI_COLOR=.*|ANSI_COLOR=\"0;38;2;108;123;255\"|" \
    /usr/lib/os-release
cat >> /usr/lib/os-release <<EOF
KANTAN_VERSION="${KANTAN_VERSION}"
KANTAN_EDITION="${KANTAN_EDITION}"
KANTAN_BUILD="${KANTAN_BUILD}"
KANTAN_IMAGE="${KANTAN_IMAGE}"
EOF
# System Settings → About this System read "Bazzite" from the base's own file (2026-12-11)
VARIANT_TEXT="Built on Bazzite"
case "${KANTAN_IMAGE:-}" in *-nvidia-legacy) VARIANT_TEXT="Older NVIDIA edition, built on Bazzite" ;; esac
cat > /etc/xdg/kcm-about-distrorc <<EOF
[General]
LogoPath=/usr/share/icons/hicolor/256x256/apps/kantanos.png
Name=KantanOS
Version=${KANTAN_VERSION}
Website=https://github.com/karyuudosoftware/kantanos
Variant=${VARIANT_TEXT}
EOF

### 3b. Updates ---------------------------------------------------------------
# The base already checks for updates every day (uupd.timer) and installs them for the
# next restart. Here the image learns its own address and to trust only KantanOS-signed
# images from it.
if [ -n "$KANTAN_IMAGE" ]; then
    INFO=/usr/share/ublue-os/image-info.json
    # The terminal banner and the base's helper commands read these: name the KantanOS
    # image and the tag it is published under (latest), not the base's "stable".
    jq --arg ref "ostree-image-signed:docker://${KANTAN_IMAGE}"        --arg name "${KANTAN_IMAGE##*/}" --arg vendor "$(cut -d/ -f2 <<<"$KANTAN_IMAGE")"        '."image-ref" = $ref | ."image-name" = $name | ."image-vendor" = $vendor | ."image-tag" = "latest" | ."image-branch" = "latest"'        "$INFO" > /tmp/info.json
    install -m 0644 /tmp/info.json "$INFO"
    if [ -f /etc/pki/containers/kantanos.pub ]; then
        # Both editions (normal and older-NVIDIA, see /usr/libexec/kantanos/graphics-edition)
        # are trusted, so a PC can move between them; each is still checked against the key.
        KANTAN_NORMAL="${KANTAN_IMAGE%-nvidia-legacy}"
        echo 'docker:' > /etc/containers/registries.d/kantanos.yaml
        for repo in "$KANTAN_NORMAL" "$KANTAN_NORMAL-nvidia-legacy"; do
            jq --arg repo "$repo" '.transports.docker[$repo] = [{
                  "type": "sigstoreSigned",
                  "keyPath": "/etc/pki/containers/kantanos.pub",
                  "signedIdentity": {"type": "matchRepository"}
                }]' /etc/containers/policy.json > /tmp/policy.json
            install -m 0644 /tmp/policy.json /etc/containers/policy.json
            printf '  %s:\n    use-sigstore-attachments: true\n' "$repo" \
                >> /etc/containers/registries.d/kantanos.yaml
        done
    fi
fi
# The menu's update entry (Bazzite Updater, with its console of raw output) opens KantanOS
# Updates instead: a progress bar and, under it, what's in the update in plain words
# (usr/share/kantanos/whats-new.json, read from the published image's label).
BU=/usr/share/applications/io.github.rfrench3.bazzite-updater.desktop
if [ -f "$BU" ]; then
    sed -i -e '/^Name\[/d' -e '/^Comment\[/d' -e '/^Keywords\[/d' \
        -e 's|^Name=.*|Name=Updates|' -e 's|^Comment=.*|Comment=Check for updates and see what they bring|' \
        -e 's|^Exec=.*|Exec=/usr/libexec/kantanos/update-window|' -e 's|^Icon=.*|Icon=system-software-update|' "$BU"
    grep -q '^Exec=/usr/libexec/kantanos/update-window$' "$BU"
fi
systemctl enable uupd.timer

### 4. Desktop defaults -------------------------------------------------------
# One colour scheme per look (tools/looks.py): Breeze Light or Dark with the look's accent.
for conf in /usr/share/kantanos/looks/*/look.conf; do
    ( . "$conf"
      sed -e "s/^Name=.*/Name=Kantan ${LABEL}/" \
          -e '/^Name\[/d' \
          -e "s/61,174,233/${ACCENT}/g" \
          -e "s/29,153,243/${ACCENT_HOVER}/g" \
          "/usr/share/color-schemes/${BASE_SCHEME}.colors" > "/usr/share/color-schemes/${SCHEME}.colors" )
done
# New users start with the default look.
( . "/usr/share/kantanos/looks/$(cat /usr/share/kantanos/looks/default)/look.conf"
  sed -i -e "s|^ColorScheme=.*|ColorScheme=${SCHEME}|" -e "s|^Theme=breeze.*|Theme=${ICON_THEME}|" \
      /usr/share/plasma/look-and-feel/org.kantanos.desktop/contents/defaults )

# Make the KantanOS look the default for new users.
sed -i 's|^LookAndFeelPackage=.*|LookAndFeelPackage=org.kantanos.desktop|' /etc/xdg/kdeglobals
sed -i 's|^font=Noto Sans,10|font=Inter Variable,10|; s|^menuFont=Noto Sans,10|menuFont=Inter Variable,10|; s|^toolBarFont=Noto Sans,9|toolBarFont=Inter Variable,9|; s|^smallestReadableFont=Noto Sans,8|smallestReadableFont=Inter Variable,8|' /etc/xdg/kdeglobals

# Lock screen and login screen use the KantanOS wallpaper too.
LOCK_IMAGE="/usr/share/kantanos/looks/$(cat /usr/share/kantanos/looks/default)/lock.png"
# It doesn't lock by itself unless the person chooses that (power-settings asks after the first
# login); Win+L still locks whenever they want.
cat > /etc/xdg/kscreenlockerrc <<EOF
[Daemon]
Autolock=false
LockOnResume=false

[Greeter][Wallpaper][org.kde.image][General]
Image=${LOCK_IMAGE}
PreviewImage=${LOCK_IMAGE}
EOF

# Login screen (Plasma Login Manager) wallpaper.
sed -i "s|file:///usr/share/backgrounds/default.jxl|file://${LOCK_IMAGE}|g" /usr/lib/plasmalogin/defaults.conf

# No Bazzite announcements, and Steam does not start by itself at login.
rm -f /etc/skel/.config/autostart/steam.desktop /etc/xdg/autostart/bazzite-announcement.desktop

# KantanOS Tools (the long list of settings and helpers) is the Bazzite Portal engine with
# KantanOS content (system_files replaces its yafti.yml); rename what the engine itself writes
# and shows. The Welcome tour that opens at first sign-in is KantanOS's own (libexec/welcome).
for f in /usr/bin/yafti_gtk.py /usr/share/applications/io.github.ublue_os.yafti_gtk.desktop; do
    sed -i -e 's|Bazzite Portal|KantanOS Tools|g' -e 's|Comment=Helps you setup Bazzite|Comment=Settings and helpers: display, sound, backups, Windows programs and more|' -e 's|Icon=io.github.ublue_os.yafti_gtk|Icon=kantanos|' "$f"
done
sed -i -e '/^Name\[/d' -e '/^Comment\[/d' -e 's|^Keywords=.*|Keywords=kantanos;tools;settings;setup;hdr;surround;backup;|' /usr/share/applications/io.github.ublue_os.yafti_gtk.desktop
grep -q '^Name=KantanOS Tools$' /usr/share/applications/io.github.ublue_os.yafti_gtk.desktop
# Only KantanOS's own Welcome tour opens at sign-in (/etc/xdg/autostart/kantanos-welcome.desktop);
# the base image gives every new account an autostart entry for the old one.
rm -f /etc/skel/.config/autostart/bazzite-portal.desktop
# The KantanOS App Store (dock icon) replaces Bazaar, Bazzite's app store: hide it from the
# menu and clear its MIME handlers so bazaar-daemon doesn't wake up and camp in RAM (~170 MB).
f=/usr/share/applications/io.github.kolunmi.Bazaar.desktop
if [ -f "$f" ]; then
    grep -q '^NoDisplay=' "$f" && sed -i 's/^NoDisplay=.*/NoDisplay=true/' "$f" || sed -i '0,/^\[Desktop Entry\]/{/^\[Desktop Entry\]/a NoDisplay=true
}' "$f"
    sed -i '/^MimeType=/d' "$f"
    grep -q '^NoDisplay=true' "$f"
    ! grep -q '^MimeType=' "$f"
fi
# Bazzite's own help pages and forum ("Documentation", "Discourse") would send family members to
# a gaming distro's docs; KantanOS's help is the Helper and Kan-chan.
for f in /usr/share/applications/bazzite-documentation.desktop /usr/share/applications/discourse.desktop; do
    [ -f "$f" ] || continue
    sed -i 's/^NoDisplay=.*/NoDisplay=true/' "$f"
    grep -q '^NoDisplay=true' "$f" || sed -i '0,/^\[Desktop Entry\]/{/^\[Desktop Entry\]/a NoDisplay=true
}' "$f"
    grep -q '^NoDisplay=true' "$f"
done
# Welcome ran every entry in a terminal window. KantanOS's entries all have their own windows
# (install-window, task-window, update-window...), so run them directly; the one that needs a
# terminal (Claude Code) opens its own.
python3 - <<'PY'
p = "/usr/bin/yafti_gtk.py"
s = open(p, encoding="utf-8").read()
old = '''    return [
        "xdg-terminal-exec",
        f"--app-id={APP_ID}",
        f"--title={APP_TITLE}",
        "--",
        "bash",'''
assert s.count(old) == 1, "yafti_gtk.py: terminal launcher not found"
s = s.replace(old, '''    return [
        "bash",''')
open(p, "w", encoding="utf-8").write(s)
PY
grep -q 'xdg-terminal-exec' /usr/bin/yafti_gtk.py && ! grep -q '"xdg-terminal-exec",' /usr/bin/yafti_gtk.py

# The file manager is simply called "Files" in menus and on the dock (English name only;
# other languages keep their own translation). Its Explorer-style layout comes from
# system_files: dolphinrc, the toolbar definition and saved layout in /etc/skel, a window
# rule for its opening size, and files-setup for the sidebar.
sed -i -e 's|^Name=Dolphin$|Name=Files|' -e 's|^GenericName=File Manager$|GenericName=File Manager (Dolphin)|' \
    /usr/share/applications/org.kde.dolphin.desktop
# ...and in its window titles ("Documents — Files", "ドキュメント — ファイル"): a one-line
# translation in a made-up language "kantanos" that /usr/libexec/kantanos/files-name puts first
# for Dolphin only (see there why), installed in Dolphin's place.
for l in kantanos:Files kantanos_ja:ファイル; do
    mkdir -p "/usr/share/locale/${l%%:*}/LC_MESSAGES"
    printf 'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\nmsgid "Dolphin"\nmsgstr "%s"\n' "${l#*:}" \
        | msgfmt -o "/usr/share/locale/${l%%:*}/LC_MESSAGES/dolphin.mo" -
done
mv /usr/bin/dolphin /usr/libexec/kantanos/dolphin-bin
install -m 0755 /usr/libexec/kantanos/files-name /usr/bin/dolphin

# Spotlight-style search & Windows Run: Win+Space and Win+R open search (besides Alt+Space).
# Free Meta+R from Spectacle's region screen recorder (which keeps Win+Shift+R).
sed -i 's|^X-KDE-Shortcuts=Alt+Space,Alt+F2,Search$|X-KDE-Shortcuts=Meta+Space,Meta+R,Alt+Space,Alt+F2,Search|'     /usr/share/kglobalaccel/org.kde.krunner.desktop
grep -q '^X-KDE-Shortcuts=Meta+Space,Meta+R' /usr/share/kglobalaccel/org.kde.krunner.desktop
sed -i 's|^X-KDE-Shortcuts=Meta+Shift+R,Meta+R$|X-KDE-Shortcuts=Meta+Shift+R|' /usr/share/kglobalaccel/org.kde.spectacle.desktop
grep -q '^X-KDE-Shortcuts=Meta+Shift+R$' /usr/share/kglobalaccel/org.kde.spectacle.desktop

# The Welcome app's search plugin calls its results "Bazzite Portal Actions". The name is
# compiled into the plugin, so swap it for a text of exactly the same length (22 letters:
# "KantanOS Tools Actions").
YR=/usr/lib64/qt6/plugins/kf6/krunner/krunner-yafti.so
if [ -f "$YR" ]; then
    perl -pi -e 's/Bazzite Portal Actions/KantanOS Tools Actions/g' "$YR"
    ! grep -q "Bazzite Portal Actions" "$YR"
fi

# Double-clicking a Windows program (.exe, .msi) installs or runs it through kantan-windows.
python3 - <<'PY'
import configparser, os
path = "/etc/xdg/mimeapps.list"
c = configparser.ConfigParser(interpolation=None, strict=False)
c.optionxform = str
if os.path.exists(path):
    c.read(path, encoding="utf-8")
if not c.has_section("Default Applications"):
    c.add_section("Default Applications")
for m in ("application/x-ms-dos-executable", "application/x-msdownload", "application/x-msi",
          "application/x-ms-shortcut", "application/vnd.microsoft.portable-executable",
          "application/x-msdos-program"):
    c.set("Default Applications", m, "kantanos-windows-program.desktop")
# Double-clicking an Android app (.apk) starts Android if needed and installs it (kantan-android).
c.set("Default Applications", "application/vnd.android.package-archive", "kantanos-android-install.desktop")
# Double-clicking a disc image (.iso) mounts it as a drive and opens it in Files (like Windows 10/11).
for m in ("application/x-cd-image", "application/vnd.efi.iso"):
    c.set("Default Applications", m, "kantanos-iso-mount.desktop")
# Double-clicking a Linux app installs it the KantanOS way (/usr/libexec/kantanos/app-install):
# .rpm, AppImage, .deb (Ubuntu box), Arch packages (Arch box), Flatpak files from websites,
# Snaps (points to the App Store), setup scripts (after "Allow?", in the Ubuntu box) and apps in
# compressed folders. A compressed folder with no app in it opens in Ark as before.
for m in ("application/x-rpm", "application/x-redhat-package-manager", "application/vnd.appimage",
          "application/x-iso9660-appimage", "application/vnd.debian.binary-package", "application/x-deb",
          "application/vnd.flatpak.ref", "application/vnd.flatpak", "application/vnd.flatpak.repo",
          "application/vnd.snap", "application/x-shellscript", "text/x-shellscript",
          "application/x-tar", "application/x-compressed-tar", "application/x-xz-compressed-tar",
          "application/x-bzip2-compressed-tar", "application/x-bzip-compressed-tar",
          "application/x-zstd-compressed-tar"):
    c.set("Default Applications", m, "kantanos-app-install.desktop")
with open(path, "w", encoding="utf-8") as fh:
    c.write(fh, space_around_delimiters=False)
PY
grep -q 'x-msi=kantanos-windows-program.desktop' /etc/xdg/mimeapps.list

# NVIDIA's login helper "fails" on PCs without an NVIDIA card (its check exits 1), and the Helper
# lists it as a problem. Finish quietly instead. (nvidia-cdi-refresh: a drop-in in system_files.)
sed -i 's|^Exec=sh -c "\[ -e /dev/nvidia0 \] && exec /usr/bin/nvidia-settings --load-config-only"$|Exec=sh -c "[ -e /dev/nvidia0 ] \|\| exit 0; exec /usr/bin/nvidia-settings --load-config-only"|' \
    /etc/xdg/autostart/nvidia-settings-load.desktop
grep -q 'nvidia0 \] || exit 0' /etc/xdg/autostart/nvidia-settings-load.desktop

# Trim unused login background daemons (UnifiedPush distributor & Cinnamon XApp tray watcher;
# Plasma already runs its own native tray watcher and no KantanOS default app uses UnifiedPush).
for f in /etc/xdg/autostart/org.kde.kunifiedpush-distributor.desktop \
         /etc/xdg/autostart/xapp-sn-watcher.desktop; do
    [ -f "$f" ] || continue
    grep -q '^Hidden=' "$f" && sed -i 's/^Hidden=.*/Hidden=true/' "$f" || echo 'Hidden=true' >> "$f"
done

# Waydroid's own menu entry opens its "Initialize Waydroid" window, which asks for download
# addresses nobody knows. Send it to KantanOS's Android setup instead (addresses filled in).
sed -i -e 's|^Exec=waydroid$|Exec=kantan-android|' -e 's|^Exec=waydroid init --client$|Exec=kantan-android setup|' \
    /usr/share/applications/Waydroid.desktop
grep -q '^Exec=kantan-android$' /usr/share/applications/Waydroid.desktop
grep -q '^Exec=kantan-android setup$' /usr/share/applications/Waydroid.desktop
# Keep stock Waydroid desktop entries hidden so the menu only shows KantanOS's own
# "Android apps" entry (kantanos-android.desktop) instead of a duplicate "Waydroid".
for f in /usr/share/applications/*[Ww]aydroid*.desktop; do
    grep -q '^NoDisplay=' "$f" && sed -i 's/^NoDisplay=.*/NoDisplay=true/' "$f" || sed -i '/^\[Desktop Entry\]/a NoDisplay=true' "$f"
done
grep -q '^NoDisplay=true' /usr/share/applications/Waydroid.desktop

# Installed systems get the Windows-style local hardware clock once (the installer writes UTC).
systemctl enable kantanos-local-clock.service

# If the installer finished without a normal user account (only the Root Account page filled
# in), KDE's first-start wizard asks for one before the login screen; on every other PC it
# marks itself done (/usr/libexec/kantanos/first-user-check, plasma-setup.service.d).
# The base pins plasma-setup to one exact build; once Fedora replaces that build, the pin
# matches nothing and the install fails (2026-12-12: pinned 6.8.4-1 was gone, 6.8.4-2 needs a
# newer Qt than the base has). Without the pin dnf takes the newest that fits (6.8.3 then).
dnf5 versionlock delete plasma-setup >/dev/null 2>&1 || true
dnf5 -y install plasma-setup efibootmgr
rpm -q plasma-setup
systemctl enable plasma-setup.service
# Its first page ("Before we get started…") only had a "Dark Theme" switch, which coloured the
# wizard itself and not the start-up screen after it, so people thought it was broken; with the
# switch hidden the page was blank (2026-12-13). Now it is Kan-chan saying hello and what comes
# next (/usr/share/kantanos/plasma-setup/intro.qml), titled "Welcome to KantanOS". Its last page
# showed KDE's mascots; their picture is replaced with Kan-chan waving and "All set! Click Finish
# to sign in." Checked, so a new plasma-setup that moves these files stops the build.
PS=/usr/share/plasma/packages
KS=/usr/share/kantanos/plasma-setup
test -f "$PS/org.kde.plasmasetup.prepare/contents/ui/main.qml"
grep -q "SetupModule" "$PS/org.kde.plasmasetup.prepare/contents/ui/main.qml"
install -m 0644 "$KS/intro.qml" "$PS/org.kde.plasmasetup.prepare/contents/ui/main.qml"
python3 - "$PS" "$KS" <<'PY'
import glob, json, os, re, shutil, sys
ps, ks = sys.argv[1:3]
# page title of the first page
for meta in glob.glob(os.path.join(ps, "org.kde.plasmasetup.prepare", "metadata.json")):
    d = json.load(open(meta, encoding="utf-8"))
    k = d["KPlugin"]
    for key in [x for x in k if x.startswith("Name[")]:
        del k[key]
    k["Name"] = "Welcome to KantanOS"
    k["Name[ja]"] = "KantanOSへようこそ"
    json.dump(d, open(meta, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
# the last page: every picture it shows becomes Kan-chan
ui = os.path.join(ps, "org.kde.plasmasetup.finished", "contents", "ui")
qml = open(os.path.join(ui, "main.qml"), encoding="utf-8").read()
pics = re.findall(r'source:\s*"([^"/]+\.(?:png|svg))"', qml)
assert pics, "plasma-setup changed: no picture found on its last page (" + ui + ")"
for name in pics:
    dst = os.path.join(ui, name)
    if name.endswith(".svg"):        # a picture drawn as SVG: point it at our PNG instead
        qml = qml.replace('"%s"' % name, '"file://%s/kanchan-finished.png"' % ks)
    else:
        shutil.copyfile(os.path.join(ks, "kanchan-finished.png"), dst)
open(os.path.join(ui, "main.qml"), "w", encoding="utf-8").write(qml)
print("plasma-setup: Kan-chan on the last page in place of", pics)
PY
grep -q "kanchan-hello.png" "$PS/org.kde.plasmasetup.prepare/contents/ui/main.qml"
! grep -q "darkThemeCard" "$PS/org.kde.plasmasetup.prepare/contents/ui/main.qml"

# The app menu's Favorites: KantanOS's own list, not the base system's (which pinned the Bazzite
# Portal, Lutris, Bazaar and the Konsole terminal; seen 2026-12-13). Read once per new account.
FAVS=/usr/share/kde-settings/kde-profile/default/xdg/kicker-extra-favoritesrc
test -f "$FAVS"
cat > "$FAVS" <<'FAV'
[General]
Prepend=kantanos-modes.desktop;preferred://browser;kantanos-app-store.desktop;org.kde.dolphin.desktop;steam.desktop;kantanos-kanchan.desktop;kantanos-welcome.desktop;systemsettings.desktop;
IgnoreDefaults=true
FAV
# A firmware start-up entry for KantanOS when the installer didn't make one (seen on a real PC)
systemctl enable kantanos-boot-entry.service
# ...and the names the installer and the firmware give KantanOS from the start, so the F12 menu
# never shows "Bazzite" and "Fedora" (seen right after installing, 2026-12-13; boot-entry only
# fixes it at the first start). The installer (bootupd) names its entry after the first word of
# /etc/system-release ("Bazzite release 45" made "Bazzite"); the firmware's fallback names its
# entry from shim's BOOTX64.CSV, which Fedora's shim fills in as "Fedora".
rm -f /etc/system-release
echo "KantanOS release $(. /usr/lib/os-release && echo "$VERSION_ID") (Kinoite)" > /etc/system-release
grep -q "^KantanOS release " /etc/system-release
for csv in /usr/lib/efi/shim/*/EFI/fedora/BOOTX64.CSV; do
    test -f "$csv" || continue
    python3 -c 'import sys; open(sys.argv[1], "wb").write("shimx64.efi,KantanOS,,This is the boot entry for KantanOS\n".encode("utf-16"))' "$csv"
done
# bootupd (what the installer uses to fill the EFI partition) may copy from its own snapshot,
# made when the base image was built, instead of /usr/lib/efi: name the entry there too.
for csv in /usr/lib/bootupd/updates/EFI/*/BOOTX64.CSV; do
    test -f "$csv" || continue
    python3 -c 'import sys; open(sys.argv[1], "wb").write("shimx64.efi,KantanOS,,This is the boot entry for KantanOS\n".encode("utf-16"))' "$csv"
done
python3 -c 'import glob; fs = glob.glob("/usr/lib/efi/shim/*/EFI/fedora/BOOTX64.CSV"); assert fs and all("KantanOS" in open(f, "rb").read().decode("utf-16") for f in fs), fs'
python3 -c 'import glob; fs = glob.glob("/usr/lib/bootupd/updates/EFI/*/BOOTX64.CSV"); assert all("KantanOS" in open(f, "rb").read().decode("utf-16") for f in fs), fs'

# The system drive is called "KantanOS" in Files, not the installer's label "root" (once).
systemctl enable kantanos-drive-label.service

# On a screen whose best picture is bigger than 1080p, the first picture is 1080p (the person can
# pick 4K in Display settings). Stops a black login screen on older PCs with 4K TVs.
systemctl enable kantanos-safe-picture.service
systemctl enable kantanos-graphics-edition.service
# Right after installing on a PC with an older NVIDIA card: the switch, shown on the boot screen
systemctl enable kantanos-graphics-edition-start.service

# Starter apps (browser, viewers, media player) are installed on first boot.
systemctl enable kantanos-flatpak-setup.service
systemctl enable kantanos-flatpak-gpu.service
# kantanos-flatpak-gpu does the base image's NVIDIA-for-Flatpak job. Its own pair would install
# the same thing at the same time (Flatpak allows one system install at a time), and its notifier
# says "Bazzite noticed…" with buttons for Bazaar and a Bazzite Welcome action KantanOS doesn't have.
for u in ublue-nvidia-flatpak-runtime-sync.service ublue-nvidia-flatpak-runtime-verify.service; do
    if [ -f "/usr/lib/systemd/system/$u" ]; then
        systemctl disable "$u" || true
        if systemctl is-enabled -q "$u"; then echo "$u is still enabled"; exit 1; fi
    fi
done

# Apps that aren't in the app store (NordVPN, a downloaded .rpm): installed the KantanOS way by
# /usr/libexec/kantanos/app-install, also when someone types dnf/rpm/yum or runs a maker's
# install script (the safety net in /usr/libexec/kantanos/shims, linked from /usr/local/bin).
# After the restart this finishes them: the installer's group, the app's background service.
systemctl enable kantanos-app-finish.service
# A maker's setup program (.sh, .run: double-click, or "Run installer as administrator" in Files)
# runs on KantanOS itself with /usr kept safe, then its files move to /usr/local and /etc
# (/usr/libexec/kantanos/script-install). Programs copied into /opt or /usr/local by hand get an
# app menu entry (kantanos-new-programs.path).
systemctl enable kantanos-new-programs.path

# Block bad sites: the PC fetches Dan Pollock's list (someonewhocares.org/hosts) itself, soon
# after start-up and then about weekly, and writes the names into its own part of /etc/hosts;
# the safe look-up service (Quad9) is set in the same step. Both are on until someone turns
# them off in Welcome → Tools → Block bad sites (/usr/libexec/kantanos/site-blocker).
systemctl enable kantanos-site-blocker.timer

gtk-update-icon-cache -f /usr/share/icons/hicolor || true

### 5. Boot splash ------------------------------------------------------------
# Reuse the stock spinner artwork, with the KantanOS logo as the watermark.
THEME=/usr/share/plymouth/themes/kantanos
cp -n /usr/share/plymouth/themes/spinner/*.png "$THEME/"
sed -i 's|^Theme=.*|Theme=kantanos|' /usr/share/plymouth/plymouthd.defaults

KVER="$(ls /usr/lib/modules | head -n1)"
export DRACUT_NO_XATTR=1
/usr/bin/dracut --no-hostonly --kver "$KVER" --reproducible --zstd --add ostree \
    --tmpdir /tmp -f "/usr/lib/modules/$KVER/initramfs.img"
chmod 0600 "/usr/lib/modules/$KVER/initramfs.img"

### 5b. Repositories for the installer builder -----------------------------------
# Fedora keeps its repo definitions in /usr/share/dnf5/repos.d; the ISO builder
# (bootc-image-builder) only reads /etc/yum.repos.d, so mirror them there.
if [ -d /usr/share/dnf5/repos.d ]; then
    for f in /usr/share/dnf5/repos.d/*.repo; do
        [ -e "/etc/yum.repos.d/$(basename "$f")" ] || cp "$f" /etc/yum.repos.d/
    done
fi
dnf5 repolist

### 6. Clean up ---------------------------------------------------------------
dnf5 clean all
rm -rf /var/lib/dnf /tmp/* || true
