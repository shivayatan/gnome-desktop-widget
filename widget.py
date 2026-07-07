import calendar
import subprocess
from collections import deque
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gdk
import psutil
from datetime import datetime

NOTES_PATH = Path.home() / ".config" / "desktop-widget" / "notes.txt"
HISTORY_LEN = 90

HAIKU = [
    "Morning light arrives —\nCPU hums like summer bees,\nwidgets wake and breathe.",
    "Rain on the window,\nmemory fills like spring clouds,\nstill the clock ticks on.",
    "Autumn leaves drift down,\neach second falls without sound,\npresent, here, and now.",
    "Winter screen glows soft,\nhaiku blooms in quiet code,\none breath, then the next.",
    "Desktop sky so wide,\nnumbers dance and fade like mist,\nfind peace in the pulse.",
]

# See full file on GitHub — content pushed from local widget.py
