"""Enigma2 / Sky Stream OS 2.0 & Sky Q declarative skin engine for KantanIPTV."""
import copy
import json
import os
import sys

HOME = os.path.expanduser("~")
if os.name == "nt":
    SKIN_FILE = os.path.join(os.environ.get("LOCALAPPDATA", HOME), "KantanIPTV", "skyq_skin.json")
elif sys.platform == "darwin":
    SKIN_FILE = os.path.join(HOME, "Library", "Application Support", "KantanIPTV", "skyq_skin.json")
else:
    SKIN_FILE = os.path.join(
        os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config")),
        "kantanos",
        "skyq_skin.json",
    )

PRESETS = {
    "Sky Stream OS 2.0": {
        "name": "Sky Stream OS 2.0",
        "bg_left": "#050D4F",
        "bg_right": "#0F249E",
        "bg_bottom": "#030830",
        "sidebar_bg": "#061057",
        "focus_fill": "#0A1B6E",
        "focus_channel": "#11288F",
        "focus_glow": "#38E8FF",
        "accent": "#22D3EE",
        "accent_bright": "#67F3FF",
        "prism_a": "#38E8FF",
        "prism_b": "#E879F9",
        "text": "#FFFFFF",
        "text_muted": "#B8C7F0",
        "divider": "#3B59B6",
        "progress_bg": "#15266B",
        "glass_alpha": 240,
        "font_scale": 1.0,
    },
    "Sky Q": {
        "name": "Sky Q",
        "bg_left": "#073E9B",
        "bg_right": "#177CE6",
        "bg_bottom": "#052B70",
        "sidebar_bg": "#083A8E",
        "focus_fill": "#06204D",
        "focus_channel": "#0C3B82",
        "focus_glow": "#8CD6FF",
        "accent": "#1E88FF",
        "accent_bright": "#76CEFF",
        "prism_a": "#76CEFF",
        "prism_b": "#FFFFFF",
        "text": "#FFFFFF",
        "text_muted": "#B6D4FA",
        "divider": "#4B93E8",
        "progress_bg": "#0B2C66",
        "glass_alpha": 238,
        "font_scale": 1.0,
    },
    "Slyk Onyx": {
        "name": "Slyk Onyx",
        "bg_left": "#090D16",
        "bg_right": "#152238",
        "bg_bottom": "#05070C",
        "sidebar_bg": "#0B101B",
        "focus_fill": "#0E294B",
        "focus_channel": "#15365F",
        "focus_glow": "#7DD3FC",
        "accent": "#38BDF8",
        "accent_bright": "#7DD3FC",
        "prism_a": "#38BDF8",
        "prism_b": "#A78BFA",
        "text": "#F8FAFC",
        "text_muted": "#94A3B8",
        "divider": "#2D4263",
        "progress_bg": "#1E293B",
        "glass_alpha": 244,
        "font_scale": 1.0,
    },
    "Kantan Ocean": {
        "name": "Kantan Ocean",
        "bg_left": "#063547",
        "bg_right": "#0F6C82",
        "bg_bottom": "#04222E",
        "sidebar_bg": "#052C3B",
        "focus_fill": "#041E29",
        "focus_channel": "#0A3F52",
        "focus_glow": "#67F0DF",
        "accent": "#14B8A6",
        "accent_bright": "#5EEAD4",
        "prism_a": "#5EEAD4",
        "prism_b": "#38BDF8",
        "text": "#F0FDFA",
        "text_muted": "#A3D9D8",
        "divider": "#2C7D8F",
        "progress_bg": "#093645",
        "glass_alpha": 238,
        "font_scale": 1.0,
    },
    "Classic Cable": {
        "name": "Classic Cable",
        "bg_left": "#151922",
        "bg_right": "#252D3D",
        "bg_bottom": "#0D1017",
        "sidebar_bg": "#11151D",
        "focus_fill": "#2A1F08",
        "focus_channel": "#3B2B0D",
        "focus_glow": "#FDE68A",
        "accent": "#F59E0B",
        "accent_bright": "#FBBF24",
        "prism_a": "#FBBF24",
        "prism_b": "#FB923C",
        "text": "#F9FAFB",
        "text_muted": "#A7B0C0",
        "divider": "#3F495C",
        "progress_bg": "#272E3A",
        "glass_alpha": 244,
        "font_scale": 1.0,
    },
}


def hex_rgba(hex_color, alpha=255):
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return f"rgba(10, 27, 110, {alpha})"
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


def load_skin():
    skin = copy.deepcopy(PRESETS["Sky Stream OS 2.0"])
    try:
        with open(SKIN_FILE, encoding="utf-8") as f:
            data = json.load(f)
        preset_name = data.get("name")
        if preset_name in PRESETS:
            skin = copy.deepcopy(PRESETS[preset_name])
        for k, v in data.items():
            if k in skin:
                skin[k] = v
    except (OSError, ValueError):
        pass
    return skin


