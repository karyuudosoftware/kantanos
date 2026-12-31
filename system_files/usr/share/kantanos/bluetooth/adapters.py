#!/usr/bin/python3
"""KantanOS Bluetooth adapter discovery and udev rule management.

Finds every Bluetooth adapter on the PC — including USB adapters that have been
turned off (deauthorized) via udev — and writes /etc/udev/rules.d/90-kantanos-bluetooth.rules
so turned-off adapters stay off across restarts and OS updates while Wi-Fi stays on.

  adapters.py --self-test    prints "ok"
"""
import glob
import os
import re
import subprocess
import sys
import tempfile
import time

RULES_REL = os.path.join("udev", "rules.d", "90-kantanos-bluetooth.rules")
RULES_HEADER = (
    "# Managed by KantanOS Bluetooth adapters (/usr/libexec/kantanos/bluetooth-adapter).\n"
    "# Devices listed here stay turned off across restarts so another Bluetooth adapter is used instead.\n"
)
VALID_HEX = re.compile(r"^[0-9a-f]{4}$")
RULE_RE = re.compile(
    r'ATTRS?\{idVendor\}=="([0-9a-fA-F]{4})".*ATTRS?\{idProduct\}=="([0-9a-fA-F]{4})".*ATTR\{authorized\}="0"'
)
VENDOR_SUFFIX_RE = re.compile(
    r",?\s*\b(?:Corp\.?|Corporation|Inc\.?|Incorporated|Ltd\.?|Limited|Co\.?(?:\s*,\s*Ltd\.?)?|GmbH|AG|LLC|S\.A\.?|PLC|Technologies|Semiconductor)\.?$",
    re.I,
)
GENERIC_PRODUCT_NAMES = {
    "bluetooth",
    "bluetooth radio",
    "bluetooth adapter",
    "bluetooth controller",
    "usb bluetooth",
    "wireless controller",
}


def _read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def parse_id(pair_str):
    """Parse and strictly validate a 'vvvv:pppp' USB ID string."""
    if not isinstance(pair_str, str) or ":" not in pair_str:
        raise ValueError(f"Invalid USB adapter ID: {pair_str!r}")
    vendor, product = (part.strip().lower() for part in pair_str.split(":", 1))
    if not VALID_HEX.match(vendor) or not VALID_HEX.match(product):
        raise ValueError(f"Invalid USB adapter ID: {pair_str!r}")
    return vendor, product


def format_id(vendor, product):
    return f"{vendor.lower()}:{product.lower()}"


def clean_vendor_name(name):
    text = (name or "").strip()
    while text:
        shorter = VENDOR_SUFFIX_RE.sub("", text).strip(" ,")
        if shorter == text or not shorter:
            break
        text = shorter
    return text


