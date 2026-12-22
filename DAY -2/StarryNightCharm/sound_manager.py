
import math
import wave
import struct
import time

from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect


class SoundManager:

    def __init__(self):

        self.folder = (
            Path(__file__).parent / "assets" / "sounds"
        )

        self.folder.mkdir(
            parents=True, exist_ok=True
        )

        self.effects = {}
        self.muted = False

        self.last_drag = 0
        self.last_hang = time.monotonic()
        self.drag_index = 0

        self.generate_sounds()
        self.load_sounds()

    # Generate original bell-like audio
    def create_sound(self, name, notes, duration):

        path = self.folder / f"{name}.wav"

        if path.exists():
            return

        sample_rate = 44100

        with wave.open(str(path), "wb") as file:

            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(sample_rate)

            frames = bytearray()

            for i in range(int(sample_rate * duration)):

                t = i / sample_rate
                value = 0

                for frequency, start, amplitude in notes:

                    elapsed = t - start

                    if elapsed < 0:
                        continue

                    envelope = (
                        (1 - math.exp(-elapsed * 250))
                        * math.exp(-elapsed * 7)
                    )

                    tone = (
                        math.sin(
                            2 * math.pi * frequency * elapsed
                        )
                        + 0.25 * math.sin(
                            2 * math.pi * frequency * 2.01 * elapsed
                        )
                    )

                    value += amplitude * envelope * tone

                fade = min(1, (duration - t) / 0.04)

                value = max(-1, min(1, value * fade))

                frames.extend(
                    struct.pack("<h", int(value * 32767))
                )

            file.writeframes(frames)

    def generate_sounds(self):

        # Gentle touch
        self.create_sound(
            "touch",
            [(1046.5, 0, 0.45)],
            0.65
        )

        # Different dragging notes
        frequencies = [
            783.99,
            880.00,
            1174.66,
            1318.51
        ]

        for i, frequency in enumerate(frequencies):

            self.create_sound(
                f"drag{i}",
                [(frequency, 0, 0.30)],
                0.32
            )

        # Falling-star release melody
        self.create_sound(
            "release",
            [
                (1318.51, 0.00, 0.30),
                (1174.66, 0.08, 0.26),
                (880.00, 0.16, 0.22),
                (659.25, 0.24, 0.18)
            ],
            1.1
        )

        # Soft hanging sparkle
        self.create_sound(
            "hang",
            [
                (1567.98, 0.00, 0.15),
                (1046.50, 0.08, 0.12)
            ],
            0.8
        )

    def load_sounds(self):

        for path in self.folder.glob("*.wav"):

            effect = QSoundEffect()

            effect.setSource(
                QUrl.fromLocalFile(str(path.resolve()))
            )

            effect.setVolume(0.45)

            self.effects[path.stem] = effect

    def play(self, name):

        if not self.muted and name in self.effects:

            self.effects[name].play()

    def play_touch(self):

        self.play("touch")
        self.last_hang = time.monotonic()

    def play_drag(self):

        now = time.monotonic()

        if now - self.last_drag >= 0.18:

            self.play(f"drag{self.drag_index}")

            self.drag_index = (self.drag_index + 1) % 4

            self.last_drag = now

        self.last_hang = now

    def play_release(self):

        self.play("release")
        self.last_hang = time.monotonic()

    def play_hang(self, velocity):

        now = time.monotonic()

        # More frequent chimes while swinging
        interval = 0.8 if abs(velocity) > 0.3 else 12

        if now - self.last_hang >= interval:

            self.play("hang")
            self.last_hang = now
