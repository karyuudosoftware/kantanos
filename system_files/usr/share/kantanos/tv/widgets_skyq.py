"""Custom-painted, animated Sky Stream OS 2.0 & Sky Q UI widgets for KantanIPTV."""
import time

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

import guide
import logos

SKY_FONT = "Noto Sans"


def sky_font(size_pt, weight=QFont.Weight.Normal):
    f = QFont(SKY_FONT)
    f.setPointSizeF(float(size_pt))
    f.setWeight(weight)
    return f


class KantanLogoWidget(QWidget):
    """KantanIPTV brand mark combining the KantanOS Inter Bold+ExtraLight wordmark with WakaruTV's TV-antennae & gold-accent badge."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(196, 44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, ev):
        self.clicked.emit()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        # --- Left Icon: WakaruTV-inspired TV squircle with rabbit-ear antennae + KantanOS cyan-indigo glass gradient ---
        ix, iy, iw, ih = 2.0, 8.0, 36.0, 32.0

        # Diagonal rabbit-ear TV antennae (WakaruTV signature!)
        ant_pen = QPen(QColor("#7B7DFF"), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(ant_pen)
        p.drawLine(QPointF(ix + 13.0, iy + 2.0), QPointF(ix + 8.5, iy - 5.5))
        p.drawLine(QPointF(ix + 23.0, iy + 2.0), QPointF(ix + 27.5, iy - 5.5))

        # Rounded TV squircle body
        body_rect = QRectF(ix, iy, iw, ih)
        body_path = QPainterPath()
        body_path.addRoundedRect(body_rect, 9.5, 9.5)
        grad = QLinearGradient(ix, iy, ix + iw, iy + ih)
        grad.setColorAt(0.0, QColor("#67E8FF"))
        grad.setColorAt(0.45, QColor("#4A7CFF"))
        grad.setColorAt(1.0, QColor("#5850D6"))
        p.fillPath(body_path, grad)

        # Subtle KantanOS curved glass shine across upper-left
        p.save()
        p.setClipPath(body_path)
        shine = QLinearGradient(ix, iy, ix, iy + ih * 0.52)
        shine.setColorAt(0.0, QColor(255, 255, 255, 110))
        shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(shine)
        p.drawEllipse(QRectF(ix - 6, iy - 12, iw + 12, ih * 0.85))
        p.restore()

        # Subtle glass rim
        p.setPen(QPen(QColor(255, 255, 255, 120), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(body_rect, 9.5, 9.5)

        # White inner TV screen bubble (echoing WakaruTV's white bubble + KantanOS kanji)
        scr = QRectF(ix + 4.5, iy + 5.0, 21.0, 16.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(scr, 4.5, 4.5)
        kf = QFont("Noto Sans CJK JP")
        kf.setPointSizeF(9.5)
        kf.setWeight(QFont.Weight.Bold)
        p.setFont(kf)
        p.setPen(QColor("#1E295E"))
        p.drawText(scr, Qt.AlignmentFlag.AlignCenter, "簡")

        # Overlapping warm golden-yellow rounded play/TV badge at bottom-right (WakaruTV signature!)
        gold = QRectF(ix + 18.5, iy + 14.5, 16.0, 14.0)
        p.setPen(QPen(QColor("#3C46C6"), 1.6))
        p.setBrush(QColor("#FFD233"))
        p.drawRoundedRect(gold, 4.5, 4.5)
        # Crisp dark-navy play triangle inside gold badge
        tri = QPolygonF([
            QPointF(gold.center().x() - 2.3, gold.center().y() - 3.3),
            QPointF(gold.center().x() + 3.6, gold.center().y()),
            QPointF(gold.center().x() - 2.3, gold.center().y() + 3.3),
        ])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1E295E"))
        p.drawPolygon(tri)

        # --- Right Wordmark: Kantan (Inter Bold 700) + IPTV (Inter ExtraLight 200, matching KantanOS!) ---
        tx = ix + iw + 8.0
        ty = 4.0
        th = 38.0

        f_bold = QFont("Inter")
        f_bold.setPointSizeF(17.5)
        f_bold.setWeight(QFont.Weight.Bold)
        f_bold.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 97.0)
        p.setFont(f_bold)
        k_w = p.fontMetrics().horizontalAdvance("Kantan")
        p.setPen(QColor("#F7FAFF"))
        p.drawText(QRectF(tx, ty, k_w + 4, th), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Kantan")

        f_thin = QFont("Inter")
        f_thin.setPointSizeF(17.5)
        f_thin.setWeight(QFont.Weight.ExtraLight)
        f_thin.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 98.0)
        p.setFont(f_thin)
        # Soft luminous glow behind IPTV
        p.setPen(QColor(110, 232, 255, 70))
        p.drawText(QRectF(tx + k_w + 1.5, ty + 0.5, 90, th), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "IPTV")
        p.setPen(QColor("#DCEBFF"))
        p.drawText(QRectF(tx + k_w + 1.0, ty, 90, th), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "IPTV")


def fmt_12h(ts):
    t = time.localtime(ts)
    hr = t.tm_hour % 12 or 12
    ampm = "am" if t.tm_hour < 12 else "pm"
    return f"{hr}.{t.tm_min:02d}{ampm}"


def fmt_day_time(ts):
    t = time.localtime(ts)
    return f"{time.strftime('%A', t)}, {fmt_12h(ts)}"


def get_now_next(db, key):
    if not db:
        return None, None
    rows = guide.now_next(db, key)
    now_p = rows[0] if len(rows) >= 1 else None
    nxt_p = rows[1] if len(rows) >= 2 else None
    return now_p, nxt_p


def draw_prism_focus_outline(p, rect, skin, radius=8, width=2.2):
    """Sky Stream OS 2.0 iridescent cyan-white-magenta glass focus ring."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(rect.topLeft(), rect.bottomRight())
    g.setColorAt(0.0, QColor(skin.get("prism_a", "#38E8FF")))
    g.setColorAt(0.48, QColor("#FFFFFF"))
    g.setColorAt(1.0, QColor(skin.get("prism_b", "#E879F9")))
    p.setPen(QPen(g, width))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect, radius, radius)
    p.restore()


