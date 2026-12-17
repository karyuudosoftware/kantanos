#!/usr/bin/python3
"""Google's libndk_translation ARM-to-x86_64 layer for Waydroid.

Installs Google's ChromeOS/Android NDK translation prebuilts into Waydroid's
overlay (/var/lib/waydroid/overlay/system) and configures waydroid.cfg
[properties] so ARM/ARM64 Android apps run on x86_64 PCs without touching /usr.

  libndk.py install     download (verified by MD5), unpack to overlay, set props
  libndk.py status      exit 0 if installed, 1 otherwise
  libndk.py --self-test offline unit test
"""
import configparser
import hashlib
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

CFG_DEFAULT = "/var/lib/waydroid/waydroid.cfg"
OVERLAY_DEFAULT = "/var/lib/waydroid/overlay"
CACHE_DEFAULT = "/var/lib/waydroid/cache_http"

# Prebuilt Google ChromeOS / Android SDK libndk_translation archives used by
# ublue-os/waydroid_script and casualsnek/waydroid_script (pinned by commit + MD5).
ARCHIVES = {
    "11": (
        "https://github.com/supremegamers/vendor_google_proprietary_ndk_translation-prebuilt/"
        "archive/9324a8914b649b885dad6f2bfd14a67e5d1520bf.zip",
        "c9572672d1045594448068079b34c350",
    ),
    "13": (
        "https://github.com/supremegamers/vendor_google_proprietary_ndk_translation-prebuilt/"
        "archive/68734c52556d3d7a6db34c603dd9276915c29f2f.zip",
        "0b2207c490fcb400aa5c87fcf0d52d38",
    ),
}

PROPS = {
    "ro.product.cpu.abilist": "x86_64,x86,arm64-v8a,armeabi-v7a,armeabi",
    "ro.product.cpu.abilist32": "x86,armeabi-v7a,armeabi",
    "ro.product.cpu.abilist64": "x86_64,arm64-v8a",
    "ro.dalvik.vm.native.bridge": "libndk_translation.so",
    "ro.enable.native.bridge.exec": "1",
    "ro.vendor.enable.native.bridge.exec": "1",
    "ro.vendor.enable.native.bridge.exec64": "1",
    "ro.ndk_translation.version": "0.2.3",
    "ro.dalvik.vm.isa.arm": "x86",
    "ro.dalvik.vm.isa.arm64": "x86_64",
}

MARKER_FILES = (
    "system/lib64/libndk_translation.so",
    "system/etc/init/ndk_translation.rc",
)


def parse_android_version(build_prop_text):
    """Extract Android major version ('11' or '13') from build.prop contents."""
    for key in ("ro.build.version.release=", "ro.system.build.version.release="):
        for line in build_prop_text.splitlines():
            line = line.strip()
            if line.startswith(key):
                major = line.split("=", 1)[1].strip().split(".", 1)[0]
                if major in ARCHIVES:
                    return major
    return "13"


def detect_android_version(cfg_path=CFG_DEFAULT):
    """Detect whether the installed Waydroid system.img is Android 11 or 13."""
    c = configparser.ConfigParser(interpolation=None)
    c.optionxform = str
    c.read(cfg_path)
    images_path = c.get("waydroid", "images_path", fallback="/var/lib/waydroid/images")
    sys_img = os.path.join(images_path, "system.img")
    if os.path.isfile(sys_img):
        mnt = tempfile.mkdtemp(prefix="kantanos-waydroid-mnt-")
        mounted = False
        try:
            r = subprocess.run(
                ["mount", "-o", "ro,loop", sys_img, mnt],
                capture_output=True, text=True, timeout=30,
            )
            if r.returncode == 0:
                mounted = True
                for rel in ("system/build.prop", "build.prop"):
                    bp = os.path.join(mnt, rel)
                    if os.path.isfile(bp):
                        with open(bp, encoding="utf-8", errors="replace") as f:
                            return parse_android_version(f.read())
        except (OSError, subprocess.TimeoutExpired):
            pass
        finally:
            if mounted:
                subprocess.run(["umount", mnt], capture_output=True, timeout=30)
            try:
                os.rmdir(mnt)
            except OSError:
                pass
    return "13"


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def download_archive(version, cache_dir=CACHE_DEFAULT):
    """Download the verified libndk zip for the given Android version."""
    if version not in ARCHIVES:
        raise ValueError(f"unsupported Android version: {version}")
    url, expected_md5 = ARCHIVES[version]
    os.makedirs(cache_dir, exist_ok=True)
    dest = os.path.join(cache_dir, f"libndk-{version}.zip")
    if os.path.isfile(dest) and md5_file(dest) == expected_md5:
        return dest

    part = dest + ".part"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KantanOS-android-setup/1.0"})
        with urllib.request.urlopen(req, timeout=180) as resp, open(part, "wb") as out:
            shutil.copyfileobj(resp, out, length=1 << 16)
        got = md5_file(part)
        if got != expected_md5:
            raise RuntimeError(f"libndk checksum mismatch (expected {expected_md5}, got {got})")
        os.replace(part, dest)
        return dest
    except Exception:
        try:
            os.remove(part)
        except OSError:
            pass
        raise


