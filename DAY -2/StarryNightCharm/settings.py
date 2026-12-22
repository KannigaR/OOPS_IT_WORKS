"""Live settings dialog for the Starry Night desktop charm."""

import sys
import subprocess
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QSlider,
    QCheckBox, QPushButton, QWidget, QMessageBox
)


class CharmSettings(QDialog):
    def __init__(self, charm):
        super().__init__(charm)
        self.charm = charm
        self.setWindowTitle("Starry Night · Settings")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setMinimumWidth(365)

        self.setStyleSheet("""
            QDialog { background: #161D2D; color: #F6F1E7; }
            QLabel, QCheckBox { color: #F6F1E7; font-size: 13px; }
            QLabel#title { color: #EAC98A; font-size: 22px; font-weight: 600; }
            QLabel#section { color: #C6A86F; font-size: 12px; font-weight: 600; }
            QLabel#value { color: #EAC98A; }
            QSlider::groove:horizontal {
                height: 5px; background: #354156; border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #B68B49; border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #F3D99D; width: 15px; margin: -5px 0;
                border: 1px solid #A17A42; border-radius: 7px;
            }
            QPushButton {
                background: #283349; border: 1px solid #48556B;
                border-radius: 7px; color: #F6F1E7; padding: 9px 14px;
            }
            QPushButton:hover { background: #34425B; }
            QPushButton#done { background: #D4AE68; color: #171C28; border: none; }
            QPushButton#done:hover { background: #EAC98A; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(13)

        title = QLabel("Starry Night")
        title.setObjectName("title")
        layout.addWidget(title)

        appearance = QLabel("APPEARANCE")
        appearance.setObjectName("section")
        layout.addWidget(appearance)

        self.length_slider = self.add_slider(
            layout, "Chain length", 120, 300,
            round(charm.moon.length), " px", self.set_length
        )
        self.moon_slider = self.add_slider(
            layout, "Crescent size", 65, 135,
            charm.moon_size, "%", self.set_moon_size
        )
        self.star_slider = self.add_slider(
            layout, "Star size", 65, 140,
            round(charm.star_scale * 100), "%", self.set_star_size
        )

        sound = QLabel("SOUND")
        sound.setObjectName("section")
        layout.addWidget(sound)

        # Preserve each effect's original relative loudness.
        if not hasattr(charm, "sound_base_volumes"):
            charm.sound_base_volumes = {
                name: effect.volume()
                for name, effect in charm.sounds.effects.items()
            }
        if not hasattr(charm, "master_volume"):
            charm.master_volume = 100

        self.volume_slider = self.add_slider(
            layout, "Volume", 0, 100, charm.master_volume, "%", self.set_volume
        )
        self.mute = QCheckBox("Mute all sounds")
        self.mute.setChecked(charm.sounds.muted)
        self.mute.toggled.connect(self.set_muted)
        layout.addWidget(self.mute)
        self.volume_slider.setEnabled(not self.mute.isChecked())

        general = QLabel("GENERAL")
        general.setObjectName("section")
        layout.addWidget(general)

        self.startup = QCheckBox("Launch at Windows startup")
        self.startup.setEnabled(sys.platform == "win32")
        self.startup.setChecked(self.is_startup_enabled())
        self.startup.toggled.connect(self.set_startup)
        layout.addWidget(self.startup)

        buttons = QHBoxLayout()
        reset = QPushButton("Restore defaults")
        reset.clicked.connect(self.restore_defaults)
        done = QPushButton("Done")
        done.setObjectName("done")
        done.clicked.connect(self.accept)
        buttons.addWidget(reset)
        buttons.addStretch()
        buttons.addWidget(done)
        layout.addLayout(buttons)

    def add_slider(self, layout, label, low, high, initial, suffix, callback):
        row = QHBoxLayout()
        caption = QLabel(label)
        value = QLabel(f"{initial}{suffix}")
        value.setObjectName("value")
        row.addWidget(caption)
        row.addStretch()
        row.addWidget(value)
        layout.addLayout(row)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(initial)
        slider.valueChanged.connect(
            lambda n: value.setText(f"{n}{suffix}")
        )
        slider.valueChanged.connect(callback)
        layout.addWidget(slider)
        return slider

    def set_length(self, value):
        self.charm.set_lengths(value)
        self.charm.update()

    def set_moon_size(self, value):
        charm = self.charm
        charm.moon_size = value
        charm.moon_image = charm.moon_original.scaled(
            value, round(value * 1.2),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        charm.update()

    def set_star_size(self, value):
        self.charm.star_scale = value / 100
        self.charm.update()

    def set_volume(self, value):
        charm = self.charm
        charm.master_volume = value
        for name, effect in charm.sounds.effects.items():
            base = charm.sound_base_volumes.get(name, 1.0)
            effect.setVolume(base * value / 100)

    def set_muted(self, muted):
        self.charm.sounds.muted = muted
        self.volume_slider.setEnabled(not muted)
        if muted:
            for effect in self.charm.sounds.effects.values():
                effect.stop()

    def restore_defaults(self):
        self.length_slider.setValue(190)
        self.moon_slider.setValue(100)
        self.star_slider.setValue(100)
        self.volume_slider.setValue(100)
        self.mute.setChecked(False)

    def is_startup_enabled(self):
        """Read this application's current startup registration."""
        if sys.platform != "win32":
            return False

        import winreg
        registry_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
                winreg.QueryValueEx(key, "StarryNightCharm")
            return True
        except OSError:
            return False

    def set_startup(self, enabled):
        """Register only this app, and only after explicit user input."""
        if sys.platform != "win32":
            return

        import winreg
        registry_path = r"Software\Microsoft\Windows\CurrentVersion\Run"

        try:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER,
                registry_path,
                0,
                winreg.KEY_SET_VALUE
            ) as key:
                if enabled:
                    if getattr(sys, "frozen", False):
                        command = subprocess.list2cmdline([sys.executable])
                    else:
                        pythonw = Path(sys.executable).with_name("pythonw.exe")
                        if not pythonw.exists():
                            pythonw = Path(sys.executable)
                        main_file = Path(__file__).resolve().parent / "main.py"
                        if not main_file.is_file():
                            raise FileNotFoundError(f"Missing file: {main_file}")
                        command = subprocess.list2cmdline(
                            [str(pythonw), str(main_file)]
                        )
                    winreg.SetValueEx(
                        key, "StarryNightCharm", 0, winreg.REG_SZ, command
                    )
                else:
                    try:
                        winreg.DeleteValue(key, "StarryNightCharm")
                    except FileNotFoundError:
                        pass
        except OSError as error:
            QMessageBox.warning(self, "Startup settings", str(error))
            self.startup.blockSignals(True)
            try:
                self.startup.setChecked(self.is_startup_enabled())
            finally:
                self.startup.blockSignals(False)
