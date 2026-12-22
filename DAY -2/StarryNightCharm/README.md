# 🌙 StarryNightCharm

**A little piece of the night sky, hanging from your Windows desktop.**

StarryNightCharm is a Python desktop application that brings a pair of interactive celestial charms to your screen. A Starry Night-inspired crescent moon and a smaller golden star hang from a shared pin, respond to dragging and swinging, and remain visible above ordinary desktop applications.

## Preview

<!-- Add your own screenshot here. Example:
![StarryNightCharm desktop preview](docs/screenshot.png)
-->

## Features

- **Interactive desktop overlay:** a transparent, always-on-top window that displays the pendants without a conventional window frame.
- **Flexible chain physics:** segmented rope simulation, gravity, momentum, damping and independent movement for the two pendants.
- **Interactive sound effects:** audio feedback while touching, dragging, releasing and swinging the charms.
- **Custom appearance:** an antique-gold chain, a Starry Night-inspired crescent and a champagne-gold star.
- **Live settings:** adjust the chain length, moon size, star size, volume and mute state.
- **Saved preferences:** remember your appearance, sound and horizontal screen position between sessions.
- **Minimal icon-only controls:** show or hide, open settings, mute, reset and exit.
- **Windows system tray:** access the same controls when the charm is hidden.
- **Optional launch at sign-in:** enable or disable automatic startup from Settings.
- **Portable Windows build:** an executable with bundled application dependencies and assets.

## Controls

| Action | Behaviour |
| --- | --- |
| Left-click and drag sideways | Swing a pendant |
| Drag upwards and release | Lift, loosen and release the flexible chain |
| Straight downward drag | Adjust both chain lengths |
| Ctrl + vertical drag | Adjust both chain lengths |
| Scroll over a pendant | Adjust chain length |
| Shift + drag | Move the arrangement horizontally |
| Right-click a pendant | Open the compact icon menu |
| Double-click the system tray icon | Show or hide the charms |
| Settings | Change appearance, sound and startup preferences |

## Technology stack

| Technology | Purpose |
| --- | --- |
| Python | Application logic |
| PySide6 / Qt | Transparent overlay, rendering, settings and system tray |
| Verlet integration and distance constraints | Flexible chain movement |
| Qt Multimedia | Sound effects |
| JSON | Local preferences |
| Windows registry | Optional per-user startup registration |
| PyInstaller | Windows executable packaging |

## Project structure

```text
StarryNightCharm/
├── assets/
│   ├── images/
│   ├── sounds/
│   └── icons/
├── main.py
├── physics.py
├── settings.py
├── sound_manager.py
├── requirements.txt
├── StarryNightCharm.spec
├── README.md
└── .gitignore
```

## Run from source

### Prerequisites

- Windows
- Python 3.13 (the development environment used for this version)

Open PowerShell in the project directory and create a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Launch the application:

```powershell
python main.py
```

The charm should appear near the upper-right area of the screen, or at your previously saved location.

## Build a Windows executable

Close any running instance before rebuilding.

```powershell
python -m PyInstaller --noconfirm --clean --onedir --windowed --name StarryNightCharm --icon "assets/icons/starry_night.ico" --add-data "assets:assets" main.py
```

The executable is generated at:

```text
dist/StarryNightCharm/StarryNightCharm.exe
```

Keep the entire `StarryNightCharm` distribution folder, including `_internal`, together.

## Run the packaged application

Once a release is published, download its Windows ZIP archive from the repository's Releases section, extract the entire archive, and launch `StarryNightCharm.exe`. Python and VS Code are not required for the packaged application.

The build has been tested on the developer's Windows laptop. Compatibility with other Windows systems should be verified before broad distribution.

## Preferences and startup

Preferences are saved locally in:

```text
%APPDATA%\StarryNightCharm\preferences.json
```

Automatic startup is optional and disabled unless enabled by the user. To stop launching at sign-in, open Charm settings and uncheck **Launch at Windows startup**.

## Roadmap

- [ ] Additional charm themes: spider, evil eye, flower and shell
- [ ] Additional sound themes
- [ ] Further animation and performance refinements
- [ ] Cross-device Windows compatibility testing

## About

This project explores desktop application development, GUI rendering, interactive physics, state persistence and Windows application packaging through a creative, celestial-themed experience.

The moon's visual theme is inspired by Vincent van Gogh's *The Starry Night*.