def _safe_rel(path):
    norm = os.path.normpath(path)
    if norm in ("", ".") or norm.startswith("..") or os.path.isabs(norm):
        return None
    return norm


def _apply_perm(path, rel, is_dir, is_link, set_owner):
    in_bin = rel == "bin" or rel.startswith("bin/")
    gid = 2000 if in_bin else 0
    if set_owner:
        os.lchown(path, 0, gid)
    if not is_link:
        mode = 0o755 if (is_dir or in_bin) else 0o644
        os.chmod(path, mode)


def extract_prebuilts(zip_path, overlay_system_dir, set_owner=True):
    """Extract prebuilts/* from a libndk archive into overlay/system with Android permissions."""
    os.makedirs(overlay_system_dir, exist_ok=True)
    extracted = 0
    with zipfile.ZipFile(zip_path) as z:
        prefix = None
        for name in z.namelist():
            idx = name.find("/prebuilts/")
            if idx != -1:
                prefix = name[: idx + len("/prebuilts/")]
                break
            if name.startswith("prebuilts/"):
                prefix = "prebuilts/"
                break
        if prefix is None:
            raise RuntimeError("archive has no prebuilts/ directory")

        for info in z.infolist():
            if not info.filename.startswith(prefix):
                continue
            raw_rel = info.filename[len(prefix):]
            if not raw_rel:
                continue
            rel = _safe_rel(raw_rel)
            if rel is None:
                raise RuntimeError(f"unsafe archive path: {info.filename}")

            dest = os.path.join(overlay_system_dir, rel)
            unix_mode = info.external_attr >> 16
            is_link = stat.S_ISLNK(unix_mode)
            is_dir = info.is_dir()

            if is_dir:
                os.makedirs(dest, exist_ok=True)
                _apply_perm(dest, rel, is_dir=True, is_link=False, set_owner=set_owner)
                continue

            parent = os.path.dirname(dest)
            if parent:
                os.makedirs(parent, exist_ok=True)
                cur = parent
                while os.path.abspath(cur) != os.path.abspath(overlay_system_dir):
                    cur_rel = os.path.relpath(cur, overlay_system_dir)
                    if cur_rel == "." or cur_rel.startswith(".."):
                        break
                    _apply_perm(cur, cur_rel, is_dir=True, is_link=False, set_owner=set_owner)
                    cur = os.path.dirname(cur)

            if os.path.lexists(dest):
                if os.path.isdir(dest) and not os.path.islink(dest):
                    shutil.rmtree(dest)
                else:
                    os.unlink(dest)

            if is_link:
                target = z.read(info).decode("utf-8")
                os.symlink(target, dest)
                _apply_perm(dest, rel, is_dir=False, is_link=True, set_owner=set_owner)
            else:
                with z.open(info) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out, length=1 << 16)
                _apply_perm(dest, rel, is_dir=False, is_link=False, set_owner=set_owner)
                extracted += 1

    if extracted == 0:
        raise RuntimeError("no files extracted from libndk archive")
    return extracted


def apply_config(cfg_path=CFG_DEFAULT):
    """Enable mount_overlays and write libndk native-bridge properties to waydroid.cfg."""
    c = configparser.ConfigParser(interpolation=None)
    c.optionxform = str
    c.read(cfg_path)
    if not c.has_section("waydroid"):
        c.add_section("waydroid")
    c.set("waydroid", "mount_overlays", "True")
    if not c.has_section("properties"):
        c.add_section("properties")
    for k, v in PROPS.items():
        c.set("properties", k, v)
    with open(cfg_path, "w", encoding="utf-8") as f:
        c.write(f)


