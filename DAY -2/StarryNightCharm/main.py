import sys
import math
import time
import json
import os
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QWidget, QMenu, QSystemTrayIcon,
    QWidgetAction, QHBoxLayout, QToolButton
)
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QSize
from PySide6.QtGui import (
    QPainter, QColor, QPen, QPolygonF, QPixmap,
    QLinearGradient, QRadialGradient, QBrush, QPainterPath, QIcon
)

from physics import FlexibleRope
from sound_manager import SoundManager
from settings import CharmSettings


def clamp(value, low, high):
    return max(low, min(high, value))


class StarryNightCharm(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Celestial Crescent")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(900, 490)
        self.anchor_x, self.anchor_y = 450, 5
        self.screen = QApplication.primaryScreen().availableGeometry()
        self.move(self.screen.right() - self.anchor_x - 180,
                  self.screen.top())

        self.length_ratio = 0.47
        self.moon = FlexibleRope(length=190, segments=20)
        self.star = FlexibleRope(length=190 * self.length_ratio, segments=14)
        self.moon.damping = 0.994
        self.star.damping = 0.990
        self.angles = {self.moon: 0.0, self.star: 0.0}
        self.reset_rope(self.moon)
        self.reset_rope(self.star)

        self.sounds = SoundManager()
        image_path = Path(__file__).parent / "assets" / "images" / "crescent_moon.png"
        self.moon_image = QPixmap(str(image_path))
        if self.moon_image.isNull():
            raise FileNotFoundError(f"Missing image: {image_path}")
        # Remove the oversized golden connector
        crop_top = int(self.moon_image.height() * 0.195)

        self.moon_image = self.moon_image.copy(
            0,
            crop_top,
            self.moon_image.width(),
            self.moon_image.height() - crop_top
        )
        self.moon_original = self.moon_image.copy()
        self.moon_size = 100
        self.star_scale = 1.0
        self.moon_image = self.moon_image.scaled(
            100, 120, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        # Store preferences outside the project folder, including after packaging.
        appdata = os.environ.get("APPDATA")
        self.preferences_path = (
            Path(appdata) / "StarryNightCharm" / "preferences.json"
            if appdata else Path.home() / ".starry_night_charm" / "preferences.json"
        )
        self.master_volume = 100
        self.sound_base_volumes = {
            name: effect.volume()
            for name, effect in self.sounds.effects.items()
        }
        self.load_preferences()

        self.active_charm = None
        self.drag_mode = None
        self.moving_anchor = False
        self.last_time = time.monotonic()
        self.last_drag_time = self.last_time
        self.velocity = (0.0, 0.0)
        self.accumulator = 0.0
        self.step = 1 / 120
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.animate)
        self.timer.start(16)

        self._settings_dialog = None
        self.tray_icon = None
        self.setup_system_tray()

    def tray_control_icon(self, name):
        """Draw clear, matching gold icons without external image files."""
        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(2, 2)
        painter.setPen(QPen(
            QColor("#EAC98A"), 1.65, Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
        ))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        def line(x1, y1, x2, y2):
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        def poly(points):
            painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))

        if name in ("show", "hide"):
            path = QPainterPath(QPointF(2, 12))
            path.cubicTo(7, 4.5, 17, 4.5, 22, 12)
            path.cubicTo(17, 19.5, 7, 19.5, 2, 12)
            painter.drawPath(path)
            painter.drawEllipse(QPointF(12, 12), 3.4, 3.4)
            if name == "hide":
                line(4, 4, 20, 20)
        elif name == "settings":
            for x, y in ((5, 8), (12, 15), (19, 10)):
                line(x, 3, x, y - 2.5)
                line(x, y + 2.5, x, 21)
                painter.drawEllipse(QPointF(x, y), 2.3, 2.3)
        elif name in ("sound", "mute"):
            poly([(3, 9), (7, 9), (12, 5), (12, 19),
                  (7, 15), (3, 15), (3, 9)])
            if name == "mute":
                line(16, 9, 21, 15)
                line(21, 9, 16, 15)
            else:
                path = QPainterPath(QPointF(15, 8))
                path.quadTo(20, 12, 15, 16)
                painter.drawPath(path)
                path = QPainterPath(QPointF(18, 5))
                path.quadTo(26, 12, 18, 19)
                painter.drawPath(path)
        elif name == "reset":
            painter.drawArc(QRectF(4, 4, 16, 16), 40 * 16, 280 * 16)
            poly([(20, 3), (20, 9), (14, 9)])
        elif name == "exit":
            painter.setPen(QPen(QColor("#F2AD9D"), 1.65,
                                Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(QRectF(4, 4, 16, 16), 130 * 16, 280 * 16)
            line(12, 2, 12, 12)

        painter.end()
        return QIcon(pixmap)

    def setup_system_tray(self):
        """Create a compact icon-only Windows notification-area menu."""
        # Build the icon menu even when the system tray is unavailable.
        self.tray_menu = QMenu(self)
        self.tray_menu.setStyleSheet("""
            QMenu {
                background: #161D2D; border: 1px solid #4B4955;
                padding: 2px; border-radius: 6px;
            }
            QWidget#trayPanel { background: #161D2D; }
            QToolButton {
                background: #222C3F; border: 1px solid transparent;
                border-radius: 5px; padding: 2px;
            }
            QToolButton:hover, QToolButton:focus {
                background: #354156; border-color: #B68B49;
            }
            QToolButton:pressed { background: #47546C; }
            QToolButton:disabled { background: #1B2230; }
        """)

        panel = QWidget(self.tray_menu)
        panel.setObjectName("trayPanel")
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        def make_button(icon_name, label, callback):
            button = QToolButton(panel)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setIcon(self.tray_control_icon(icon_name))
            button.setIconSize(QSize(17, 17))
            button.setFixedSize(28, 28)
            button.setToolTip(label)
            button.setAccessibleName(label)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            def activate(_checked=False):
                self.tray_menu.close()
                callback()
            button.clicked.connect(activate)
            layout.addWidget(button)
            return button

        self.tray_visibility = make_button("hide", "Hide charm", self.toggle_visibility)
        self.tray_settings = make_button("settings", "Charm settings", self.open_settings)
        self.tray_mute = make_button("sound", "Mute sounds", self.toggle_mute)
        self.tray_reset = make_button("reset", "Reset charms", self.reset_charms)
        self.tray_exit = make_button("exit", "Exit Starry Night", self.exit_app)

        self.tray_panel_action = QWidgetAction(self.tray_menu)
        self.tray_panel_action.setDefaultWidget(panel)
        self.tray_menu.addAction(self.tray_panel_action)
        self.tray_menu.aboutToShow.connect(self.sync_tray_menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon = QSystemTrayIcon(QIcon(self.moon_original), self)
            self.tray_icon.setToolTip("Starry Night Charm")
            self.tray_icon.setContextMenu(self.tray_menu)
            self.tray_icon.activated.connect(self.tray_activated)
            self.tray_icon.show()

    def sync_tray_menu(self):
        visible = self.isVisible()
        visibility_label = "Hide charm" if visible else "Show charm"
        self.tray_visibility.setIcon(self.tray_control_icon("hide" if visible else "show"))
        self.tray_visibility.setToolTip(visibility_label)
        self.tray_visibility.setAccessibleName(visibility_label)
        self.tray_visibility.setEnabled(
            self.tray_icon is not None and self._settings_dialog is None
        )

        muted = self.sounds.muted
        mute_label = "Unmute sounds" if muted else "Mute sounds"
        self.tray_mute.setIcon(self.tray_control_icon("mute" if muted else "sound"))
        self.tray_mute.setToolTip(mute_label)
        self.tray_mute.setAccessibleName(mute_label)
        self.tray_mute.setEnabled(self._settings_dialog is None)
        self.tray_reset.setEnabled(self._settings_dialog is None)

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.toggle_visibility()

    def show_charm(self):
        if not self.isVisible():
            self.last_time = time.monotonic()
            self.accumulator = 0.0
            self.show()
            self.timer.start(16)
        self.sync_tray_menu()

    def toggle_visibility(self):
        if self.tray_icon is None or self._settings_dialog is not None:
            return
        if self.isVisible():
            if self.active_charm is not None:
                self.active_charm.release()
            self.active_charm = None
            self.drag_mode = None
            self.moving_anchor = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.timer.stop()
            for effect in self.sounds.effects.values():
                effect.stop()
            self.save_preferences()
            self.hide()
        else:
            self.show_charm()
        self.sync_tray_menu()

    def open_settings(self):
        if self._settings_dialog is not None:
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return
        self.show_charm()
        dialog = CharmSettings(self)
        self._settings_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._settings_dialog = None
            self.save_preferences()
            self.sync_tray_menu()
            dialog.deleteLater()

    def toggle_mute(self):
        if self._settings_dialog is not None:
            return
        self.sounds.muted = not self.sounds.muted
        if self.sounds.muted:
            for effect in self.sounds.effects.values():
                effect.stop()
        self.save_preferences()
        self.sync_tray_menu()

    def reset_charms(self):
        if self._settings_dialog is not None:
            return
        self.set_lengths(190)
        self.reset_rope(self.moon)
        self.reset_rope(self.star)
        self.update()
        self.save_preferences()

    def exit_app(self):
        self.timer.stop()
        for effect in self.sounds.effects.values():
            effect.stop()
        self.save_preferences()
        if self.tray_icon is not None:
            self.tray_icon.hide()
        QApplication.instance().quit()

    def load_preferences(self):
        """Restore saved settings, falling back to safe defaults if invalid."""
        try:
            data = json.loads(self.preferences_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return

        def number(key, default, low, high):
            try:
                value = float(data.get(key, default))
                if not math.isfinite(value):
                    return default
                return clamp(value, low, high)
            except (TypeError, ValueError, OverflowError):
                return default

        self.set_lengths(number("chain_length", 190, 120, 300))
        self.reset_rope(self.moon)
        self.reset_rope(self.star)

        self.moon_size = round(number("moon_size", 100, 65, 135))
        self.moon_image = self.moon_original.scaled(
            self.moon_size, round(self.moon_size * 1.2),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.star_scale = number("star_size", 100, 65, 140) / 100
        self.master_volume = round(number("volume", 100, 0, 100))
        for name, effect in self.sounds.effects.items():
            effect.setVolume(self.sound_base_volumes.get(name, 1.0)
                             * self.master_volume / 100)
        if isinstance(data.get("muted"), bool):
            self.sounds.muted = data["muted"]
        if self.sounds.muted:
            for effect in self.sounds.effects.values():
                effect.stop()

        left = self.screen.left() + 50
        right = max(left, self.screen.right() - 50)
        anchor = number("screen_anchor_x", self.x() + self.anchor_x, left, right)
        self.move(round(anchor - self.anchor_x), self.screen.top())

    def save_preferences(self):
        """Save current values atomically so an interrupted write is harmless."""
        data = {
            "chain_length": round(self.moon.length, 2),
            "moon_size": self.moon_size,
            "star_size": round(self.star_scale * 100),
            "volume": self.master_volume,
            "muted": self.sounds.muted,
            "screen_anchor_x": self.x() + self.anchor_x
        }
        try:
            self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.preferences_path.with_suffix(".tmp")
            temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            temp.replace(self.preferences_path)
        except OSError as error:
            print(f"Could not save charm preferences: {error}")

    def anchor(self, rope):
        # Both cords emerge from the same small pin.
        return self.anchor_x + (-1.7 if rope is self.moon else 1.7), self.anchor_y

    def reset_rope(self, rope):
        ax, ay = self.anchor(rope)
        rope.target = None
        rope.points = [[ax, ay + i * rope.length / rope.segments]
                       for i in range(rope.segments + 1)]
        rope.previous = [p.copy() for p in rope.points]
        self.angles[rope] = 0.0

    def set_lengths(self, length):
        self.moon.set_length(clamp(length, 120, 300))
        self.star.set_length(self.moon.length * self.length_ratio)

    def other(self, rope):
        return self.star if rope is self.moon else self.moon

    def animate(self):
        now = time.monotonic()
        self.accumulator += min(now - self.last_time, 0.045)
        self.last_time = now

        # Fixed simulation steps keep the motion consistent.
        while self.accumulator >= self.step:
            for rope in (self.moon, self.star):
                ax, ay = self.anchor(rope)
                rope.update(ax, ay, self.step)

                # The pendant follows the last chain segment,
                # with a little rotational inertia of its own.
                x, y = rope.points[-1]
                px, py = rope.points[-2]
                desired = math.degrees(math.atan2(-(x - px), y - py))
                desired = clamp(desired, -110, 110)
                self.angles[rope] += (desired - self.angles[rope]) * 0.12
            self.accumulator -= self.step

        if self.active_charm is None and not self.moving_anchor:
            speeds = []
            for rope in (self.moon, self.star):
                x, y = rope.points[-1]
                px, py = rope.previous[-1]
                speeds.append(math.hypot(x - px, y - py) /
                              (self.step * max(rope.length, 1)))
            # Preserve the old sound manager's angular-speed scale.
            speed = max(speeds)
            if speed > 0.08:
                self.sounds.play_hang(min(speed, 4.0))

        self.update()

    def draw_chain(self, painter, rope):
        points = rope.get_points()
        path = QPainterPath(QPointF(*points[0]))
        for p in points[1:]:
            path.lineTo(QPointF(*p))

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#63431E"), 1.6,
                           Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)

        # Fine interlocking oval links, placed along the flexible rope.
        spacing = 4.2
        travelled = 0.0
        next_link = 2.0
        count = 0
        for a, b in zip(points, points[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            distance = math.hypot(dx, dy)
            if distance < 0.001:
                continue
            angle = math.degrees(math.atan2(dy, dx)) - 90
            while next_link <= travelled + distance:
                t = (next_link - travelled) / distance
                painter.save()
                painter.translate(a[0] + dx * t, a[1] + dy * t)
                painter.rotate(angle)
                width = 2.7 if count % 2 == 0 else 1.55
                rect = QRectF(-width / 2, -2.6, width, 5.2)
                painter.setPen(QPen(QColor("#7E542A"), 1.25))
                painter.drawEllipse(rect)
                painter.setPen(QPen(QColor("#DCB46F"), 0.7))
                painter.drawEllipse(rect.translated(-0.3, -0.25))
                painter.restore()
                count += 1
                next_link += spacing
            travelled += distance

    def draw_moon(self, painter):
        x, y = self.moon.get_position()
        painter.save()
        painter.translate(x, y)
        painter.rotate(self.angles[self.moon])
        # Minimal antique-gold connector ring
        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.setPen(QPen(QColor("#B88636"), 1.5))
        painter.drawEllipse(QPointF(0, 3), 3, 3)

        # Subtle golden highlight
        painter.setPen(QPen(QColor("#F1D593"), 0.6))
        painter.drawEllipse(QPointF(-0.3, 2.7), 2.5, 2.5)

        # Draw moon beneath the ring
        painter.drawPixmap(
            -self.moon_image.width() // 2,
            5,
            self.moon_image
        )
        painter.restore()

    def draw_star(self, painter):
        x, y = self.star.get_position()
        painter.save()
        painter.translate(x, y)
        painter.rotate(self.angles[self.star])
        painter.scale(self.star_scale, self.star_scale)

        # Small golden attachment ring.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#795023"), 2.4))
        painter.drawEllipse(QPointF(0, 3), 3, 4)
        painter.setPen(QPen(QColor("#EAC98A"), 0.9))
        painter.drawEllipse(QPointF(-0.4, 2.6), 3, 4)

        painter.translate(0, 27)
        points = []
        for i in range(10):
            angle = math.radians(i * 36 - 90)
            radius = 21 if i % 2 == 0 else 10
            points.append(QPointF(radius * math.cos(angle),
                                  radius * math.sin(angle)))

        # Champagne-gold star, framed in antique gold.
        polygon = QPolygonF(points)
        painter.save()
        painter.translate(0.8, 1.5)
        painter.setBrush(QColor("#826032"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(polygon)
        painter.restore()

        pearl = QRadialGradient(QPointF(-6, -9), 29)
        pearl.setColorAt(0.0, QColor("#FFF7CF"))
        pearl.setColorAt(0.25, QColor("#F9DE92"))
        pearl.setColorAt(0.55, QColor("#E8BE59"))
        pearl.setColorAt(0.80, QColor("#D4A437"))
        pearl.setColorAt(1.0, QColor("#A97824"))
        painter.setBrush(QBrush(pearl))
        painter.setPen(QPen(QColor("#BA8B4A"), 1.6,
                           Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                           Qt.PenJoinStyle.RoundJoin))
        painter.drawPolygon(polygon)

        # Subtle relief, rather than a flat yellow star.
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(10):
            shade = QColor(255, 255, 255, 45) if i < 4 or i == 9 else QColor(157, 116, 68, 20)
            painter.setBrush(shade)
            painter.drawPolygon(QPolygonF([
                QPointF(0, 0), points[i], points[(i + 1) % 10]
            ]))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#FFF9E8"), 0.65))
        painter.drawPolygon(QPolygonF([p * 0.92 for p in points]))
        painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        self.draw_chain(painter, self.moon)
        self.draw_chain(painter, self.star)
        self.draw_moon(painter)
        self.draw_star(painter)

        # Minimal circular pin, no ship-anchor symbol.
        pin = QRadialGradient(QPointF(self.anchor_x - 1.5, self.anchor_y - 2), 7)
        pin.setColorAt(0, QColor("#FFF0C4"))
        pin.setColorAt(0.45, QColor("#D4AC6B"))
        pin.setColorAt(1, QColor("#89602E"))
        painter.setBrush(QBrush(pin))
        painter.setPen(QPen(QColor("#F2D8A1"), 0.7))
        painter.drawEllipse(QPointF(self.anchor_x, self.anchor_y), 4, 4)

    def get_center(self, rope):
        x, y = rope.get_position()
        extra = (
            self.moon_image.height() / 2
            if rope is self.moon
            else 27 * self.star_scale
        )
        angle = math.radians(self.angles[rope])
        return QPointF(x - extra * math.sin(angle), y + extra * math.cos(angle))

    def find_charm(self, position):
        for rope, radius in (
            (self.star, 29 * self.star_scale),
            (self.moon, 62 * self.moon_size / 100)
        ):
            center = self.get_center(rope)
            if math.hypot(position.x() - center.x(), position.y() - center.y()) <= radius:
                return rope
        return None

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.moving_anchor = True
            self.setCursor(Qt.CursorShape.SizeHorCursor)
            return

        rope = self.find_charm(event.position())
        if rope is None:
            return
        self.active_charm = rope
        self.drag_mode = None
        self.start_x = event.globalPosition().x()
        self.start_y = event.globalPosition().y()
        self.start_length = self.moon.length
        x, y = rope.get_position()
        self.grab_offset = (x - event.position().x(), y - event.position().y())
        self.last_target = (x, y)
        self.last_drag_time = time.monotonic()
        self.velocity = (0.0, 0.0)
        rope.drag_to(x, y)
        self.sounds.play_touch()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.moving_anchor:
            x = clamp(event.globalPosition().x(),
                      self.screen.left() + 50, self.screen.right() - 50)
            self.move(int(x - self.anchor_x), self.screen.top())
            return

        rope = self.active_charm
        if rope is None:
            return
        dx = event.globalPosition().x() - self.start_x
        dy = event.globalPosition().y() - self.start_y
        if self.drag_mode is None:
            if math.hypot(dx, dy) < 6:
                return
            # A straight downward pull changes both lengths.
            # Ctrl+drag adjusts them in either direction.
            resize = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            self.drag_mode = "length" if (resize or dy > abs(dx) * 1.3) else "swing"
            if self.drag_mode == "length":
                rope.release()

        if self.drag_mode == "length":
            movement = dy / self.length_ratio if rope is self.star else dy
            self.set_lengths(self.start_length + movement)
        else:
            ax, ay = self.anchor(rope)
            tx = event.position().x() + self.grab_offset[0]
            ty = max(ay + 8, event.position().y() + self.grab_offset[1])
            rx, ry = tx - ax, ty - ay
            reach = math.hypot(rx, ry)
            if reach > rope.length:
                tx = ax + rx * rope.length / reach
                ty = ay + ry * rope.length / reach

            now = time.monotonic()
            dt = max(now - self.last_drag_time, 0.008)
            mx = tx - self.last_target[0]
            my = ty - self.last_target[1]
            vx = clamp(mx / dt, -1600, 1600)
            vy = clamp(my / dt, -1600, 1600)
            self.velocity = (0.55 * self.velocity[0] + 0.45 * vx,
                             0.55 * self.velocity[1] + 0.45 * vy)
            rope.drag_to(tx, ty)
            # The other charm receives a smaller delayed kick,
            # then swings freely with its own length and damping.
            self.other(rope).impulse(clamp(mx * 2.5, -65, 65),
                                     clamp(my * 1.5, -45, 45))
            self.last_target = (tx, ty)
            self.last_drag_time = now

        self.sounds.play_drag()
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        rope = self.active_charm
        if rope is not None:
            vx, vy = self.velocity
            if self.drag_mode != "swing" or time.monotonic() - self.last_drag_time > 0.15:
                vx, vy = 0, 0
            if self.drag_mode == "swing":
                rope.release(vx * 0.68, vy * 0.68)
                self.other(rope).impulse(vx * 0.14, vy * 0.10)
            else:
                rope.release()
            if self.drag_mode is not None:
                self.sounds.play_release()

        self.active_charm = None
        self.drag_mode = None
        self.moving_anchor = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.save_preferences()

    def wheelEvent(self, event):
        if self.find_charm(event.position()) is not None:
            self.set_lengths(self.moon.length + event.angleDelta().y() / 120 * 12)
            event.accept()
            self.save_preferences()
        else:
            event.ignore()

    def contextMenuEvent(self, event):
        # Share the exact same icon-only menu with the desktop charms.
        self.sync_tray_menu()
        self.tray_menu.popup(event.globalPos())
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    charm = StarryNightCharm()
    app.aboutToQuit.connect(charm.save_preferences)
    charm.show()
    sys.exit(app.exec())