def lookup_usb_ids(pairs, usb_ids_path="/usr/share/hwdata/usb.ids"):
    """Look up (vendor_name, model_name) for a set of (vendor, product) hex tuples."""
    wanted_vendors = {v for v, _ in pairs}
    wanted_pairs = set(pairs)
    vendors = {}
    models = {}
    if not wanted_vendors or not os.path.isfile(usb_ids_path):
        return {p: ("", "") for p in wanted_pairs}
    current_vendor = None
    try:
        with open(usb_ids_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line or line[0] in "#\r\n":
                    continue
                if line.startswith("C "):
                    break  # device classes section starts after vendor/device list
                if not line[0].isspace():
                    parts = line.strip().split(None, 1)
                    if len(parts) == 2 and VALID_HEX.match(parts[0].lower()):
                        vid = parts[0].lower()
                        current_vendor = vid if vid in wanted_vendors else None
                        if current_vendor:
                            vendors[vid] = parts[1].strip()
                    else:
                        current_vendor = None
                elif current_vendor and line.startswith("\t") and not line.startswith("\t\t"):
                    parts = line.strip().split(None, 1)
                    if len(parts) == 2 and VALID_HEX.match(parts[0].lower()):
                        pid = parts[0].lower()
                        if (current_vendor, pid) in wanted_pairs:
                            models[(current_vendor, pid)] = parts[1].strip()
    except OSError:
        pass
    return {p: (vendors.get(p[0], ""), models.get(p, "")) for p in wanted_pairs}


def build_friendly_name(vendor, product, sysfs_vendor, sysfs_product, db_vendor, db_model):
    """Build a clear, jargon-free hardware name without duplicating the brand."""
    brand = clean_vendor_name(db_vendor or sysfs_vendor)
    prod = (sysfs_product or "").strip()
    model = (db_model or "").strip()

    chosen = ""
    if prod and prod.lower() not in GENERIC_PRODUCT_NAMES:
        chosen = prod
    elif model:
        chosen = model
    elif prod:
        chosen = prod

    if chosen and brand:
        first_word = re.split(r"[\s/-]+", brand.lower())[0]
        if brand.lower() in chosen.lower() or (len(first_word) >= 3 and first_word in chosen.lower()):
            return chosen
        return f"{brand} {chosen}"
    if chosen:
        return chosen
    if brand:
        return f"{brand} Bluetooth adapter"
    return f"Bluetooth adapter ({vendor}:{product})"


def rules_path(etc_root="/etc"):
    return os.path.join(etc_root, RULES_REL)


def _scan_rule_file(path):
    found = set()
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                m = RULE_RE.search(stripped)
                if m:
                    found.add((m.group(1).lower(), m.group(2).lower()))
    except OSError:
        pass
    return found


def read_managed_disabled(etc_root="/etc"):
    return _scan_rule_file(rules_path(etc_root))


def read_external_disabled(etc_root="/etc"):
    """Find (vendor, product) pairs disabled by other user-created files in /etc/udev/rules.d/."""
    rules_dir = os.path.join(etc_root, "udev", "rules.d")
    managed_name = os.path.basename(RULES_REL)
    external = {}
    if not os.path.isdir(rules_dir):
        return external
    try:
        entries = sorted(os.listdir(rules_dir))
    except OSError:
        return external
    for name in entries:
        if not name.endswith(".rules") or name == managed_name:
            continue
        for pair in _scan_rule_file(os.path.join(rules_dir, name)):
            external.setdefault(pair, []).append(name)
    return external


def _is_usb_bluetooth_device(usb_dir, entry, vendor, product, known_disabled):
    dev_dir = os.path.join(usb_dir, entry)
    cls = _read_text(os.path.join(dev_dir, "bDeviceClass")).lower()
    sub = _read_text(os.path.join(dev_dir, "bDeviceSubClass")).lower()
    proto = _read_text(os.path.join(dev_dir, "bDeviceProtocol")).lower()
    if (cls, sub, proto) == ("e0", "01", "01"):
        return True
    if (vendor, product) in known_disabled:
        return True
    # Composite or vendor-class Bluetooth dongles expose e0/01/01, btusb, or bluetooth/hci* on an interface
    prefix = entry + ":"
    try:
        for child in os.listdir(usb_dir):
            if not child.startswith(prefix):
                continue
            if_dir = os.path.join(usb_dir, child)
            icls = _read_text(os.path.join(if_dir, "bInterfaceClass")).lower()
            isub = _read_text(os.path.join(if_dir, "bInterfaceSubClass")).lower()
            iproto = _read_text(os.path.join(if_dir, "bInterfaceProtocol")).lower()
            if (icls, isub, iproto) == ("e0", "01", "01"):
                return True
            drv = os.path.join(if_dir, "driver")
            if os.path.islink(drv) and os.path.basename(os.readlink(drv)) == "btusb":
                return True
            if glob.glob(os.path.join(if_dir, "bluetooth", "hci*")):
                return True
    except OSError:
        pass
    return False


def _probe_bluez_info(hci_names):
    """Best-effort lookup of BlueZ MAC addresses and default controller (never fatal)."""
    default_addr = ""
    hci_addrs = {}
    if not hci_names:
        return default_addr, hci_addrs
    try:
        r = subprocess.run(["bluetoothctl", "list"], capture_output=True, text=True, timeout=2)
        for line in (r.stdout or "").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "Controller" and "[default]" in line:
                default_addr = parts[1].upper()
                break
    except (OSError, subprocess.SubprocessError):
        pass
    for hci in hci_names:
        try:
            r = subprocess.run(
                ["busctl", "get-property", "org.bluez", f"/org/bluez/{hci}", "org.bluez.Adapter1", "Address"],
                capture_output=True, text=True, timeout=2,
            )
            m = re.search(r'"([0-9A-Fa-f:]{17})"', r.stdout or "")
            if m:
                hci_addrs[hci] = m.group(1).upper()
        except (OSError, subprocess.SubprocessError):
            pass
    return default_addr, hci_addrs


def discover_adapters(
    sys_root="/sys",
    etc_root="/etc",
    usb_ids_path="/usr/share/hwdata/usb.ids",
    probe_bluez=None,
):
    """Discover all Bluetooth adapters (active and disabled) on the system."""
    if probe_bluez is None:
        probe_bluez = sys_root == "/sys"

    managed_disabled = read_managed_disabled(etc_root)
    external_disabled = read_external_disabled(etc_root)
    known_disabled = managed_disabled | set(external_disabled.keys())

    # Map sysfs realpaths of hci* devices so we can associate them with USB devices
    bt_class_dir = os.path.join(sys_root, "class", "bluetooth")
    hci_paths = {}
    if os.path.isdir(bt_class_dir):
        for name in sorted(os.listdir(bt_class_dir)):
            if re.match(r"^hci\d+$", name):
                hci_paths[name] = os.path.realpath(os.path.join(bt_class_dir, name))

    usb_dir = os.path.join(sys_root, "bus", "usb", "devices")
    raw_usb = []
    if os.path.isdir(usb_dir):
        for entry in sorted(os.listdir(usb_dir)):
            if ":" in entry or entry.startswith("usb"):
                continue
            dev_dir = os.path.join(usb_dir, entry)
            if not os.path.isdir(dev_dir):
                continue
            vendor = _read_text(os.path.join(dev_dir, "idVendor")).lower()
            product = _read_text(os.path.join(dev_dir, "idProduct")).lower()
            if not VALID_HEX.match(vendor) or not VALID_HEX.match(product):
                continue
            if not _is_usb_bluetooth_device(usb_dir, entry, vendor, product, known_disabled):
                continue
            auth = _read_text(os.path.join(dev_dir, "authorized"))
            enabled = auth != "0"
            real_dev = os.path.realpath(dev_dir)
            matched_hcis = [
                h for h, hp in hci_paths.items()
                if hp == real_dev or hp.startswith(real_dev + os.sep)
            ]
            raw_usb.append({
                "vendor": vendor,
                "product": product,
                "pair": (vendor, product),
                "dev_dir": dev_dir,
                "sysfs_vendor": _read_text(os.path.join(dev_dir, "manufacturer")),
                "sysfs_product": _read_text(os.path.join(dev_dir, "product")),
                "enabled": enabled,
                "hcis": matched_hcis,
            })

    ids_map = lookup_usb_ids({item["pair"] for item in raw_usb}, usb_ids_path=usb_ids_path)
    default_addr, hci_addrs = _probe_bluez_info(list(hci_paths.keys())) if probe_bluez else ("", {})

    # Group by (vendor, product) so rules stay stable even if a USB dongle moves ports
    grouped = {}
    matched_all_hcis = set()
    for item in raw_usb:
        pair = item["pair"]
        matched_all_hcis.update(item["hcis"])
        db_vendor, db_model = ids_map.get(pair, ("", ""))
        name = build_friendly_name(
            item["vendor"], item["product"],
            item["sysfs_vendor"], item["sysfs_product"],
            db_vendor, db_model,
        )
        aid = format_id(item["vendor"], item["product"])
        if aid not in grouped:
            grouped[aid] = {
                "id": aid,
                "vendor": item["vendor"],
                "product": item["product"],
                "name": name,
                "bus": "usb",
                "controllable": True,
                "enabled": item["enabled"],
                "saved_disabled": pair in managed_disabled,
                "external_rules": list(external_disabled.get(pair, [])),
                "sysfs_paths": [item["dev_dir"]],
                "hcis": list(item["hcis"]),
                "default": False,
                "count": 1,
            }
        else:
            rec = grouped[aid]
            rec["sysfs_paths"].append(item["dev_dir"])
            rec["hcis"] = sorted(set(rec["hcis"] + item["hcis"]))
            rec["enabled"] = rec["enabled"] or item["enabled"]
            rec["count"] += 1

    adapters = list(grouped.values())

    # Include any non-USB Bluetooth controllers (e.g. UART/SDIO on laptops/SBCs) as read-only
    for hci in sorted(set(hci_paths.keys()) - matched_all_hcis):
        adapters.append({
            "id": f"hci:{hci}",
            "vendor": "",
            "product": "",
            "name": f"Built-in Bluetooth ({hci})",
            "bus": "other",
            "controllable": False,
            "enabled": True,
            "saved_disabled": False,
            "external_rules": [],
            "sysfs_paths": [],
            "hcis": [hci],
            "default": False,
            "count": 1,
        })

    if default_addr:
        for rec in adapters:
            if any(hci_addrs.get(h) == default_addr for h in rec["hcis"]):
                rec["default"] = True

    adapters.sort(key=lambda a: (a["name"].lower(), a["id"]))
    return adapters


def build_rules_text(disabled_pairs):
    if not disabled_pairs:
        return ""
    lines = [RULES_HEADER.rstrip("\n")]
    for vendor, product in sorted(set(disabled_pairs)):
        lines.append(
            f'ACTION=="add|change", SUBSYSTEM=="usb", ENV{{DEVTYPE}}=="usb_device", '
            f'ATTR{{idVendor}}=="{vendor}", ATTR{{idProduct}}=="{product}", ATTR{{authorized}}="0"'
        )
    return "\n".join(lines) + "\n"


def apply_disabled(
    disabled_ids,
    sys_root="/sys",
    etc_root="/etc",
    usb_ids_path="/usr/share/hwdata/usb.ids",
    run_udevadm=True,
    probe_bluez=None,
):
    """Persist disabled USB Bluetooth IDs in /etc/udev/rules.d/ and apply immediately."""
    if not isinstance(disabled_ids, list):
        raise ValueError("disabled must be a list of vendor:product IDs")

    wanted_pairs = set()
    for raw in disabled_ids:
        wanted_pairs.add(parse_id(raw))

    current = discover_adapters(
        sys_root=sys_root, etc_root=etc_root, usb_ids_path=usb_ids_path, probe_bluez=False
    )
    managed_existing = read_managed_disabled(etc_root)
    allowed_pairs = {
        (a["vendor"], a["product"]) for a in current if a["controllable"]
    } | managed_existing

    unknown = wanted_pairs - allowed_pairs
    if unknown:
        bad = ", ".join(format_id(v, p) for v, p in sorted(unknown))
        raise ValueError(f"Refusing to change non-Bluetooth device(s): {bad}")

    rpath = rules_path(etc_root)
    content = build_rules_text(wanted_pairs)
    if content:
        os.makedirs(os.path.dirname(rpath), exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".90-kantanos-bt-", dir=os.path.dirname(rpath))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(content)
            os.chmod(tmp, 0o644)
            os.replace(tmp, rpath)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    else:
        if os.path.exists(rpath):
            os.unlink(rpath)

    if run_udevadm:
        subprocess.run(["udevadm", "control", "--reload-rules"], capture_output=True, timeout=15)

    # Apply immediately to every connected USB Bluetooth adapter without requiring a reboot
    toggled = False
    for rec in current:
        if not rec["controllable"]:
            continue
        pair = (rec["vendor"], rec["product"])
        target = "0" if pair in wanted_pairs else "1"
        for dev_dir in rec["sysfs_paths"]:
            auth_file = os.path.join(dev_dir, "authorized")
            if os.path.exists(auth_file):
                if _read_text(auth_file) != target:
                    toggled = True
                with open(auth_file, "w", encoding="utf-8") as fh:
                    fh.write(target)

    if toggled and run_udevadm:
        time.sleep(0.4)

    return status_report(
        sys_root=sys_root, etc_root=etc_root, usb_ids_path=usb_ids_path, probe_bluez=probe_bluez
    )


def status_report(
    sys_root="/sys",
    etc_root="/etc",
    usb_ids_path="/usr/share/hwdata/usb.ids",
    probe_bluez=None,
):
    adapters = discover_adapters(
        sys_root=sys_root, etc_root=etc_root, usb_ids_path=usb_ids_path, probe_bluez=probe_bluez
    )
    disabled = sorted(format_id(v, p) for v, p in read_managed_disabled(etc_root))
    return {
        "adapters": adapters,
        "managed_disabled": disabled,
        "rules_file": rules_path(etc_root),
    }


def _self_test():
    with tempfile.TemporaryDirectory() as root:
        sys_root = os.path.join(root, "sys")
        etc_root = os.path.join(root, "etc")
        ids_path = os.path.join(root, "usb.ids")

        with open(ids_path, "w", encoding="utf-8") as fh:
            fh.write(
                "8087  Intel Corp.\n"
                "\t0029  AX200 Bluetooth\n"
                "2357  TP-Link\n"
                "\t0604  UB500 Adapter\n"
                "046d  Logitech, Inc.\n"
                "\tc52b  Unifying Receiver\n"
            )

        def make_usb(name, vid, pid, cls, sub, proto, auth="1", product="", manufacturer=""):
            d = os.path.join(sys_root, "bus", "usb", "devices", name)
            os.makedirs(d, exist_ok=True)
            for k, v in (
                ("idVendor", vid), ("idProduct", pid),
                ("bDeviceClass", cls), ("bDeviceSubClass", sub), ("bDeviceProtocol", proto),
                ("authorized", auth),
            ):
                with open(os.path.join(d, k), "w", encoding="utf-8") as f:
                    f.write(v + "\n")
            if product:
                with open(os.path.join(d, "product"), "w", encoding="utf-8") as f:
                    f.write(product + "\n")
            if manufacturer:
                with open(os.path.join(d, "manufacturer"), "w", encoding="utf-8") as f:
                    f.write(manufacturer + "\n")
            return d

        make_usb("3-5", "8087", "0029", "e0", "01", "01", auth="1")
        make_usb("5-3.1.3", "2357", "0604", "e0", "01", "01", auth="1", product="TP-Link Bluetooth USB Adapter")
        make_usb("5-3.1.2", "046d", "c52b", "00", "00", "00", auth="1", product="USB Receiver")

        found = discover_adapters(sys_root=sys_root, etc_root=etc_root, usb_ids_path=ids_path, probe_bluez=False)
        assert len(found) == 2, f"expected 2 BT adapters, got {found}"
        by_id = {a["id"]: a for a in found}
        assert by_id["8087:0029"]["name"] == "Intel AX200 Bluetooth", by_id["8087:0029"]["name"]
        assert by_id["2357:0604"]["name"] == "TP-Link Bluetooth USB Adapter", by_id["2357:0604"]["name"]
        assert "046d:c52b" not in by_id

        # Disable internal adapter
        res = apply_disabled(["8087:0029"], sys_root=sys_root, etc_root=etc_root, usb_ids_path=ids_path, run_udevadm=False, probe_bluez=False)
        assert res["managed_disabled"] == ["8087:0029"]
        assert _read_text(os.path.join(sys_root, "bus/usb/devices/3-5/authorized")) == "0"
        assert _read_text(os.path.join(sys_root, "bus/usb/devices/5-3.1.3/authorized")) == "1"
        assert os.path.isfile(rules_path(etc_root))

        # Refuses non-Bluetooth USB device (Logitech mouse receiver)
        rejected = False
        try:
            apply_disabled(["046d:c52b"], sys_root=sys_root, etc_root=etc_root, usb_ids_path=ids_path, run_udevadm=False, probe_bluez=False)
        except ValueError:
            rejected = True
        assert rejected, "must refuse non-Bluetooth USB devices"

        # Detects external manual rule file
        ext_rule = os.path.join(etc_root, "udev", "rules.d", "90-disable-internal-bluetooth.rules")
        with open(ext_rule, "w", encoding="utf-8") as fh:
            fh.write('ACTION=="add|change", SUBSYSTEM=="usb", ATTR{idVendor}=="8087", ATTR{idProduct}=="0029", ATTR{authorized}="0"\n')
        found2 = discover_adapters(sys_root=sys_root, etc_root=etc_root, usb_ids_path=ids_path, probe_bluez=False)
        ext_rec = {a["id"]: a for a in found2}["8087:0029"]
        assert "90-disable-internal-bluetooth.rules" in ext_rec["external_rules"]

        # Re-enable all -> managed rule file removed and authorized flipped back to 1
        res2 = apply_disabled([], sys_root=sys_root, etc_root=etc_root, usb_ids_path=ids_path, run_udevadm=False, probe_bluez=False)
        assert res2["managed_disabled"] == []
        assert not os.path.exists(rules_path(etc_root))
        assert _read_text(os.path.join(sys_root, "bus/usb/devices/3-5/authorized")) == "1"

    print("ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        _self_test()
    else:
        import json
        print(json.dumps(status_report(), indent=2))