def is_installed(cfg_path=CFG_DEFAULT, overlay_dir=OVERLAY_DEFAULT):
    """True if libndk_translation files are present in overlay and enabled in waydroid.cfg."""
    if not all(os.path.isfile(os.path.join(overlay_dir, m)) for m in MARKER_FILES):
        return False
    c = configparser.ConfigParser(interpolation=None)
    c.optionxform = str
    try:
        c.read(cfg_path)
    except OSError:
        return False
    return (
        c.get("properties", "ro.dalvik.vm.native.bridge", fallback="") == "libndk_translation.so"
        and "arm64-v8a" in c.get("properties", "ro.product.cpu.abilist", fallback="")
    )


def install(
    cfg_path=CFG_DEFAULT,
    overlay_dir=OVERLAY_DEFAULT,
    cache_dir=CACHE_DEFAULT,
    version=None,
    archive_path=None,
    set_owner=True,
):
    if platform.machine() != "x86_64" and archive_path is None:
        return False
    ver = version or detect_android_version(cfg_path)
    zip_path = archive_path or download_archive(ver, cache_dir=cache_dir)
    overlay_sys = os.path.join(overlay_dir, "system")
    extract_prebuilts(zip_path, overlay_sys, set_owner=set_owner)
    for m in MARKER_FILES:
        if not os.path.isfile(os.path.join(overlay_dir, m)):
            raise RuntimeError(f"expected file missing after extract: {m}")
    apply_config(cfg_path)
    return True


def self_test():
    assert parse_android_version("ro.build.version.release=11\n") == "11"
    assert parse_android_version("ro.build.version.release=13\n") == "13"
    assert parse_android_version("ro.system.build.version.release=11.0\n") == "11"
    assert parse_android_version("unrelated=1\n") == "13"

    tmp = tempfile.mkdtemp(prefix="kantanos-libndk-test-")
    try:
        cfg = os.path.join(tmp, "waydroid.cfg")
        overlay = os.path.join(tmp, "overlay")
        with open(cfg, "w", encoding="utf-8") as f:
            f.write("[waydroid]\nimages_path = /var/lib/waydroid/images\n\n[properties]\npersist.waydroid.multi_windows = true\n")

        assert not is_installed(cfg, overlay)

        fake_zip = os.path.join(tmp, "libndk.zip")
        root = "vendor_google_proprietary_ndk_translation-prebuilt-test/prebuilts/"
        with zipfile.ZipFile(fake_zip, "w") as z:
            z.writestr(root + "bin/arm/linker", b"#!/bin/sh\n")
            z.writestr(root + "bin/ndk_translation_program_runner_binfmt_misc", b"ELF")
            z.writestr(root + "etc/init/ndk_translation.rc", b"on early-init\n")
            z.writestr(root + "lib/libndk_translation.so", b"ELF32")
            z.writestr(root + "lib64/libndk_translation.so", b"ELF64")

        assert len(md5_file(fake_zip)) == 32
        assert install(cfg_path=cfg, overlay_dir=overlay, version="13", archive_path=fake_zip, set_owner=False)
        assert is_installed(cfg, overlay)

        linker_mode = stat.S_IMODE(os.stat(os.path.join(overlay, "system/bin/arm/linker")).st_mode)
        lib_mode = stat.S_IMODE(os.stat(os.path.join(overlay, "system/lib64/libndk_translation.so")).st_mode)
        assert linker_mode == 0o755, oct(linker_mode)
        assert lib_mode == 0o644, oct(lib_mode)

        c = configparser.ConfigParser(interpolation=None)
        c.optionxform = str
        c.read(cfg)
        assert c.get("waydroid", "mount_overlays") == "True"
        assert c.get("properties", "persist.waydroid.multi_windows") == "true"
        for k, v in PROPS.items():
            assert c.get("properties", k) == v, (k, v)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("libndk self-test ok")


def main():
    args = sys.argv[1:]
    if "--self-test" in args:
        self_test()
        return 0
    if args and args[0] == "status":
        return 0 if is_installed() else 1
    if args and args[0] == "install":
        install()
        return 0
    print("usage: libndk.py install | status | --self-test", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