def save_skin(skin):
    os.makedirs(os.path.dirname(SKIN_FILE), exist_ok=True)
    tmp = SKIN_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(skin, f, indent=2)
    os.replace(tmp, SKIN_FILE)


def build_qss(skin):
    s = skin
    fs = float(s.get("font_scale", 1.0))
    f_base = max(11, int(round(14 * fs)))
    f_sm = max(10, int(round(12 * fs)))
    f_lg = max(15, int(round(18 * fs)))
    f_xl = max(22, int(round(27 * fs)))

    focus_fill = s["focus_fill"]
    accent = s["accent"]
    accent_bright = s["accent_bright"]
    text = s["text"]
    muted = s["text_muted"]
    divider = hex_rgba(s["divider"], 135)

    return f"""
    QWidget {{
        color: {text};
        font-family: "Noto Sans", "Inter", "Segoe UI", sans-serif;
        font-size: {f_base}px;
    }}
    QLabel#Wordmark {{
        font-size: {f_xl - 2}px;
        font-weight: 700;
        color: {text};
        letter-spacing: -0.4px;
    }}
    QLabel#ClockLabel {{
        font-size: {f_lg - 1}px;
        font-weight: 300;
        color: {muted};
    }}
    QLabel#TitleLabel {{
        font-size: {f_xl}px;
        font-weight: 300;
        color: {text};
    }}
    QLabel#SectionLabel {{
        font-size: {f_lg}px;
        font-weight: 600;
        color: {text};
    }}
    QLabel#MutedLabel {{
        font-size: {f_sm}px;
        color: {muted};
    }}
    QLabel#MetaPill {{
        background-color: {text};
        color: {focus_fill};
        border-radius: 3px;
        padding: 1px 6px;
        font-size: {max(9, f_sm - 2)}px;
        font-weight: 800;
    }}
    QLabel#LivePill {{
        background-color: #E11D48;
        color: #FFFFFF;
        border-radius: 3px;
        padding: 1px 7px;
        font-size: {max(9, f_sm - 2)}px;
        font-weight: 800;
    }}
    QLabel#OutlinePill {{
        background-color: transparent;
        border: 1px solid {hex_rgba(text, 190)};
        color: {text};
        border-radius: 3px;
        padding: 1px 6px;
        font-size: {max(9, f_sm - 2)}px;
        font-weight: 700;
    }}
    QFrame#MiniTvFrame {{
        background-color: #000000;
        border: 2px solid {hex_rgba(accent_bright, 175)};
        border-radius: 8px;
    }}
    QFrame#FormPanel {{
        background-color: rgba(255, 255, 255, 18);
        border: 1px solid rgba(255, 255, 255, 34);
        border-radius: 12px;
    }}
    QLineEdit, QComboBox {{
        background-color: rgba(8, 16, 68, 200);
        border: 1px solid rgba(255, 255, 255, 45);
        border-radius: 8px;
        padding: 8px 12px;
        color: {text};
        selection-background-color: {accent};
    }}
    QLineEdit:focus, QComboBox:focus {{
        border: 1px solid {accent_bright};
    }}
    QPushButton {{
        background-color: rgba(255, 255, 255, 26);
        border: 1px solid rgba(255, 255, 255, 48);
        border-radius: 16px;
        padding: 8px 16px;
        color: {text};
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: rgba(255, 255, 255, 48);
        border-color: {text};
    }}
    QPushButton#PrimaryBtn {{
        background-color: rgba(255, 255, 255, 42);
        border: 1.5px solid {text};
        border-radius: 18px;
        color: #ffffff;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {accent};
        color: #030830;
        border-color: {accent_bright};
    }}
    QListWidget {{
        background-color: rgba(8, 16, 68, 160);
        border: 1px solid {divider};
        border-radius: 8px;
        outline: none;
    }}
    QListWidget::item {{
        padding: 10px 14px;
        color: {muted};
    }}
    QListWidget::item:selected {{
        background-color: {focus_fill};
        color: #ffffff;
        font-weight: 600;
    }}
    QCheckBox {{
        spacing: 8px;
        color: {text};
    }}
    QProgressBar {{
        background-color: {s["progress_bg"]};
        border: none;
        border-radius: 2px;
        height: 4px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background-color: {accent_bright};
        border-radius: 2px;
    }}
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QAbstractScrollArea::corner {{
        background: transparent;
    }}
    QScrollBar:vertical, QScrollBar:horizontal {{
        background: transparent;
        border: none;
        width: 6px;
        height: 6px;
        margin: 0px;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
    }}
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
        background: {hex_rgba(accent_bright, 100)};
        border-radius: 3px;
        min-height: 24px;
        min-width: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        height: 0px;
        width: 0px;
        background: none;
    }}
    """
