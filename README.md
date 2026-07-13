# GNOME Desktop Widget

A draggable desktop widget for Ubuntu GNOME (Wayland) built with Python and GTK 4.

## Features

- Live clock and calendar with today highlighted
- Sparkline charts for CPU, RAM, GPU, and VRAM (90-second history)
- Temperature popup on hover (🌡️ button)
- Quick notes pad with auto-save (📝 button)
- Rotating haiku
- Drag to reposition anywhere on the desktop
- Pin on top / send to desktop toggle (top-right button)

## Requirements

- Ubuntu (or similar) with GNOME on Wayland
- Python 3.12+
- System packages:

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0
```

`python3-gi-cairo` is required for the sparkline charts. The widget runs without it, but chart drawing will log cairo errors.

- Optional (for NVIDIA GPU stats):

```bash
# nvidia-smi is used if available
```

## Setup

```bash
git clone https://github.com/shivayatan/gnome-desktop-widget.git
cd gnome-desktop-widget

python3 -m venv .venv
# Enable system GTK bindings inside the venv:
sed -i 's/include-system-site-packages = false/include-system-site-packages = true/' .venv/pyvenv.cfg

source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
source .venv/bin/activate
python widget.py
```

Close any previous instance first if needed:

```bash
pkill -f "python widget.py"
```

## Usage

| Action | How |
|---|---|
| Move widget | Drag the `··· drag ···` bar, clock, date, calendar, or haiku |
| Pin / desktop | Top-right **📌** = pinned on top; **🖥️** = on desktop (below windows) |
| View temperatures | Hover the 🌡️ button |
| Open notes | Click 📝 — close with ✕ or `Escape` |
| Notes storage | `~/.config/desktop-widget/notes.txt` |
| Pin preference | `~/.config/desktop-widget/pinned.txt` |

## Project structure

```
gnome-desktop-widget/
├── widget.py          # Main application
├── requirements.txt   # Python dependencies
└── README.md
```

## Notes

- PyGObject (`gi`) should come from system packages — do **not** `pip install pygobject` on Ubuntu unless you also install build tools.
- GPU stats use `nvidia-smi` when available; temperatures fall back to `psutil` sensors.
