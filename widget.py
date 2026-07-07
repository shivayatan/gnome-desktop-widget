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

CSS = """
.widget-root {
    background: linear-gradient(145deg, #1a1b2e 0%, #24283b 55%, #1f2335 100%);
    border-radius: 20px;
    padding: 16px 18px 14px 18px;
    border: 1px solid alpha(#7aa2f7, 0.45);
    box-shadow: 0 10px 28px alpha(#000000, 0.35);
}

.drag-handle {
    font-size: 9px;
    color: alpha(#a9b1d6, 0.45);
    letter-spacing: 2px;
    margin-bottom: 4px;
}

.clock-label {
    font-size: 32px;
    font-weight: 700;
    color: #c0caf5;
    letter-spacing: 2px;
}

.clock-label.pulse {
    color: #7dcfff;
}

.date-label {
    font-size: 12px;
    font-weight: 600;
    color: #9ece6a;
    margin-bottom: 8px;
}

.month-label {
    font-size: 11px;
    font-weight: 700;
    color: #bb9af7;
    margin-bottom: 4px;
}

.cal-header {
    font-size: 9px;
    font-weight: 600;
    color: alpha(#a9b1d6, 0.65);
}

.cal-day {
    font-size: 10px;
    color: #a9b1d6;
    min-width: 24px;
    min-height: 20px;
}

.cal-day.today {
    background: alpha(#7aa2f7, 0.5);
    border-radius: 6px;
    color: #ffffff;
    font-weight: 700;
}

.chart-row {
    margin-top: 6px;
}

.chart-label {
    font-size: 10px;
    font-weight: 700;
    color: #a9b1d6;
    min-width: 42px;
}

.chart-value {
    font-size: 9px;
    font-weight: 600;
    color: alpha(#c0caf5, 0.85);
}

.chart-area {
    border-radius: 8px;
    background: alpha(#16161e, 0.65);
    border: 1px solid alpha(#414868, 0.55);
}

.action-row {
    margin-top: 10px;
}

.icon-button {
    background: alpha(#7aa2f7, 0.18);
    color: #c0caf5;
    border-radius: 10px;
    padding: 6px 14px;
    font-size: 16px;
    border: 1px solid alpha(#7aa2f7, 0.25);
}

.icon-button:hover {
    background: alpha(#7aa2f7, 0.32);
}

.haiku-label {
    font-size: 10px;
    font-style: italic;
    color: alpha(#c0caf5, 0.75);
    margin-top: 10px;
}

.notepad-window {
    background: #1a1b26;
}

.notepad-text {
    color: #c0caf5;
    font-size: 12px;
    padding: 8px;
}

.notepad-header {
    background: #24283b;
    color: #c0caf5;
}

.temp-popup {
    background: alpha(#24283b, 0.97);
    border: 1px solid alpha(#7dcfff, 0.55);
    border-radius: 12px;
    padding: 10px 14px;
    box-shadow: 0 8px 24px alpha(#000000, 0.45);
}

.temp-popup-label {
    font-size: 10px;
    color: #c0caf5;
    font-weight: 600;
}
"""


def clear_grid(grid: Gtk.Grid) -> None:
    child = grid.get_first_child()
    while child is not None:
        next_child = child.get_next_sibling()
        grid.remove(child)
        child = next_child


def hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    hex_color = hex_color.lstrip("#")
    return (
        int(hex_color[0:2], 16) / 255,
        int(hex_color[2:4], 16) / 255,
        int(hex_color[4:6], 16) / 255,
    )


def add_window_drag(widget: Gtk.Widget, window: Gtk.Window) -> None:
    drag = Gtk.GestureDrag()
    drag.set_button(Gdk.BUTTON_PRIMARY)

    def on_drag_begin(gesture, start_x, start_y):
        surface = window.get_surface()
        if surface is None:
            return
        Gdk.Toplevel.begin_move(
            surface,
            gesture.get_device(),
            gesture.get_current_button(),
            start_x,
            start_y,
            gesture.get_time(),
        )

    drag.connect("drag-begin", on_drag_begin)
    widget.add_controller(drag)