def draw_skyq_focus_bar(p, rect, skin, radius=6, fill=True, active=True):
    """Frosted focus highlight with luminous top/bottom cyan-white specular glow."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()

    if fill:
        fc = QColor(255, 255, 255, 34 if active else 18)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        p.fillPath(path, fc)

    if active:
        draw_prism_focus_outline(p, rect, skin, radius=radius, width=1.8)
    else:
        p.setPen(QPen(QColor(255, 255, 255, 55), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, radius, radius)
    p.restore()


class SkyCanvas(QWidget):
    """Deep midnight-indigo Sky Stream OS 2.0 / Sky Q canvas with subtle light rays & glow."""

    def __init__(self, skin, parent=None):
        super().__init__(parent)
        self.skin = skin
        self._fade = 1.0

    def set_fade(self, val):
        self._fade = max(0.0, min(1.0, float(val)))
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        w, h = self.width(), self.height()
        alpha = int(s.get("glass_alpha", 240) * self._fade)

        grad = QLinearGradient(0, h, w, 0)
        c_bot = QColor(s["bg_bottom"])
        c_bot.setAlpha(alpha)
        c_left = QColor(s["bg_left"])
        c_left.setAlpha(alpha)
        c_right = QColor(s["bg_right"])
        c_right.setAlpha(alpha)
        grad.setColorAt(0.0, c_bot)
        grad.setColorAt(0.45, c_left)
        grad.setColorAt(1.0, c_right)
        p.fillRect(0, 0, w, h, grad)

        if self._fade > 0.05:
            p.setPen(Qt.PenStyle.NoPen)
            shard = QPolygonF([
                QPointF(w * 0.56, 0),
                QPointF(w * 0.86, 0),
                QPointF(w * 0.62, h * 0.62),
                QPointF(w * 0.36, h * 0.62),
            ])
            p.setBrush(QColor(255, 255, 255, int(10 * self._fade)))
            p.drawPolygon(shard)

            orb = QRadialGradient(w * 0.80, h * 0.16, 220)
            orb.setColorAt(0.0, QColor(90, 210, 255, int(24 * self._fade)))
            orb.setColorAt(1.0, QColor(90, 210, 255, 0))
            p.setBrush(orb)
            p.drawEllipse(QPointF(w * 0.80, h * 0.16), 220, 220)


class TopNavPillBar(QWidget):
    """Exact Sky Stream OS 2.0 floating frosted-glass horizontal top navigation pill bar.

    - Frosted glass outer capsule containing tabs
    - Gliding brighter frosted inner pill with crisp light-white outline & animated word growth
    - Left/Right moves across tabs; Down drops smoothly into the page content below!
    """

    currentChanged = Signal(int)
    enterDown = Signal(int)

    def __init__(self, items, skin, compact=False, parent=None):
        super().__init__(parent)
        self.items = list(items)
        self.skin = skin
        self.compact = compact
        self.current_idx = 0
        self.hover_idx = -1
        self._pill_x = 6.0
        self._pill_w = 80.0
        self._rects = []
        self.setFixedHeight(44 if not compact else 36)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._x_anim = QVariantAnimation(self)
        self._x_anim.setDuration(175)
        self._x_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._x_anim.valueChanged.connect(self._on_x)

        self._w_anim = QVariantAnimation(self)
        self._w_anim.setDuration(175)
        self._w_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._w_anim.valueChanged.connect(self._on_w)
        self._recompute_layout()

    def _on_x(self, v):
        self._pill_x = float(v)
        self.update()

    def _on_w(self, v):
        self._pill_w = float(v)
        self.update()

    def set_items(self, items, select=0):
        self.items = list(items)
        self._recompute_layout()
        self.set_current(max(0, min(select, len(self.items) - 1)), animate=False, emit=False)

    def _recompute_layout(self):
        self._rects = []
        f = sky_font(10.5 if self.compact else 11.5, QFont.Weight.Medium)
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(f)
        pad_x = 12 if self.compact else 13
        x = 5
        h = self.height() - 8
        for label in self.items:
            tw = fm.horizontalAdvance(label) + pad_x * 2
            self._rects.append(QRectF(x, 4, tw, h))
            x += tw + 2
        total_w = max(120, int(x + 4))
        self.setMinimumWidth(total_w)
        self.setMaximumWidth(total_w)
        if self._rects and 0 <= self.current_idx < len(self._rects):
            r = self._rects[self.current_idx]
            self._pill_x = r.x()
            self._pill_w = r.width()

    def set_current(self, idx, animate=True, emit=True):
        if not self.items:
            return
        idx = max(0, min(len(self.items) - 1, idx))
        changed = idx != self.current_idx
        self.current_idx = idx
        if self._rects:
            r = self._rects[idx]
            if animate:
                self._x_anim.stop()
                self._x_anim.setStartValue(self._pill_x)
                self._x_anim.setEndValue(r.x())
                self._x_anim.start()
                self._w_anim.stop()
                self._w_anim.setStartValue(self._pill_w)
                self._w_anim.setEndValue(r.width())
                self._w_anim.start()
            else:
                self._pill_x = r.x()
                self._pill_w = r.width()
        self.update()
        if emit and changed:
            self.currentChanged.emit(idx)

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        self.update()

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self.update()

    def mouseMoveEvent(self, ev):
        pt = ev.position()
        hit = -1
        for i, r in enumerate(self._rects):
            if r.contains(pt):
                hit = i
                break
        if hit != self.hover_idx:
            self.hover_idx = hit
            self.update()

    def leaveEvent(self, ev):
        self.hover_idx = -1
        self.update()

    def mousePressEvent(self, ev):
        self.setFocus()
        pt = ev.position()
        for i, r in enumerate(self._rects):
            if r.contains(pt):
                self.set_current(i, animate=True, emit=True)
                return

    def keyPressEvent(self, ev):
        k = ev.key()
        if k == Qt.Key.Key_Left:
            self.set_current(self.current_idx - 1)
        elif k == Qt.Key.Key_Right:
            self.set_current(self.current_idx + 1)
        elif k in (Qt.Key.Key_Down, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.enterDown.emit(self.current_idx)
        else:
            super().keyPressEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        rad = h / 2.0

        # Outer frosted glass capsule
        p.setPen(QPen(QColor(255, 255, 255, 38), 1.0))
        p.setBrush(QColor(255, 255, 255, 24))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), rad, rad)

        # Hover subtle highlight
        if 0 <= self.hover_idx < len(self._rects) and self.hover_idx != self.current_idx:
            hr = self._rects[self.hover_idx]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 22))
            p.drawRoundedRect(hr, hr.height() / 2.0, hr.height() / 2.0)

        # Gliding active inner frosted pill with bright white/prism outline
        if self._rects:
            pr = QRectF(self._pill_x, 4, self._pill_w, h - 8)
            has_f = self.hasFocus()
            p.setBrush(QColor(255, 255, 255, 58 if has_f else 36))
            p.setPen(QPen(QColor(255, 255, 255, 235 if has_f else 130), 1.5 if has_f else 1.0))
            p.drawRoundedRect(pr, pr.height() / 2.0, pr.height() / 2.0)

        # Labels
        for i, (label, r) in enumerate(zip(self.items, self._rects)):
            is_sel = i == self.current_idx
            base_pt = 10.2 if self.compact else 11.2
            p.setFont(sky_font(base_pt + (0.9 if is_sel else 0.0), QFont.Weight.DemiBold if is_sel else QFont.Weight.Light))
            p.setPen(QColor("#ffffff" if is_sel else self.skin["text_muted"]))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)


class SkyHeroBanner(QWidget):
    """Sky Stream OS 2.0 full-bleed cinematic Hero Banner with channel logo, show artwork, Watch now pill & carousel dots."""

    watch_clicked = Signal()

    def __init__(self, skin, parent=None):
        super().__init__(parent)
        self.skin = skin
        self.eyebrow = "KantanIPTV LIVE"
        self.subtitle = ""
        self.headline = "Welcome to KantanIPTV"
        self.desc = "Live TV, Electronic Programme Guide, VOD Movies & Box Sets, and Streaming Apps."
        self.badges = ["HD"]
        self.accent_col = None
        self.pixmap = None
        self.logo_hit = None
        self.cta_text = "Watch now"
        self.dot_index = 0
        self.dot_count = 5
        self.setMinimumHeight(255)
        self.setMaximumHeight(290)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_hero(self, eyebrow, subtitle, headline, desc, badges=None, accent_col=None, pixmap=None, logo_hit=None, cta="Watch now", dot_idx=0):
        self.eyebrow = eyebrow
        self.subtitle = subtitle
        self.headline = headline
        self.desc = desc
        self.badges = badges or []
        self.accent_col = accent_col
        self.pixmap = pixmap
        self.logo_hit = logo_hit
        self.cta_text = cta
        self.dot_index = dot_idx % max(1, self.dot_count)
        self.update()

    def mousePressEvent(self, ev):
        self.watch_clicked.emit()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        w, h = self.width(), self.height()

        # Right-side full-bleed 1080p TV Show artwork / Movie poster / Brand glow
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        art_rect = QRectF(w * 0.32, 0, w * 0.68, h)
        if self.pixmap and not self.pixmap.isNull():
            p.save()
            dpr = max(1.0, float(self.devicePixelRatioF()))
            tw, th = int(art_rect.width() * dpr), int(art_rect.height() * dpr)
            scaled = self.pixmap.scaled(
                tw,
                th,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            scaled.setDevicePixelRatio(dpr)
            sx = (scaled.width() - tw) // 2
            sy = (scaled.height() - th) // 2
            p.setOpacity(0.92)
            p.drawPixmap(art_rect, scaled, QRectF(sx, sy, tw, th))
            p.restore()
        else:
            ac = QColor(self.accent_col or s["accent_bright"])
            rg = QRadialGradient(w * 0.76, h * 0.44, w * 0.45)
            rg.setColorAt(0.0, QColor(ac.red(), ac.green(), ac.blue(), 145))
            rg.setColorAt(0.55, QColor(ac.red(), ac.green(), ac.blue(), 45))
            rg.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(art_rect, rg)

        # Smooth feathered indigo gradient blending artwork into the Sky Stream OS 2.0 canvas
        base_c = QColor(s["bg_left"])
        feather = QLinearGradient(w * 0.28, 0, w * 0.68, 0)
        feather.setColorAt(0.0, QColor(base_c.red(), base_c.green(), base_c.blue(), 235))
        feather.setColorAt(0.45, QColor(base_c.red(), base_c.green(), base_c.blue(), 135))
        feather.setColorAt(1.0, QColor(base_c.red(), base_c.green(), base_c.blue(), 0))
        p.fillRect(QRectF(0, 0, w, h), feather)

        bot_fade = QLinearGradient(0, h * 0.68, 0, h)
        bot_fade.setColorAt(0.0, QColor(base_c.red(), base_c.green(), base_c.blue(), 0))
        bot_fade.setColorAt(1.0, QColor(base_c.red(), base_c.green(), base_c.blue(), 220))
        p.fillRect(QRectF(0, h * 0.68, w, h * 0.32), bot_fade)

        # Left metadata stack: Large Channel Logo -> Subtitle -> Big Title -> Synopsis -> Watch now Pill
        x0 = 16
        y = 12
        if self.logo_hit:
            logos.draw(p, QRect(x0, y, 156, 54), self.logo_hit, radius=7)
            bx = x0 + 168
            badge_y = y + 18
            y += 62
        else:
            p.setFont(sky_font(10.5, QFont.Weight.Bold))
            bw = max(108, p.fontMetrics().horizontalAdvance(self.eyebrow) + 26)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(self.accent_col or s["focus_fill"]))
            p.drawRoundedRect(QRectF(x0, y + 6, bw, 28), 5, 5)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(x0, y + 6, bw, 28), Qt.AlignmentFlag.AlignCenter, self.eyebrow)
            bx = x0 + bw + 12
            badge_y = y + 11
            y += 42

        p.setFont(sky_font(9.0, QFont.Weight.Bold))
        for b in self.badges[:4]:
            pw = p.fontMetrics().horizontalAdvance(b) + 14
            p.setPen(Qt.PenStyle.NoPen)
            if b == "LIVE":
                p.setBrush(QColor("#E11D48"))
                p.drawRoundedRect(QRectF(bx, badge_y, pw, 20), 4, 4)
                p.setPen(QColor("#ffffff"))
            else:
                p.setBrush(QColor("#ffffff"))
                p.drawRoundedRect(QRectF(bx, badge_y, pw, 20), 4, 4)
                p.setPen(QColor(s["focus_fill"]))
            p.drawText(QRectF(bx, badge_y, pw, 20), Qt.AlignmentFlag.AlignCenter, b)
            bx += pw + 7

        if self.subtitle:
            p.setFont(sky_font(10.5, QFont.Weight.Light))
            p.setPen(QColor(s["text_muted"]))
            p.drawText(QRect(x0, y, int(w * 0.54), 20), Qt.AlignmentFlag.AlignVCenter, self.subtitle)
            y += 22

        p.setFont(sky_font(25.0, QFont.Weight.DemiBold))
        p.setPen(QColor("#ffffff"))
        p.drawText(QRect(x0, y, int(w * 0.56), 56), Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, self.headline)
        y += 52

        p.setFont(sky_font(10.2, QFont.Weight.Light))
        p.setPen(QColor(s["text_muted"]))
        p.drawText(QRect(x0, y, int(w * 0.54), max(22, h - y - 54)), Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, self.desc)

        # Frosted "Watch now" pill button
        if self.cta_text and h >= 210:
            cta = QRectF(x0, h - 46, 134, 34)
            p.setBrush(QColor(255, 255, 255, 42))
            p.setPen(QPen(QColor(255, 255, 255, 210), 1.4))
            p.drawRoundedRect(cta, 17, 17)
            p.setFont(sky_font(10.5, QFont.Weight.DemiBold))
            p.setPen(QColor("#ffffff"))
            p.drawText(cta, Qt.AlignmentFlag.AlignCenter, self.cta_text)

        # Bottom-center carousel pagination indicator
        if self.dot_count > 1 and h >= 210:
            dot_y = h - 14
            start_x = (w - (self.dot_count * 14)) / 2.0
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(self.dot_count):
                is_act = i == self.dot_index
                dw = 18 if is_act else 6
                p.setBrush(QColor(255, 255, 255, 240 if is_act else 90))
                p.drawRoundedRect(QRectF(start_x, dot_y, dw, 5), 2.5, 2.5)
                start_x += dw + 7


class SkyLandscapeCard(QWidget):
    """Sky Stream OS 2.0 16:9 Card: full-bleed TV Show artwork + Channel Logo stacked directly above title + cyan progress bar!"""

    hovered = Signal(object)
    activated = Signal(object)

    def __init__(self, payload, title, subtitle, badge_right, progress, skin, logo_hit=None, show_pix=None, tint=None, is_currently_playing=False, parent=None):
        super().__init__(parent)
        self.payload = payload
        self.title = title
        self.subtitle = subtitle
        self.badge_right = badge_right
        self.progress = progress
        self.skin = skin
        self.logo_hit = logo_hit
        self.show_pix = show_pix
        self.tint = tint
        self.is_currently_playing = is_currently_playing
        self.is_hovered = False
        self.is_focused = False
        self._scale = 1.0
        self.setFixedSize(262, 154)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(145)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_scale)

    def _on_scale(self, v):
        self._scale = float(v)
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def set_card_focused(self, focused):
        if self.is_focused == focused:
            return
        self.is_focused = focused
        self._go(1.07 if (self.is_focused or self.is_hovered) else 1.0)
        if focused:
            self.hovered.emit(self.payload)

    def enterEvent(self, ev):
        self.is_hovered = True
        self._go(1.07)
        self.hovered.emit(self.payload)

    def leaveEvent(self, ev):
        self.is_hovered = False
        self._go(1.07 if self.is_focused else 1.0)

    def mousePressEvent(self, ev):
        self.hovered.emit(self.payload)

    def mouseDoubleClickEvent(self, ev):
        self.activated.emit(self.payload)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        w, h = self.width(), self.height()

        pad = 9
        cw = (w - 2 * pad) * self._scale
        ch = (h - 2 * pad) * self._scale
        cx = (w - cw) / 2.0
        cy = (h - ch) / 2.0
        rect = QRectF(cx, cy, cw, ch)

        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        p.setClipPath(path)

        # 1) Full-bleed TV Show artwork / poster (HiDPI smooth) or rich Sky gradient
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.is_currently_playing:
            p.fillPath(path, QColor(0, 0, 0, 120))
        elif self.show_pix and not self.show_pix.isNull():
            dpr = max(1.0, float(self.devicePixelRatioF()))
            tw, th = int(cw * dpr), int(ch * dpr)
            scaled = self.show_pix.scaled(
                tw, th, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
            scaled.setDevicePixelRatio(dpr)
            sx = (scaled.width() - tw) // 2
            sy = (scaled.height() - th) // 2
            p.drawPixmap(rect, scaled, QRectF(sx, sy, tw, th))
        else:
            g = QLinearGradient(cx, cy, cx + cw, cy + ch)
            g.setColorAt(0.0, QColor(self.tint or s["focus_channel"]))
            g.setColorAt(1.0, QColor(s["focus_fill"]))
            p.fillPath(path, g)
            # Large crisp channel emblem when no show artwork is available
            if self.logo_hit:
                logos.draw(p, QRect(int(cx + 26), int(cy + 10), int(cw - 52), int(ch * 0.52)), self.logo_hit, radius=7)

        # Top-right channel number or LIVE/VOD bug
        if self.badge_right:
            p.setFont(sky_font(8.0, QFont.Weight.Bold))
            bw = max(32, p.fontMetrics().horizontalAdvance(self.badge_right) + 12)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(5, 12, 42, 185))
            p.drawRoundedRect(QRectF(cx + cw - bw - 8, cy + 8, bw, 19), 4, 4)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(cx + cw - bw - 8, cy + 8, bw, 19), Qt.AlignmentFlag.AlignCenter, self.badge_right)

        # Bottom dark scrim
        scrim = QLinearGradient(0, cy + ch * 0.34, 0, cy + ch)
        scrim.setColorAt(0.0, QColor(3, 8, 32, 0))
        scrim.setColorAt(0.50, QColor(3, 8, 32, 180))
        scrim.setColorAt(1.0, QColor(3, 8, 32, 242))
        p.fillRect(QRectF(cx, cy + ch * 0.34, cw, ch * 0.66), scrim)

        # 2) Larger Channel Logo badge stacked directly above Show Title (exact Sky Stream OS 2.0 pairing!)
        if self.logo_hit and self.show_pix and not self.show_pix.isNull():
            logos.draw(p, QRect(int(cx + 10), int(cy + ch - 84), 104, 38), self.logo_hit, radius=5)

        active = self.is_hovered or self.is_focused
        p.setFont(sky_font(10.5 if active else 9.8, QFont.Weight.DemiBold))
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(cx + 10, cy + ch - 43, cw - 20, 19), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.title)

        p.setFont(sky_font(8.2, QFont.Weight.Light))
        p.setPen(QColor(s["text_muted"]))
        p.drawText(QRectF(cx + 10, cy + ch - 24, cw - 20, 15), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.subtitle)

        # Cyan/teal bottom progress bar
        if self.progress is not None:
            p.fillRect(QRectF(cx, cy + ch - 4, cw, 4), QColor(255, 255, 255, 45))
            p.fillRect(QRectF(cx, cy + ch - 4, cw * max(0.0, min(1.0, self.progress)), 4), QColor(s["accent_bright"]))

        p.setClipping(False)
        if active:
            draw_prism_focus_outline(p, rect, s, radius=8, width=2.2)


class SkyCategoryTile(QWidget):
    """Exact Sky Stream OS 2.0 shortcut tile with a 2px colored top accent strip."""

    hovered = Signal(object)
    activated = Signal(object)

    def __init__(self, payload, label, strip_color, skin, parent=None):
        super().__init__(parent)
        self.payload = payload
        self.label = label
        self.strip_color = strip_color
        self.skin = skin
        self.is_hovered = False
        self.is_focused = False
        self._scale = 1.0
        self.setFixedSize(176, 76)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(130)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_scale)

    def _on_scale(self, v):
        self._scale = float(v)
        self.update()

    def _go(self, t):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(t)
        self._anim.start()

    def set_card_focused(self, focused):
        if self.is_focused == focused:
            return
        self.is_focused = focused
        self._go(1.06 if (self.is_focused or self.is_hovered) else 1.0)
        if focused:
            self.hovered.emit(self.payload)

    def enterEvent(self, ev):
        self.is_hovered = True
        self._go(1.06)
        self.hovered.emit(self.payload)

    def leaveEvent(self, ev):
        self.is_hovered = False
        self._go(1.06 if self.is_focused else 1.0)

    def mousePressEvent(self, ev):
        self.activated.emit(self.payload)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        w, h = self.width(), self.height()
        pad = 6
        cw = (w - 2 * pad) * self._scale
        ch = (h - 2 * pad) * self._scale
        cx = (w - cw) / 2.0
        cy = (h - ch) / 2.0
        rect = QRectF(cx, cy, cw, ch)

        path = QPainterPath()
        path.addRoundedRect(rect, 6, 6)
        p.setClipPath(path)

        active = self.is_hovered or self.is_focused
        p.fillPath(path, QColor(255, 255, 255, 34 if active else 18))
        # Signature 2.5px colored top strip
        p.fillRect(QRectF(cx, cy, cw, 3), QColor(self.strip_color))

        p.setFont(sky_font(11.5 if active else 10.8, QFont.Weight.DemiBold if active else QFont.Weight.Normal))
        p.setPen(QColor("#ffffff"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.label)

        p.setClipping(False)
        if active:
            draw_prism_focus_outline(p, rect, s, radius=6, width=2.0)


class SkyPosterCard(QWidget):
    """Exact Sky Stream OS 2.0 2:3 vertical Movie Poster card (clean art, prism focus border)."""

    hovered = Signal(object)
    activated = Signal(object)

    def __init__(self, payload, title, subtitle, skin, poster_pix=None, parent=None):
        super().__init__(parent)
        self.payload = payload
        self.title = title
        self.subtitle = subtitle
        self.skin = skin
        self.poster_pix = poster_pix
        self.is_hovered = False
        self.is_focused = False
        self._scale = 1.0
        self.setFixedSize(164, 238)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(145)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_scale)

    def _on_scale(self, v):
        self._scale = float(v)
        self.update()

    def _go(self, t):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(t)
        self._anim.start()

    def set_card_focused(self, focused):
        if self.is_focused == focused:
            return
        self.is_focused = focused
        self._go(1.06 if (self.is_focused or self.is_hovered) else 1.0)
        if focused:
            self.hovered.emit(self.payload)

    def enterEvent(self, ev):
        self.is_hovered = True
        self._go(1.06)
        self.hovered.emit(self.payload)

    def leaveEvent(self, ev):
        self.is_hovered = False
        self._go(1.06 if self.is_focused else 1.0)

    def mousePressEvent(self, ev):
        self.hovered.emit(self.payload)

    def mouseDoubleClickEvent(self, ev):
        self.activated.emit(self.payload)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        w, h = self.width(), self.height()
        pad = 9
        cw = (w - 2 * pad) * self._scale
        ch = (h - 2 * pad) * self._scale
        cx = (w - cw) / 2.0
        cy = (h - ch) / 2.0
        rect = QRectF(cx, cy, cw, ch)

        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        p.setClipPath(path)

        if self.poster_pix and not self.poster_pix.isNull():
            scaled = self.poster_pix.scaled(
                int(cw), int(ch), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
            sx = (scaled.width() - int(cw)) // 2
            sy = (scaled.height() - int(ch)) // 2
            p.drawPixmap(int(cx), int(cy), scaled, sx, sy, int(cw), int(ch))
        else:
            g = QLinearGradient(cx, cy, cx + cw, cy + ch)
            g.setColorAt(0.0, QColor("#172554"))
            g.setColorAt(1.0, QColor("#090F33"))
            p.fillPath(path, g)
            p.setFont(sky_font(12.0, QFont.Weight.DemiBold))
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(cx + 12, cy + 20, cw - 24, ch - 60), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.title)
            p.setFont(sky_font(8.5, QFont.Weight.Light))
            p.setPen(QColor(s["text_muted"]))
            p.drawText(QRectF(cx + 12, cy + ch - 34, cw - 24, 20), Qt.AlignmentFlag.AlignCenter, self.subtitle)

        p.setClipping(False)
        if self.is_hovered or self.is_focused:
            draw_prism_focus_outline(p, rect, s, radius=8, width=2.4)


class SkyAppTile(QWidget):
    """Branded streaming App tile with animated zoom & iridescent prism glass focus border."""

    hovered = Signal(dict)
    activated = Signal(dict)

    def __init__(self, app_info, skin, parent=None):
        super().__init__(parent)
        self.app_info = app_info
        self.payload = ("app", app_info)
        self.skin = skin
        self.is_hovered = False
        self.is_focused = False
        self._scale = 1.0
        self.setFixedSize(156, 156)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_scale)

    def _on_scale(self, v):
        self._scale = float(v)
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def set_card_focused(self, focused):
        if self.is_focused == focused:
            return
        self.is_focused = focused
        self._go(1.08 if (self.is_focused or self.is_hovered) else 1.0)
        if focused:
            self.hovered.emit(self.app_info)

    def enterEvent(self, ev):
        self.is_hovered = True
        self._go(1.08)
        self.hovered.emit(self.app_info)

    def leaveEvent(self, ev):
        self.is_hovered = False
        self._go(1.08 if self.is_focused else 1.0)

    def mousePressEvent(self, ev):
        self.hovered.emit(self.app_info)

    def mouseDoubleClickEvent(self, ev):
        self.activated.emit(self.app_info)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a = self.app_info
        s = self.skin
        w, h = self.width(), self.height()

        pad = 10
        cw = (w - 2 * pad) * self._scale
        ch = (h - 2 * pad) * self._scale
        cx = (w - cw) / 2.0
        cy = (h - ch) / 2.0
        rect = QRectF(cx, cy, cw, ch)

        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        p.setClipPath(path)

        g = QLinearGradient(cx, cy, cx + cw, cy + ch)
        g.setColorAt(0.0, QColor(a["bg"]))
        g.setColorAt(1.0, QColor(a["bg2"]))
        p.fillPath(path, g)

        rg = QRadialGradient(cx + cw * 0.5, cy + ch * 0.45, cw * 0.65)
        ac = QColor(a["accent"])
        rg.setColorAt(0.0, QColor(ac.red(), ac.green(), ac.blue(), 85))
        rg.setColorAt(1.0, QColor(ac.red(), ac.green(), ac.blue(), 0))
        p.fillPath(path, rg)

        p.setFont(sky_font(14.0 if len(a["mark"]) <= 8 else 11.5, QFont.Weight.Bold))
        p.setPen(QColor(a["accent"] if a["id"] in ("netflix", "spotify", "pluto") else "#ffffff"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, a["mark"])

        p.setClipping(False)
        if self.is_hovered or self.is_focused:
            draw_prism_focus_outline(p, rect, s, radius=10, width=2.4)


class SkyHorizontalRow(QScrollArea):
    """Smooth-scrolling horizontal rail supporting variable card heights & Shift/horizontal wheel."""

    def __init__(self, height_px=164, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFixedHeight(height_px)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._h_anim = None

    def smooth_scroll_to(self, target_x):
        sb = self.horizontalScrollBar()
        target_x = max(sb.minimum(), min(sb.maximum(), int(target_x)))
        if self._h_anim:
            self._h_anim.stop()
        anim = QPropertyAnimation(sb, b"value", self)
        anim.setDuration(200)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(sb.value())
        anim.setEndValue(target_x)
        self._h_anim = anim
        anim.start()

    def ensure_card_visible(self, widget):
        if not widget:
            return
        sb = self.horizontalScrollBar()
        vw = self.viewport().width()
        x_left = widget.x()
        x_right = x_left + widget.width()
        cur = sb.value()
        margin = 44
        if x_right + margin > cur + vw:
            self.smooth_scroll_to(x_right + margin - vw)
        elif x_left - margin < cur:
            self.smooth_scroll_to(x_left - margin)

    def wheelEvent(self, ev):
        dx = ev.angleDelta().x()
        dy = ev.angleDelta().y()
        if dx != 0 or (ev.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            delta = dx if dx != 0 else dy
            sb = self.horizontalScrollBar()
            self.smooth_scroll_to(sb.value() - delta * 2)
            ev.accept()
        else:
            ev.ignore()


class SkyRailBrowser(QScrollArea):
    """Full D-pad / Controller + Mouse navigable container of horizontal Sky Stream OS 2.0 rails."""

    exitTop = Signal()
    itemActivated = Signal(object)
    favRequested = Signal(object)
    scrolled = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.box = QWidget()
        self.box_lay = QVBoxLayout(self.box)
        self.box_lay.setContentsMargins(0, 4, 8, 24)
        self.box_lay.setSpacing(14)
        self.setWidget(self.box)
        self.verticalScrollBar().valueChanged.connect(self.scrolled.emit)

        self.rails = []
        self.cur_rail = 0
        self.cur_col = 0
        self._v_anim = None

    def clear_rails(self):
        self.rails.clear()
        self.cur_rail = 0
        self.cur_col = 0
        while self.box_lay.count():
            item = self.box_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    sub = item.layout().takeAt(0)
                    if sub.widget():
                        sub.widget().deleteLater()

    def set_rails(self, rail_specs):
        """rail_specs: list of (title, [widgets...])"""
        self.clear_rails()
        for r_idx, (title, cards) in enumerate(rail_specs):
            if not cards:
                continue
            hdr_w = QWidget()
            h_lay = QHBoxLayout(hdr_w)
            h_lay.setContentsMargins(4, 0, 4, 0)
            lbl = QLabel(title)
            lbl.setObjectName("SectionLabel")
            btn_l = QPushButton("‹")
            btn_l.setFixedSize(30, 26)
            btn_l.setStyleSheet("padding: 0px; font-size: 16px; font-weight: 700;")
            btn_r = QPushButton("›")
            btn_r.setFixedSize(30, 26)
            btn_r.setStyleSheet("padding: 0px; font-size: 16px; font-weight: 700;")
            h_lay.addWidget(lbl)
            h_lay.addStretch(1)
            h_lay.addWidget(btn_l)
            h_lay.addWidget(btn_r)
            if title:
                self.box_lay.addWidget(hdr_w)

            card_h = max(c.height() for c in cards) + 12
            row_scroll = SkyHorizontalRow(height_px=card_h)
            rw = QWidget()
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(0, 2, 0, 2)
            rl.setSpacing(8)
            for c_idx, card in enumerate(cards):
                rl.addWidget(card)
                orig_press = card.mousePressEvent

                def _make_press(ri, ci, prev_fn):
                    def _press(ev):
                        self.setFocus()
                        self.focus_pos(ri, ci)
                        prev_fn(ev)
                    return _press

                card.mousePressEvent = _make_press(r_idx, c_idx, orig_press)
            rl.addStretch(1)
            row_scroll.setWidget(rw)
            btn_l.clicked.connect(lambda _=False, sc=row_scroll: sc.smooth_scroll_to(sc.horizontalScrollBar().value() - 540))
            btn_r.clicked.connect(lambda _=False, sc=row_scroll: sc.smooth_scroll_to(sc.horizontalScrollBar().value() + 540))
            self.box_lay.addWidget(row_scroll)
            self.rails.append({"scroll": row_scroll, "cards": list(cards), "header": hdr_w if title else row_scroll})

        self.box_lay.addStretch(1)

    def _clear_focus_visual(self):
        for r in self.rails:
            for c in r["cards"]:
                c.set_card_focused(False)

    def focus_pos(self, r_idx, c_idx):
        if not self.rails:
            return
        self._clear_focus_visual()
        self.cur_rail = max(0, min(len(self.rails) - 1, r_idx))
        cards = self.rails[self.cur_rail]["cards"]
        if not cards:
            return
        self.cur_col = max(0, min(len(cards) - 1, c_idx))
        card = cards[self.cur_col]
        card.set_card_focused(True)
        self.rails[self.cur_rail]["scroll"].ensure_card_visible(card)
        self._ensure_rail_visible(self.cur_rail)

    def _ensure_rail_visible(self, r_idx):
        hdr = self.rails[r_idx]["header"]
        sc = self.rails[r_idx]["scroll"]
        sb = self.verticalScrollBar()
        vh = self.viewport().height()
        y_top = hdr.y()
        y_bot = sc.y() + sc.height()
        cur = sb.value()
        target = cur
        if y_bot + 16 > cur + vh:
            target = y_bot + 16 - vh
        elif y_top - 12 < cur:
            target = y_top - 12
        if target != cur:
            if self._v_anim:
                self._v_anim.stop()
            anim = QPropertyAnimation(sb, b"value", self)
            anim.setDuration(200)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.setStartValue(cur)
            anim.setEndValue(max(sb.minimum(), min(sb.maximum(), int(target))))
            self._v_anim = anim
            anim.start()

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        if self.rails:
            self.focus_pos(self.cur_rail, self.cur_col)

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self._clear_focus_visual()

    def keyPressEvent(self, ev):
        k = ev.key()
        if not self.rails:
            if k == Qt.Key.Key_Up:
                self.exitTop.emit()
                return
            super().keyPressEvent(ev)
            return
        if k == Qt.Key.Key_Right:
            self.focus_pos(self.cur_rail, self.cur_col + 1)
        elif k == Qt.Key.Key_Left:
            self.focus_pos(self.cur_rail, self.cur_col - 1)
        elif k == Qt.Key.Key_Down:
            self.focus_pos(self.cur_rail + 1, self.cur_col)
        elif k == Qt.Key.Key_Up:
            if self.cur_rail == 0:
                self.exitTop.emit()
            else:
                self.focus_pos(self.cur_rail - 1, self.cur_col)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            card = self.rails[self.cur_rail]["cards"][self.cur_col]
            self.itemActivated.emit(card.payload)
        elif k == Qt.Key.Key_F:
            card = self.rails[self.cur_rail]["cards"][self.cur_col]
            self.favRequested.emit(card.payload)
        else:
            super().keyPressEvent(ev)


class SkyCardGrid(QScrollArea):
    """D-pad / Controller + Mouse navigable multi-column card grid."""

    exitTop = Signal()
    itemActivated = Signal(object)

    def __init__(self, cols=5, parent=None):
        super().__init__(parent)
        self.cols = cols
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.box = QWidget()
        self.grid = QGridLayout(self.box)
        self.grid.setSpacing(10)
        self.setWidget(self.box)
        self.cards = []
        self.cur_idx = 0

    def set_cards(self, cards, empty_text=""):
        self.cards = list(cards)
        self.cur_idx = 0
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if not self.cards:
            lbl = QLabel(empty_text)
            lbl.setObjectName("MutedLabel")
            lbl.setWordWrap(True)
            self.grid.addWidget(lbl, 0, 0)
            return
        for idx, card in enumerate(self.cards):
            self.grid.addWidget(card, idx // self.cols, idx % self.cols)
            orig_press = card.mousePressEvent

            def _make_press(i, prev_fn):
                def _press(ev):
                    self.setFocus()
                    self.focus_index(i)
                    prev_fn(ev)
                return _press

            card.mousePressEvent = _make_press(idx, orig_press)

    def focus_index(self, idx):
        if not self.cards:
            return
        for c in self.cards:
            c.set_card_focused(False)
        self.cur_idx = max(0, min(len(self.cards) - 1, idx))
        card = self.cards[self.cur_idx]
        card.set_card_focused(True)
        self.ensureWidgetVisible(card, 20, 30)

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        if self.cards:
            self.focus_index(self.cur_idx)

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        for c in self.cards:
            c.set_card_focused(False)

    def keyPressEvent(self, ev):
        k = ev.key()
        if not self.cards:
            if k == Qt.Key.Key_Up:
                self.exitTop.emit()
                return
            super().keyPressEvent(ev)
            return
        if k == Qt.Key.Key_Right:
            self.focus_index(self.cur_idx + 1)
        elif k == Qt.Key.Key_Left:
            self.focus_index(self.cur_idx - 1)
        elif k == Qt.Key.Key_Down:
            self.focus_index(self.cur_idx + self.cols)
        elif k == Qt.Key.Key_Up:
            if self.cur_idx < self.cols:
                self.exitTop.emit()
            else:
                self.focus_index(self.cur_idx - self.cols)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.itemActivated.emit(self.cards[self.cur_idx].payload)
        else:
            super().keyPressEvent(ev)


class CountryDropdown(QPushButton):
    """Dropdown selector with searchable checkboxes for picking IPTV countries."""

    selectionChanged = Signal(list)

    def __init__(self, parent=None):
        super().__init__("Countries: US  ▾", parent)
        self.countries = []
        self.selected = set()
        self.checkboxes = {}
        self.menu = QMenu(self)
        self.menu.setStyleSheet(
            "QMenu { background-color: #061057; border: 1px solid #3B59B6; padding: 8px; }"
        )
        self.clicked.connect(self._open_menu)
        self._build_popup()

    def _build_popup(self):
        self.popup_w = QWidget()
        self.popup_w.setFixedSize(360, 340)
        lay = QVBoxLayout(self.popup_w)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(8)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter countries (e.g. Canada, UK, US)...")
        self.search_box.textChanged.connect(self._filter_rows)
        lay.addWidget(self.search_box)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_w = QWidget()
        self.list_lay = QVBoxLayout(self.list_w)
        self.list_lay.setContentsMargins(4, 2, 4, 2)
        self.list_lay.setSpacing(4)
        self.scroll.setWidget(self.list_w)
        lay.addWidget(self.scroll, 1)

        btn_row = QHBoxLayout()
        done_btn = QPushButton("Done")
        done_btn.setObjectName("PrimaryBtn")
        done_btn.clicked.connect(self.menu.close)
        btn_row.addStretch(1)
        btn_row.addWidget(done_btn)
        lay.addLayout(btn_row)

        act = QWidgetAction(self.menu)
        act.setDefaultWidget(self.popup_w)
        self.menu.addAction(act)

    def set_countries(self, country_items, selected_codes):
        self.countries = list(country_items)
        self.selected = {c.upper() for c in selected_codes}
        self.checkboxes.clear()
        while self.list_lay.count():
            it = self.list_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        ordered = sorted(
            self.countries,
            key=lambda x: (0 if x["code"].upper() in self.selected else 1, x["name"].lower()),
        )
        for c in ordered:
            code = c["code"].upper()
            flag = c.get("flag", "")
            guide_tag = "  • Guide" if c.get("guide") else ""
            cb = QCheckBox(f"{flag}  {c['name']} ({code}){guide_tag}")
            cb.setChecked(code in self.selected)
            cb.toggled.connect(lambda checked, cc=code: self._on_toggled(cc, checked))
            self.checkboxes[code] = (cb, f"{c['name']} {code}".lower())
            self.list_lay.addWidget(cb)
        self.list_lay.addStretch(1)
        self._update_label()

    def _on_toggled(self, code, checked):
        if checked:
            self.selected.add(code)
        else:
            self.selected.discard(code)
        self._update_label()
        self.selectionChanged.emit(self.selected_codes())

    def _filter_rows(self, text):
        q = text.strip().lower()
        for cb, hay in self.checkboxes.values():
            cb.setVisible(not q or q in hay)

    def _update_label(self):
        codes = self.selected_codes()
        if not codes:
            self.setText("Countries: None selected  ▾")
        elif len(codes) <= 4:
            self.setText(f"Countries: {', '.join(codes)}  ▾")
        else:
            self.setText(f"Countries: {', '.join(codes[:3])} +{len(codes) - 3} more  ▾")

    def selected_codes(self):
        return sorted(self.selected)

    def _open_menu(self):
        self.search_box.clear()
        self.menu.exec(self.mapToGlobal(self.rect().bottomLeft()))


class SkyGuideGrid(QWidget):
    """Exact Sky Stream OS 2.0 EPG Grid (Video 2 2:10-2:53):
    - Cyan underline beneath active time column
    - Dark frosted channel cells with channel logo + right-aligned 3-digit channel number
    - Full mouse-wheel scrolling + instant arrow navigation + Up from row 0 hops to top nav/filter bar!
    """

    tune_requested = Signal(dict)
    selection_changed = Signal(dict, object)
    fav_toggled = Signal(dict)
    record_requested = Signal(dict, object)
    exitTop = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.channels = []
        self.db = None
        self.favs = set()
        self.rec_slots = {}  # (ch_key, start_bucket) -> "recording" | "scheduled"
        self.skin = {}
        self.logo_store = None
        self.row_offset = 0
        self.selected_row = 0
        self.selected_prog_idx = 0
        self.t0 = int(time.time() // 1800 * 1800)
        self.span = 7200
        self.visible_rows = 7
        self.prog_cache = {}

    def set_data(self, channels, db, favs, skin, logo_store, current_key=None):
        self.channels = list(channels)
        self.db = db
        self.favs = favs
        self.skin = skin
        self.logo_store = logo_store
        self.selected_row = 0
        self.row_offset = 0
        self.selected_prog_idx = 0
        if current_key:
            for idx, ch in enumerate(self.channels):
                if ch["key"] == current_key:
                    self.selected_row = idx
                    self.row_offset = max(0, idx - 2)
                    break
        self._load_window()
        self._emit_selection()
        self.update()

    def _load_window(self):
        self.prog_cache.clear()
        if not self.db or not self.channels:
            return
        slice_ch = self.channels[self.row_offset : self.row_offset + self.visible_rows]
        keys = [c["key"] for c in slice_ch]
        if keys:
            self.prog_cache = guide.window(self.db, keys, self.t0, self.t0 + self.span)

    def _current_progs(self):
        if not self.channels or self.selected_row >= len(self.channels):
            return []
        return self.prog_cache.get(self.channels[self.selected_row]["key"], [])

    def _emit_selection(self):
        if not self.channels or self.selected_row >= len(self.channels):
            return
        ch = self.channels[self.selected_row]
        progs = self._current_progs()
        if progs:
            self.selected_prog_idx = max(0, min(len(progs) - 1, self.selected_prog_idx))
            pr = progs[self.selected_prog_idx]
        else:
            pr, _ = get_now_next(self.db, ch["key"])
        self.selection_changed.emit(ch, pr)

    def move_row(self, delta):
        if not self.channels:
            return
        if delta < 0 and self.selected_row == 0:
            self.exitTop.emit()
            return
        new_row = max(0, min(len(self.channels) - 1, self.selected_row + delta))
        if new_row == self.selected_row:
            return
        self.selected_row = new_row
        self.selected_prog_idx = 0
        if self.selected_row < self.row_offset:
            self.row_offset = self.selected_row
            self._load_window()
        elif self.selected_row >= self.row_offset + self.visible_rows:
            self.row_offset = self.selected_row - self.visible_rows + 1
            self._load_window()
        self._emit_selection()
        self.update()

    def scroll_rows(self, delta):
        if not self.channels:
            return
        max_off = max(0, len(self.channels) - self.visible_rows)
        new_off = max(0, min(max_off, self.row_offset + delta))
        if new_off != self.row_offset:
            self.row_offset = new_off
            self.selected_row = max(self.row_offset, min(self.row_offset + self.visible_rows - 1, self.selected_row))
            self._load_window()
            self._emit_selection()
            self.update()
        else:
            self.move_row(delta)

    def move_prog(self, delta):
        progs = self._current_progs()
        if progs and 0 <= self.selected_prog_idx + delta < len(progs):
            self.selected_prog_idx += delta
            self._emit_selection()
            self.update()
        else:
            self.t0 = max(int(time.time()) - 7200, self.t0 + (1800 if delta > 0 else -1800))
            self._load_window()
            progs2 = self._current_progs()
            self.selected_prog_idx = 0 if delta > 0 else max(0, len(progs2) - 1)
            self._emit_selection()
            self.update()

    def wheelEvent(self, ev):
        if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier or abs(ev.angleDelta().x()) > abs(ev.angleDelta().y()):
            dx = ev.angleDelta().x() or ev.angleDelta().y()
            self.move_prog(-1 if dx > 0 else 1)
        else:
            dy = ev.angleDelta().y()
            if dy != 0:
                self.scroll_rows(-2 if dy > 0 else 2)
        ev.accept()

    def keyPressEvent(self, ev):
        k = ev.key()
        if k == Qt.Key.Key_Up:
            self.move_row(-1)
        elif k == Qt.Key.Key_Down:
            self.move_row(1)
        elif k == Qt.Key.Key_PageUp:
            self.move_row(-self.visible_rows)
        elif k == Qt.Key.Key_PageDown:
            self.move_row(self.visible_rows)
        elif k == Qt.Key.Key_Left:
            self.move_prog(-1)
        elif k == Qt.Key.Key_Right:
            self.move_prog(1)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.channels:
                self.tune_requested.emit(self.channels[self.selected_row])
        elif k == Qt.Key.Key_F:
            if self.channels:
                self.fav_toggled.emit(self.channels[self.selected_row])
                self.update()
        elif k == Qt.Key.Key_R:
            if self.channels:
                ch = self.channels[self.selected_row]
                progs = self._current_progs()
                pr = progs[min(self.selected_prog_idx, len(progs) - 1)] if progs else None
                self.record_requested.emit(ch, pr)
                self.update()
        else:
            super().keyPressEvent(ev)

    def _hit_test(self, pos):
        header_h = 36
        y = pos.y()
        if y < header_h or not self.channels:
            return None, None
        row_h = max(46, (self.height() - header_h) // self.visible_rows)
        idx = self.row_offset + int((y - header_h) // row_h)
        if not (0 <= idx < len(self.channels)):
            return None, None
        left_w = min(290, max(220, int(self.width() * 0.24)))
        grid_w = max(100, self.width() - left_w)
        ch = self.channels[idx]
        p_idx = 0
        if pos.x() > left_w:
            progs = self.prog_cache.get(ch["key"], [])
            t_click = self.t0 + self.span * ((pos.x() - left_w) / grid_w)
            for j, pr in enumerate(progs):
                if pr["start"] <= t_click <= pr["stop"]:
                    p_idx = j
                    break
        return idx, p_idx

    def mousePressEvent(self, ev):
        idx, p_idx = self._hit_test(ev.position())
        if idx is not None:
            self.selected_row = idx
            self.selected_prog_idx = p_idx
            self._emit_selection()
            self.update()
            self.setFocus()

    def mouseDoubleClickEvent(self, ev):
        idx, _ = self._hit_test(ev.position())
        if idx is not None:
            self.selected_row = idx
            self.tune_requested.emit(self.channels[idx])

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        if not s:
            return
        w, h = self.width(), self.height()

        header_h = 36
        left_w = min(290, max(220, int(w * 0.24)))
        grid_w = max(100, w - left_w)
        row_h = max(46, (h - header_h) // self.visible_rows)

        # Time header with bright cyan underline on active slot (Video 2 2:10)
        p.setFont(sky_font(11.0, QFont.Weight.DemiBold))
        p.setPen(QColor("#ffffff"))
        p.drawText(QRect(14, 0, left_w - 20, header_h), Qt.AlignmentFlag.AlignVCenter, "Today")

        now = time.time()
        for step in range(4):
            t_mark = self.t0 + step * 1800
            x = left_w + int(grid_w * (step / 4.0))
            col_w = int(grid_w / 4.0)
            is_cur = t_mark <= now < t_mark + 1800
            p.setFont(sky_font(10.5, QFont.Weight.DemiBold if is_cur else QFont.Weight.Light))
            p.setPen(QColor("#ffffff" if is_cur else s["text_muted"]))
            p.drawText(QRect(x + 10, 0, col_w - 14, header_h - 3), Qt.AlignmentFlag.AlignVCenter, fmt_12h(t_mark))
            if is_cur:
                p.fillRect(QRectF(x + 6, header_h - 3, col_w - 12, 2.5), QColor(s["accent_bright"]))

        if not self.channels:
            p.setPen(QColor(s["text_muted"]))
            p.drawText(QRect(0, header_h, w, h - header_h), Qt.AlignmentFlag.AlignCenter, "No channels in this filter. Pick another country/service or add sources in Sources.")
            return

        for i in range(self.visible_rows):
            idx = self.row_offset + i
            if idx >= len(self.channels):
                break
            ch = self.channels[idx]
            y = header_h + i * row_h + 2
            ch_h = row_h - 6
            is_row_sel = idx == self.selected_row

            # Frosted rounded channel cell on left
            ch_rect = QRectF(4, y, left_w - 10, ch_h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 36 if is_row_sel else 16))
            p.drawRoundedRect(ch_rect, 6, 6)
            if is_row_sel:
                p.setPen(QPen(QColor(255, 255, 255, 175), 1.3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(ch_rect, 6, 6)

            hit = self.logo_store.get(ch.get("logo")) if self.logo_store else None
            nx_text = 14
            if hit:
                logos.draw(p, QRect(10, int(y + 3), 58, int(ch_h - 6)), hit, radius=4)
                nx_text = 74

            p.setFont(sky_font(11.0 if is_row_sel else 10.2, QFont.Weight.DemiBold if is_row_sel else QFont.Weight.Light))
            star = "★ " if ch["key"] in self.favs else ""
            p.setPen(QColor("#ffffff" if is_row_sel else s["text_muted"]))
            p.drawText(QRect(nx_text, int(y), left_w - nx_text - 54, int(ch_h)), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"{star}{ch['name']}")

            p.setPen(QColor("#ffffff" if is_row_sel else s["text_muted"]))
            p.drawText(QRect(left_w - 54, int(y), 40, int(ch_h)), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, str(ch.get("number", "")))

            # Translucent rounded programme blocks
            progs = self.prog_cache.get(ch["key"], [])
            if not progs:
                cell_rect = QRectF(left_w + 2, y, grid_w - 8, ch_h)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 24 if is_row_sel else 12))
                p.drawRoundedRect(cell_rect, 6, 6)
                if is_row_sel:
                    draw_prism_focus_outline(p, cell_rect, s, radius=6, width=1.8)
                p.setPen(QColor("#ffffff" if is_row_sel else s["text_muted"]))
                p.drawText(QRect(left_w + 14, int(y), grid_w - 24, int(ch_h)), Qt.AlignmentFlag.AlignVCenter, "No programme guide data")
            else:
                for j, pr in enumerate(progs):
                    st = max(self.t0, pr["start"])
                    en = min(self.t0 + self.span, pr["stop"])
                    if en <= st:
                        continue
                    px = left_w + int(grid_w * ((st - self.t0) / self.span)) + 3
                    pw = max(24, int(grid_w * ((en - st) / self.span)) - 6)
                    cell_rect = QRectF(px, y, pw, ch_h)
                    is_cell_sel = is_row_sel and j == min(self.selected_prog_idx, len(progs) - 1)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(255, 255, 255, 44 if is_cell_sel else 16))
                    p.drawRoundedRect(cell_rect, 6, 6)
                    if is_cell_sel:
                        draw_prism_focus_outline(p, cell_rect, s, radius=6, width=2.0)
                    p.setFont(sky_font(11.0 if is_cell_sel else 10.2, QFont.Weight.DemiBold if is_cell_sel else QFont.Weight.Light))
                    rec_st = self._rec_state(ch["key"], pr["start"])
                    tx_off = 10
                    if rec_st:
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(QColor("#EF4444" if rec_st == "recording" else "#F97316"))
                        p.drawEllipse(QPointF(px + 13, y + ch_h * 0.5), 5.0, 5.0)
                        tx_off = 24
                    p.setPen(QColor("#ffffff" if is_cell_sel else s["text_muted"]))
                    p.drawText(QRect(px + tx_off, int(y), max(4, pw - tx_off - 6), int(ch_h)), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, pr["title"])

    def set_rec_slots(self, slots):
        self.rec_slots = slots or {}
        self.update()

    def _rec_state(self, ch_key, start_ts):
        for (k, st), state in self.rec_slots.items():
            if k == ch_key and abs(st - start_ts) < 180:
                return state
        return None


class SkyInfoBanner(QWidget):
    """Full-width frosted Live TV Search & Scan bottom info banner with clickable quick-action pills."""

    homeClicked = Signal()
    guideClicked = Signal()
    recordClicked = Signal()
    prevChannelClicked = Signal()
    nextChannelClicked = Signal()
    fullscreenClicked = Signal()
    exitClicked = Signal()

    def __init__(self, skin, parent=None):
        super().__init__(parent)
        self.skin = skin
        self.ch = None
        self.now_p = None
        self.nxt_p = None
        self.logo_hit = None
        self.show_pix = None
        self.is_recording = False
        self.setFixedHeight(176)

        # Bottom clickable Sky Stream quick-action strip so mouse users never need to memorize hotkeys
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 0, 24, 10)
        lay.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(8)

        def _pill(text, sig, primary=False):
            btn = QPushButton(text)
            btn.setFixedHeight(30)
            if primary:
                btn.setObjectName("PrimaryBtn")
            btn.setStyleSheet("padding: 4px 12px; font-size: 12px;")
            btn.clicked.connect(sig.emit)
            return btn

        self.btn_home = _pill("Home (M)", self.homeClicked, primary=True)
        self.btn_guide = _pill("TV Guide (G)", self.guideClicked, primary=True)
        self.btn_prev = _pill("▲ Prev Ch", self.prevChannelClicked)
        self.btn_next = _pill("▼ Next Ch", self.nextChannelClicked)
        self.btn_rec = _pill("● Record (R)", self.recordClicked)
        self.btn_full = _pill("Fullscreen (F11)", self.fullscreenClicked)
        self.btn_exit = _pill("⏻ Exit", self.exitClicked)

        row.addWidget(self.btn_home)
        row.addWidget(self.btn_guide)
        row.addSpacing(8)
        row.addWidget(self.btn_prev)
        row.addWidget(self.btn_next)
        row.addSpacing(8)
        row.addWidget(self.btn_rec)
        row.addStretch(1)
        row.addWidget(self.btn_full)
        row.addWidget(self.btn_exit)
        lay.addLayout(row)

    def set_info(self, ch, now_p, nxt_p, logo_hit=None, show_pix=None, is_recording=False):
        self.ch = ch
        self.now_p = now_p
        self.nxt_p = nxt_p
        self.logo_hit = logo_hit
        self.show_pix = show_pix
        self.is_recording = is_recording
        if is_recording:
            self.btn_rec.setText("■ Stop REC (R)")
            self.btn_rec.setStyleSheet(
                "background-color: #DC2626; border: 1px solid #FCA5A5; border-radius: 15px; "
                "padding: 4px 12px; color: #FFFFFF; font-size: 12px; font-weight: 700;"
            )
        else:
            self.btn_rec.setText("● Record (R)")
            self.btn_rec.setStyleSheet("padding: 4px 12px; font-size: 12px;")
        self.update()

    def paintEvent(self, ev):
        if not self.ch:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.skin
        w, h = self.width(), self.height()
        body_h = h - 42  # Reserve bottom 42px for the clickable action bar

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor(6, 14, 62, 228))
        bg.setColorAt(1.0, QColor(3, 7, 36, 246))
        p.fillRect(0, 0, w, h, bg)

        top_g = QLinearGradient(0, 0, w, 0)
        top_g.setColorAt(0.0, QColor(s["prism_a"]))
        top_g.setColorAt(0.5, QColor(255, 255, 255, 220))
        top_g.setColorAt(1.0, QColor(s["prism_b"]))
        p.setPen(QPen(top_g, 1.5))
        p.drawLine(0, 1, w, 1)

        p.setFont(sky_font(14.0, QFont.Weight.DemiBold))
        p.setPen(QColor("#ffffff"))
        p.drawText(QRect(28, 16, 260, 28), Qt.AlignmentFlag.AlignVCenter, f"{self.ch['name']}  {self.ch.get('number', '')}")

        p.setFont(sky_font(9.8, QFont.Weight.Light))
        p.setPen(QColor(s["accent_bright"]))
        p.drawText(QRect(28, 46, 260, 20), Qt.AlignmentFlag.AlignVCenter, "Click video to show/hide controls")
        if self.is_recording:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#EF4444"))
            p.drawRoundedRect(QRectF(28, 70, 76, 22), 11, 11)
            p.setFont(sky_font(8.5, QFont.Weight.Bold))
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(28, 70, 76, 22), Qt.AlignmentFlag.AlignCenter, "● REC")

        p.setFont(sky_font(9.5, QFont.Weight.Light))
        p.setPen(QColor(s["text_muted"]))
        p.drawText(QRect(28, body_h - 26, 240, 20), Qt.AlignmentFlag.AlignVCenter, fmt_day_time(time.time()))

        box = QRect(300, 16, 152, 84)
        if self.show_pix and not self.show_pix.isNull():
            scaled = self.show_pix.scaled(box.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            sx = (scaled.width() - box.width()) // 2
            sy = (scaled.height() - box.height()) // 2
            p.drawPixmap(box.x(), box.y(), scaled, sx, sy, box.width(), box.height())
            if self.logo_hit:
                logos.draw(p, QRect(box.x() + 6, box.bottom() - 26, 52, 20), self.logo_hit, radius=3)
        else:
            p.fillRect(box, QColor(s["focus_fill"]))
            if self.logo_hit:
                logos.draw(p, box.adjusted(10, 10, -10, -10), self.logo_hit, radius=4)
            else:
                p.setPen(QColor("#ffffff"))
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, self.ch["name"][:14])
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawRect(box)

        st_txt = fmt_12h(self.now_p["start"]) if self.now_p else "LIVE"
        p.setPen(QColor(s["text_muted"]))
        p.drawText(QRect(300, 104, 80, 20), Qt.AlignmentFlag.AlignVCenter, st_txt)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(418, 105, 34, 18), 3, 3)
        p.setFont(sky_font(8.0, QFont.Weight.Bold))
        p.setPen(QColor(s["focus_fill"]))
        p.drawText(QRectF(418, 105, 34, 18), Qt.AlignmentFlag.AlignCenter, "HD")

        mx = 476
        mw = max(240, w - mx - 240)
        p.setFont(sky_font(15.5, QFont.Weight.DemiBold))
        p.setPen(QColor("#ffffff"))
        title = self.now_p["title"] if self.now_p else "Live Broadcast"
        p.drawText(QRect(mx, 16, mw, 28), Qt.AlignmentFlag.AlignVCenter, title)

        p.setFont(sky_font(10.0, QFont.Weight.Light))
        p.setPen(QColor(s["text_muted"]))
        descr = (self.now_p.get("descr") if self.now_p else "") or f"{self.ch['country']} • Click Home or TV Guide below"
        p.drawText(QRect(mx, 46, mw, 46), Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, descr)

        p.fillRect(QRectF(mx, body_h - 14, mw, 4), QColor(255, 255, 255, 50))
        if self.now_p:
            dur = max(1, self.now_p["stop"] - self.now_p["start"])
            frac = max(0.0, min(1.0, (time.time() - self.now_p["start"]) / dur))
            p.fillRect(QRectF(mx, body_h - 14, mw * frac, 4), QColor(s["accent_bright"]))

        rx = w - 216
        p.setPen(QPen(QColor(255, 255, 255, 45), 1))
        p.drawLine(rx - 14, 16, rx - 14, body_h - 10)
        p.setFont(sky_font(8.5, QFont.Weight.Bold))
        p.setPen(QColor(s["accent_bright"]))
        p.drawText(QRect(rx, 16, 200, 18), Qt.AlignmentFlag.AlignVCenter, "UP NEXT")
        p.setFont(sky_font(11.5, QFont.Weight.DemiBold))
        p.setPen(QColor("#ffffff"))
        ntitle = self.nxt_p["title"] if self.nxt_p else "—"
        p.drawText(QRect(rx, 38, 200, 44), Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, ntitle)
        if self.nxt_p:
            p.setFont(sky_font(9.8, QFont.Weight.Light))
            p.setPen(QColor(s["text_muted"]))
            p.drawText(QRect(rx, 86, 200, 20), Qt.AlignmentFlag.AlignVCenter, fmt_12h(self.nxt_p["start"]))


class AppWebView(QWidget):
    """Embedded Smart-TV style QtWebEngine browser for signing into & viewing Netflix, Disney+, Prime, YouTube, Plex, etc."""

    closed = Signal()

    def __init__(self, profile_dir, parent=None):
        super().__init__(parent)
        self.profile_dir = profile_dir
        self.current_url = ""
        self.view = None
        self.profile = None
        self.page = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Compact frosted Smart-TV control bar
        bar = QWidget()
        bar.setFixedHeight(46)
        bar.setStyleSheet("background-color: rgba(4, 10, 44, 240); border-bottom: 1px solid rgba(255,255,255,35);")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(14, 6, 14, 6)
        b_lay.setSpacing(10)

        self.back_btn = QPushButton("← Back to KantanIPTV (Esc)")
        self.back_btn.setObjectName("PrimaryBtn")
        self.back_btn.clicked.connect(self.close_app)

        self.title_lbl = QLabel("Streaming App")
        self.title_lbl.setObjectName("SectionLabel")
        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("MutedLabel")

        self.reload_btn = QPushButton("Reload")
        self.reload_btn.clicked.connect(self._reload)
        self.ext_btn = QPushButton("Open in System Browser")
        self.ext_btn.setToolTip("Use external browser if a DRM service requires Widevine")
        self.ext_btn.clicked.connect(self._open_external)

        b_lay.addWidget(self.back_btn)
        b_lay.addSpacing(8)
        b_lay.addWidget(self.title_lbl)
        b_lay.addWidget(self.status_lbl)
        b_lay.addStretch(1)
        b_lay.addWidget(self.reload_btn)
        b_lay.addWidget(self.ext_btn)
        lay.addWidget(bar)

        self.host = QVBoxLayout()
        self.host.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(self.host, 1)

    def _ua_for_url(self, url):
        """Use QtWebEngine's honest native UA on YouTube/Google (so BotGuard & Google Sign-In
        don't reject a mismatched Chrome UA), and a matching Chrome UA on other streaming sites."""
        import re
        u = str(url or "")
        if re.search(
            r"(^https?://)?([^/]*\.)?(youtube\.com|youtube-nocookie\.com|youtu\.be|accounts\.google\.com|google\.com)(/|$)",
            u,
            re.IGNORECASE,
        ):
            return self._default_ua
        return self._chrome_ua

    def _ensure_engine(self):
        if self.view is not None:
            return True
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
            from PySide6.QtWebEngineWidgets import QWebEngineView
        except Exception:
            return False

        import os, re
        os.makedirs(self.profile_dir, exist_ok=True)
        self.profile = QWebEngineProfile("KantanIPTV-Apps", self)
        self.profile.setPersistentStoragePath(self.profile_dir)
        self.profile.setCachePath(os.path.join(self.profile_dir, "cache"))
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)

        # Keep QtWebEngine's honest native UA (exact Chromium version + QtWebEngine token) for YouTube/Google,
        # and derive a matching Chrome UA (same real Chromium version, without QtWebEngine token) for other apps.
        self._default_ua = self.profile.httpUserAgent()
        self._chrome_ua = re.sub(r"\s*QtWebEngine/[^\s]+", "", self._default_ua).strip()
        self.profile.setHttpUserAgent(self._chrome_ua)

        host_view = self

        class _AppWebPage(QWebEnginePage):
            def acceptNavigationRequest(self, qurl, nav_type, is_main_frame):
                if is_main_frame:
                    want_ua = host_view._ua_for_url(qurl.toString())
                    if host_view.profile and host_view.profile.httpUserAgent() != want_ua:
                        host_view.profile.setHttpUserAgent(want_ua)
                return super().acceptNavigationRequest(qurl, nav_type, is_main_frame)

            def createWindow(self, win_type):
                # Allow OAuth / Google Sign-In popups to navigate cleanly inside the embedded viewer
                return self

        self.page = _AppWebPage(self.profile, self)
        st = self.page.settings()
        st.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
        st.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, True)

        self.view = QWebEngineView(self)
        self.view.setPage(self.page)
        self.view.loadStarted.connect(lambda: self.status_lbl.setText("Loading..."))
        self.view.loadFinished.connect(lambda ok: self.status_lbl.setText("" if ok else "Load issue — try Open in System Browser"))
        self.host.addWidget(self.view)
        return True

    def open_url(self, title, url):
        self.current_url = url
        self.title_lbl.setText(title)
        if not self._ensure_engine():
            self._open_external()
            return False
        from PySide6.QtCore import QUrl
        self.profile.setHttpUserAgent(self._ua_for_url(url))
        self.view.setUrl(QUrl(url))
        self.show()
        self.raise_()
        self.view.setFocus()
        return True

    def _reload(self):
        if self.view:
            self.view.reload()

    def _open_external(self):
        import vod
        if self.current_url:
            vod.launch_app({"url": self.current_url})

    def close_app(self):
        if self.view:
            from PySide6.QtCore import QUrl
            self.view.setUrl(QUrl("about:blank"))  # stop audio/video immediately
        self.hide()
        self.closed.emit()

    def cleanup(self):
        if self.view:
            self.view.setPage(None)
            self.view.deleteLater()
            self.view = None
        if self.page:
            self.page.deleteLater()
            self.page = None
        if self.profile:
            self.profile.deleteLater()
            self.profile = None

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape:
            self.close_app()
            return
        super().keyPressEvent(ev)