def get_nvidia_stats() -> tuple[float, float, float] | None:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=2,
        ).strip()
        util, mem_used, mem_total, temp = [part.strip() for part in out.split(",")]
        vram_pct = (float(mem_used) / float(mem_total)) * 100 if float(mem_total) else 0.0
        return float(util), vram_pct, float(temp)
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def get_cpu_chip_temp() -> float | None:
    temps = psutil.sensors_temperatures()
    if "k10temp" in temps:
        for reading in temps["k10temp"]:
            if reading.label in ("Tctl", "Tdie", ""):
                return reading.current
        return temps["k10temp"][0].current
    if "coretemp" in temps:
        return max(reading.current for reading in temps["coretemp"])
    if "cpu_thermal" in temps:
        return temps["cpu_thermal"][0].current
    return None


def get_gpu_chip_temp() -> float | None:
    stats = get_nvidia_stats()
    if stats is not None:
        return stats[2]
    temps = psutil.sensors_temperatures()
    if "amdgpu" in temps:
        return temps["amdgpu"][0].current
    if "nvidia" in temps:
        return temps["nvidia"][0].current
    return None


def get_temp_details() -> list[str]:
    lines: list[str] = []
    temps = psutil.sensors_temperatures()

    if "k10temp" in temps:
        for reading in temps["k10temp"]:
            name = reading.label or "Chip"
            lines.append(f"CPU {name}: {reading.current:.0f}°C")
    elif "coretemp" in temps:
        for reading in temps["coretemp"]:
            name = reading.label or "Core"
            lines.append(f"CPU {name}: {reading.current:.0f}°C")
    elif "cpu_thermal" in temps:
        lines.append(f"CPU: {temps['cpu_thermal'][0].current:.0f}°C")

    nvidia = get_nvidia_stats()
    if nvidia is not None:
        lines.append(f"GPU (NVIDIA): {nvidia[2]:.0f}°C")
    elif "amdgpu" in temps:
        for reading in temps["amdgpu"]:
            name = reading.label or "GPU"
            lines.append(f"GPU {name}: {reading.current:.0f}°C")
    elif "nvidia" in temps:
        lines.append(f"GPU: {temps['nvidia'][0].current:.0f}°C")

    if not lines:
        lines.append("No temperature sensors found")
    return lines


class SparklineChart(Gtk.Box):
    def __init__(self, name: str, color: str):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.add_css_class("chart-row")

        self._color = color
        self._rgb = hex_to_rgb(color)
        self.history: deque[float] = deque(maxlen=HISTORY_LEN)

        name_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        name_col.set_valign(Gtk.Align.CENTER)

        title = Gtk.Label(label=name)
        title.add_css_class("chart-label")
        title.set_halign(Gtk.Align.START)
        name_col.append(title)

        self.value_label = Gtk.Label(label="0%")
        self.value_label.add_css_class("chart-value")
        self.value_label.set_halign(Gtk.Align.START)
        name_col.append(self.value_label)
        self.append(name_col)

        self.area = Gtk.DrawingArea()
        self.area.add_css_class("chart-area")
        self.area.set_hexpand(True)
        self.area.set_content_width(220)
        self.area.set_content_height(42)
        self.area.set_draw_func(self._draw, None)
        self.append(self.area)

    def push(self, value: float) -> None:
        self.history.append(max(0.0, min(100.0, value)))
        self.value_label.set_text(f"{value:.0f}%")
        self.area.queue_draw()

    def _draw(self, _area, cr, width, height, _data):
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()

        cr.set_source_rgba(0.25, 0.26, 0.38, 0.35)
        for y_pct in (25, 50, 75):
            y = height - (y_pct / 100) * height
            cr.move_to(0, y)
            cr.line_to(width, y)
            cr.stroke()

        if len(self.history) < 2:
            return

        points = list(self.history)
        step = width / max(len(points) - 1, 1)
        baseline = height

        cr.set_source_rgba(*self._rgb, 0.18)
        cr.move_to(0, baseline)
        for i, val in enumerate(points):
            cr.line_to(i * step, baseline - (val / 100) * height)
        cr.line_to((len(points) - 1) * step, baseline)
        cr.close_path()
        cr.fill()

        cr.set_source_rgba(*self._rgb, 0.95)
        cr.set_line_width(1.8)
        cr.move_to(0, baseline - (points[0] / 100) * height)
        for i, val in enumerate(points[1:], start=1):
            cr.line_to(i * step, baseline - (val / 100) * height)
        cr.stroke()

        last = points[-1]
        cx = (len(points) - 1) * step
        cy = baseline - (last / 100) * height
        cr.set_source_rgba(*self._rgb, 1.0)
        cr.arc(cx, cy, 3, 0, 6.28)
        cr.fill()


class TempPopup(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_can_focus(False)
        self.add_css_class("temp-popup")
        self.set_default_size(170, 90)

        self._label = Gtk.Label(label="")
        self._label.add_css_class("temp-popup-label")
        self._label.set_justify(Gtk.Justification.LEFT)
        self.set_child(self._label)

    def update(self) -> None:
        self._label.set_text("\n".join(get_temp_details()))


class NotepadWindow(Gtk.Window):
    def __init__(self, parent: Gtk.Window, on_closed):
        super().__init__(transient_for=parent, modal=False)
        self.set_title("Quick Notes")
        self.set_default_size(360, 280)
        self.add_css_class("notepad-window")
        self._on_closed = on_closed
        self._save_id = 0
        self._notes_path = NOTES_PATH

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(root)

        header = Gtk.HeaderBar()
        header.add_css_class("notepad-header")
        header.set_title_widget(Gtk.Label(label="Quick Notes"))
        close_btn = Gtk.Button()
        close_btn.set_icon_name("window-close-symbolic")
        close_btn.set_tooltip_text("Close notes")
        close_btn.connect("clicked", lambda *_: self.close())
        header.pack_end(close_btn)
        root.append(header)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        root.append(scrolled)

        self.textview = Gtk.TextView()
        self.textview.set_wrap_mode(Gtk.WrapMode.WORD)
        self.textview.set_left_margin(10)
        self.textview.set_right_margin(10)
        self.textview.set_top_margin(10)
        self.textview.set_bottom_margin(10)
        self.textview.add_css_class("notepad-text")
        scrolled.set_child(self.textview)

        self._notes_path.parent.mkdir(parents=True, exist_ok=True)
        if self._notes_path.exists():
            self.textview.get_buffer().set_text(
                self._notes_path.read_text(encoding="utf-8")
            )

        self.textview.get_buffer().connect("changed", self._on_text_changed)
        self.connect("close-request", self._on_close_request)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

    def _on_key_pressed(self, _controller, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def _on_text_changed(self, _buffer):
        if self._save_id:
            GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(500, self._save_notes)

    def _save_notes(self):
        self._save_id = 0
        buffer = self.textview.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        self._notes_path.write_text(text, encoding="utf-8")
        return False

    def _on_close_request(self, _window):
        if self._save_id:
            GLib.source_remove(self._save_id)
        self._save_notes()
        self._on_closed()
        self.destroy()
        return True


class DesktopWidget(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="com.you.desktopwidget")
        self._gpu_target = 0.0
        self._vram_target = 0.0
        self._cpu_temp: float | None = None
        self._gpu_temp: float | None = None
        self._haiku_index = 0
        self._colon_visible = True
        self._calendar_cells: list[tuple[int, Gtk.Label]] = []
        self._calendar_month: tuple[int, int] | None = None
        self._notepad: NotepadWindow | None = None
        self._main_window: Gtk.ApplicationWindow | None = None
        self._temp_hide_id = 0
        self._temp_popup: TempPopup | None = None
        self._temp_btn: Gtk.Button | None = None
        self._charts: dict[str, SparklineChart] = {}

    def _apply_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_string(CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def _build_calendar_grid(self, grid: Gtk.Grid, now: datetime) -> None:
        year, month = now.year, now.month
        today = now.day

        if self._calendar_month == (year, month) and self._calendar_cells:
            for day_num, label in self._calendar_cells:
                if day_num == today:
                    label.add_css_class("today")
                else:
                    label.remove_css_class("today")
            return

        clear_grid(grid)
        self._calendar_cells.clear()
        self._calendar_month = (year, month)

        for col, name in enumerate(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]):
            header = Gtk.Label(label=name)
            header.add_css_class("cal-header")
            header.set_hexpand(True)
            grid.attach(header, col, 0, 1, 1)

        for row, week in enumerate(calendar.monthcalendar(year, month), start=1):
            for col, day_num in enumerate(week):
                text = str(day_num) if day_num else ""
                label = Gtk.Label(label=text)
                label.add_css_class("cal-day")
                if day_num == today:
                    label.add_css_class("today")
                label.set_hexpand(True)
                grid.attach(label, col, row, 1, 1)
                if day_num:
                    self._calendar_cells.append((day_num, label))

    def _refresh_hardware_targets(self):
        nvidia = get_nvidia_stats()
        if nvidia is not None:
            self._gpu_target, self._vram_target, self._gpu_temp = nvidia
        else:
            self._gpu_target = 0.0
            self._vram_target = 0.0
            self._gpu_temp = get_gpu_chip_temp()
        self._cpu_temp = get_cpu_chip_temp()

    def _cancel_temp_hide(self) -> None:
        if self._temp_hide_id:
            GLib.source_remove(self._temp_hide_id)
            self._temp_hide_id = 0

    def _position_temp_popup(self) -> None:
        if not self._main_window or not self._temp_btn or not self._temp_popup:
            return

        self._temp_popup.present()
        ok, ax, ay = self._temp_btn.translate_coordinates(self._main_window, 0, 0)
        if not ok:
            return

        win_surface = self._main_window.get_surface()
        popup_surface = self._temp_popup.get_surface()
        if win_surface is None or popup_surface is None:
            return

        wx, wy = 0, 0
        try:
            origin = win_surface.get_origin()
            wx = origin.x if hasattr(origin, "x") else origin[0]
            wy = origin.y if hasattr(origin, "y") else origin[1]
        except (AttributeError, TypeError):
            pass

        popup_w, popup_h = 170, 90
        btn_w = self._temp_btn.get_allocated_width() or 40
        x = int(wx + ax + btn_w // 2 - popup_w // 2)
        y = int(wy + ay - popup_h - 14)
        popup_surface.move(max(0, x), max(0, y))

    def _attach_temp_hover(self, widget: Gtk.Widget) -> None:
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", self._show_temp_popup)
        motion.connect("leave", self._schedule_temp_hide)
        widget.add_controller(motion)

    def _show_temp_popup(self, _controller=None, *_args) -> None:
        self._cancel_temp_hide()
        if self._temp_popup is None:
            self._temp_popup = TempPopup()
            self._attach_temp_hover(self._temp_popup)
        self._temp_popup.update()
        self._position_temp_popup()

    def _schedule_temp_hide(self, _controller=None, *_args) -> None:
        self._cancel_temp_hide()
        self._temp_hide_id = GLib.timeout_add(200, self._hide_temp_popup)

    def _hide_temp_popup(self) -> bool:
        self._temp_hide_id = 0
        if self._temp_popup is not None:
            self._temp_popup.set_visible(False)
        return False

    def _build_temp_button(self) -> Gtk.Button:
        temp_btn = Gtk.Button(label="🌡️")
        temp_btn.add_css_class("icon-button")
        temp_btn.set_tooltip_text("Hover for temperatures")

        self._attach_temp_hover(temp_btn)
        self._temp_btn = temp_btn
        return temp_btn

    def _on_notepad_closed(self):
        self._notepad = None

    def _open_notepad(self, _button):
        if self._main_window is None:
            return
        if self._notepad is None:
            self._notepad = NotepadWindow(self._main_window, self._on_notepad_closed)
        self._notepad.present()

    def do_activate(self):
        self._apply_css()

        win = Gtk.ApplicationWindow(application=self, title="System Widget")
        self._main_window = win
        win.set_default_size(300, 520)
        win.set_decorated(False)
        win.set_resizable(True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.add_css_class("widget-root")
        win.set_child(root)

        drag_handle = Gtk.Label(label="··· drag ···")
        drag_handle.add_css_class("drag-handle")
        drag_handle.set_halign(Gtk.Align.CENTER)
        root.append(drag_handle)
        add_window_drag(drag_handle, win)

        clock = Gtk.Label(label="00:00:00")
        clock.add_css_class("clock-label")
        clock.set_halign(Gtk.Align.CENTER)
        root.append(clock)
        add_window_drag(clock, win)

        date_label = Gtk.Label()
        date_label.add_css_class("date-label")
        date_label.set_halign(Gtk.Align.CENTER)
        root.append(date_label)
        add_window_drag(date_label, win)

        month_label = Gtk.Label()
        month_label.add_css_class("month-label")
        month_label.set_halign(Gtk.Align.CENTER)
        root.append(month_label)

        cal_grid = Gtk.Grid(row_spacing=2, column_spacing=2, halign=Gtk.Align.CENTER)
        root.append(cal_grid)
        add_window_drag(cal_grid, win)

        charts_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        charts_box.set_margin_top(8)
        root.append(charts_box)

        for key, name, color in [
            ("cpu", "CPU", "#7aa2f7"),
            ("ram", "RAM", "#9ece6a"),
            ("gpu", "GPU", "#bb9af7"),
            ("vram", "VRAM", "#ff9e64"),
        ]:
            chart = SparklineChart(name, color)
            self._charts[key] = chart
            charts_box.append(chart)

        action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        action_row.add_css_class("action-row")
        action_row.set_halign(Gtk.Align.CENTER)
        root.append(action_row)

        self._refresh_hardware_targets()
        action_row.append(self._build_temp_button())

        notes_btn = Gtk.Button(label="📝")
        notes_btn.add_css_class("icon-button")
        notes_btn.set_tooltip_text("Open notes")
        notes_btn.connect("clicked", self._open_notepad)
        action_row.append(notes_btn)

        haiku = Gtk.Label(label=HAIKU[0])
        haiku.add_css_class("haiku-label")
        haiku.set_halign(Gtk.Align.CENTER)
        haiku.set_justify(Gtk.Justification.CENTER)
        haiku.set_wrap(True)
        root.append(haiku)

        psutil.cpu_percent(interval=None)

        def update_clock(_user_data=None):
            now = datetime.now()
            h, m, s = now.strftime("%H %M %S").split()
            sep = ":" if self._colon_visible else " "
            clock.set_text(f"{h}{sep}{m}{sep}{s}")
            self._colon_visible = not self._colon_visible

            if now.second % 2 == 0:
                clock.add_css_class("pulse")
            else:
                clock.remove_css_class("pulse")

            date_label.set_text(now.strftime("%A · %d %B %Y"))
            month_label.set_text(now.strftime("%B %Y"))
            self._build_calendar_grid(cal_grid, now)
            self._refresh_hardware_targets()

            if self._temp_popup is not None and self._temp_popup.get_visible():
                self._temp_popup.update()
                self._position_temp_popup()
            return True

        def sample_stats(_user_data=None):
            cpu_val = psutil.cpu_percent(interval=None)
            ram_val = psutil.virtual_memory().percent
            self._refresh_hardware_targets()

            self._charts["cpu"].push(cpu_val)
            self._charts["ram"].push(ram_val)
            self._charts["gpu"].push(self._gpu_target)
            self._charts["vram"].push(self._vram_target)
            return True

        def rotate_haiku(_user_data=None):
            self._haiku_index = (self._haiku_index + 1) % len(HAIKU)
            haiku.set_text(HAIKU[self._haiku_index])
            return True

        GLib.timeout_add(1000, update_clock)
        GLib.timeout_add(1000, sample_stats)
        GLib.timeout_add_seconds(20, rotate_haiku)

        update_clock()
        sample_stats()
        win.present()


if __name__ == "__main__":
    DesktopWidget().run()
