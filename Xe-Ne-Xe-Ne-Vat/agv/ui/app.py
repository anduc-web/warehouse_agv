# -*- coding: utf-8 -*-
"""Tầng giao diện: cửa sổ tkinter, bảng điều khiển và vòng lặp hiển thị."""

import math
import time

try:
    import tkinter as tk
except Exception:  # pragma: no cover - môi trường không có tkinter
    tk = None

from ..config import (
    DEFAULT_AGVS,
    DELIVERY_NODES,
    DIR,
    GRID_N,
    HINT_AUTO,
    HINT_MANUAL,
    LEFT,
    MAX_AGVS,
    PALETTE,
    PICKUP_NODES,
    RIGHT,
    SCREEN_ANGLE,
    SKIP_COLS,
    SKIP_ROWS,
)
from ..fleet import Fleet
from ..traffic import TrafficManager
from .painters import (
    _paint_agv,
    _paint_arrow,
    _paint_drop,
    _paint_obstacle,
    _paint_pickup,
    _paint_rack,
)
from .theme import (
    ACCENT,
    ACCENT2,
    AMBER,
    BG,
    BORDER,
    CARD,
    CARD2,
    DANGER,
    LANE,
    MAP_BG,
    MUTED,
    OK,
    PANEL,
    TEXT,
    _mix,
)


class App:
    CELL = 52
    MARGIN = 40

    def __init__(self, root):
        self.root = root
        self.running = True
        self.tick_ms = 110
        self.show_paths = True
        self.fleet = Fleet(DEFAULT_AGVS)
        self.fps = 60.0
        self.acc = 0.0
        self.last_time = time.perf_counter()
        self.last_stats = 0.0
        self._paths_tick = -1
        self.manual_mode = False
        self._hint_job = None

        self._build_ui()
        self._set_mode(False)
        self._draw_speed()
        self._draw_static()
        self._update_stats()
        self.root.after(20, self._loop)

    # ---------- giao diện ----------
    def _build_ui(self):
        self.root.title("AGV né vật cản | Mô phỏng kho hàng thời gian thực")
        self.root.configure(bg=BG)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        width = min(1210, sw - 40)
        height = min(860, sh - 80)

        self.MARGIN = 30
        cell_h = (height - 268 - 2 * self.MARGIN) // (GRID_N - 1)
        self.CELL = max(34, min(56, cell_h))
        self.MARGIN = max(28, int(self.CELL * 0.8))

        self.root.minsize(1000, 680)
        self.root.geometry(
            f"{width}x{height}+{max(0, (sw - width) // 2)}+{max(0, (sh - height) // 2 - 20)}"
        )

        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=14, pady=12)

        left = tk.Frame(main, bg=BG)
        left.pack(side="left", fill="both", expand=True)

        header = tk.Frame(left, bg=BG)
        header.pack(fill="x")
        info = tk.Frame(header, bg=BG)
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text="HỆ THỐNG KHO THÔNG MINH", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x")
        tk.Label(info, text="TRUNG TÂM ĐIỀU PHỐI XE TỰ HÀNH", bg=BG, fg=TEXT,
                 font=("Segoe UI", 16, "bold"), anchor="w").pack(fill="x")
        tk.Label(
            info,
            text="Cooperative A* không–thời gian  ·  né vật cản bất ngờ  ·  luật làn một chiều",
            bg=BG, fg=MUTED, font=("Segoe UI", 8), anchor="w",
        ).pack(fill="x")

        pill = tk.Frame(header, bg="#0c2a24", highlightthickness=1,
                        highlightbackground="#1d4d42")
        pill.pack(side="right", anchor="n", pady=(2, 0))
        self.lbl_live = tk.Label(pill, text="● TRỰC TIẾP", bg="#0c2a24", fg=OK,
                                 font=("Segoe UI", 8, "bold"))
        self.lbl_live.pack(padx=10, pady=4)

        toolbar = tk.Frame(left, bg=CARD, highlightthickness=1,
                           highlightbackground=BORDER)
        toolbar.pack(fill="x", pady=(8, 0))

        tk.Label(toolbar, text="VẬT CẢN", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(10, 8), pady=6)
        self.btn_mode_auto = tk.Button(
            toolbar, text="TỰ ĐỘNG", command=lambda: self._set_mode(False),
            relief="flat", bd=0, font=("Segoe UI", 8, "bold"),
            cursor="hand2", padx=10, pady=3,
        )
        self.btn_mode_auto.pack(side="left", padx=(0, 4))
        self.btn_mode_manual = tk.Button(
            toolbar, text="THỦ CÔNG", command=lambda: self._set_mode(True),
            relief="flat", bd=0, font=("Segoe UI", 8, "bold"),
            cursor="hand2", padx=10, pady=3,
        )
        self.btn_mode_manual.pack(side="left")
        tk.Button(
            toolbar, text="XÓA VẬT CẢN", command=self._clear_obstacles,
            bg="#1a2c45", fg=TEXT, activebackground="#233a5a", activeforeground=TEXT,
            relief="flat", bd=0, font=("Segoe UI", 8, "bold"),
            cursor="hand2", padx=10, pady=3,
        ).pack(side="left", padx=(10, 0))
        self.lbl_hint = tk.Label(toolbar, text=HINT_AUTO, bg=CARD, fg=MUTED,
                                 font=("Segoe UI", 8), anchor="w")
        self.lbl_hint.pack(side="left", fill="x", expand=True, padx=(12, 10))

        size = (GRID_N - 1) * self.CELL + 2 * self.MARGIN
        self.canvas_size = size
        self.canvas = tk.Canvas(
            left, width=size, height=size, bg=MAP_BG,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.canvas.pack(anchor="center", pady=(6, 0))
        self.canvas.bind("<Button-1>", self._on_map_click)

        tk.Label(
            left,
            text=(
                "Xe lập lộ trình bằng A* không–thời gian trên bảng đặt chỗ dùng chung nên không bao giờ "
                "chiếm trùng ô. Vật cản chặn ô nào thì ô đó bị loại khỏi A* và lộ trình đi qua được lập lại ngay."
            ),
            bg=BG, fg=MUTED, font=("Segoe UI", 8), justify="left",
            wraplength=size,
        ).pack(pady=(8, 0))

        right = tk.Frame(main, bg=PANEL, width=410)
        right.pack(side="right", fill="y", padx=(18, 0))
        right.pack_propagate(False)

        self._build_controls(right)
        self._build_kpis(right)
        self._build_fleet_strip(right)
        self._build_legend(right)
        self._build_log(right)

    def _build_controls(self, parent):
        body = self._card(parent, "BẢNG ĐIỀU KHIỂN")

        row = tk.Frame(body, bg=CARD)
        row.pack(fill="x")
        self.btn_run = tk.Button(
            row, text="TẠM DỪNG", command=self.toggle_run,
            bg="#b91c1c", fg="white", activebackground="#991b1b", activeforeground="white",
            relief="flat", bd=0, font=("Segoe UI", 9, "bold"), cursor="hand2", pady=6,
        )
        self.btn_run.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Button(
            row, text="ĐẶT LẠI", command=self.reset,
            bg="#1a2c45", fg=TEXT, activebackground="#233a5a", activeforeground=TEXT,
            relief="flat", bd=0, font=("Segoe UI", 9, "bold"), cursor="hand2", pady=6,
        ).pack(side="left", fill="x", expand=True)

        row2 = tk.Frame(body, bg=CARD)
        row2.pack(fill="x", pady=(8, 0))
        tk.Label(row2, text="Số xe AGV", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left")
        self.var_count = tk.IntVar(value=DEFAULT_AGVS)
        tk.Spinbox(
            row2, from_=1, to=MAX_AGVS, textvariable=self.var_count, width=4,
            bg="#08111f", fg=TEXT, buttonbackground="#1a2c45", relief="flat",
            justify="center", insertbackground=TEXT,
        ).pack(side="left", padx=8)
        tk.Button(
            row2, text="ÁP DỤNG", command=self.reset,
            bg=ACCENT, fg="#04211d", activebackground="#14b8a6", activeforeground="#04211d",
            relief="flat", bd=0, font=("Segoe UI", 8, "bold"), cursor="hand2",
            padx=10, pady=3,
        ).pack(side="left")

        row3 = tk.Frame(body, bg=CARD)
        row3.pack(fill="x", pady=(8, 0))
        tk.Label(row3, text="Tốc độ mô phỏng", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 8)).pack(side="left")
        self.lbl_speed = tk.Label(row3, text=f"{self.tick_ms} ms/nhịp", bg=CARD,
                                  fg=ACCENT, font=("Segoe UI", 8, "bold"))
        self.lbl_speed.pack(side="right")

        self.speed_canvas = tk.Canvas(body, height=30, bg=CARD,
                                      highlightthickness=0, cursor="hand2")
        self.speed_canvas.pack(fill="x", pady=(2, 0))
        self.speed_canvas.bind("<Button-1>", self._speed_click)
        self.speed_canvas.bind("<B1-Motion>", self._speed_click)
        self.speed_canvas.bind("<Configure>", lambda _e: self._draw_speed())

        self.var_paths = tk.BooleanVar(value=True)
        tk.Checkbutton(
            body, text="Hiển thị lộ trình dự kiến",
            variable=self.var_paths, command=self._toggle_paths,
            bg=CARD, fg=TEXT, selectcolor="#08111f", activebackground=CARD,
            activeforeground=TEXT, font=("Segoe UI", 8), anchor="w",
        ).pack(fill="x", pady=(2, 0))

    def _build_kpis(self, parent):
        body = self._card(parent, "CHỈ SỐ THỜI GIAN THỰC")

        grid = tk.Frame(body, bg=CARD)
        grid.pack(fill="x")
        tiles = [
            ("tick", "NHỊP MÔ PHỎNG"),
            ("deliver", "ĐƠN ĐÃ GIAO"),
            ("fps", "KHUNG HÌNH / GIÂY"),
            ("collision", "VA CHẠM"),
        ]
        self.stat_values = {}
        for i, (key, label) in enumerate(tiles):
            tile = tk.Frame(grid, bg=CARD2, highlightthickness=1,
                            highlightbackground=BORDER)
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=3, pady=3)
            tk.Label(tile, text=label, bg=CARD2, fg=MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=8, pady=(4, 0))
            value = tk.Label(tile, text="0", bg=CARD2, fg=TEXT,
                             font=("Segoe UI", 14, "bold"))
            value.pack(anchor="w", padx=8, pady=(0, 3))
            self.stat_values[key] = value
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        self.lbl_wait = tk.Label(body, text="Đang nhường đường: 0", bg=CARD,
                                 fg=AMBER, font=("Segoe UI", 8), anchor="w")
        self.lbl_wait.pack(fill="x", pady=(6, 0))
        self.lbl_tput = tk.Label(body, text="Công suất: 0.0 đơn/phút", bg=CARD,
                                 fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_tput.pack(fill="x", pady=(1, 0))

    def _build_fleet_strip(self, parent):
        body = self._card(parent, "ĐỘI XE")
        strip = tk.Frame(body, bg=CARD)
        strip.pack(fill="x")
        self.chips = []
        for i in range(MAX_AGVS):
            chip = tk.Label(
                strip, text=f"● {i + 1:02d}",
                bg=CARD2, fg=PALETTE[i % len(PALETTE)],
                font=("Segoe UI", 7, "bold"), width=4, pady=1,
                highlightthickness=1, highlightbackground=BORDER,
            )
            chip.grid(row=i // 8, column=i % 8, padx=2, pady=2)
            self.chips.append(chip)

    def _build_legend(self, parent):
        body = self._card(parent, "CHÚ GIẢI")
        legend = tk.Canvas(body, height=104, bg=CARD, highlightthickness=0)
        legend.pack(fill="x")
        _paint_agv(legend, 20, 10, 0, ACCENT2, r=8, label="")
        legend.create_text(46, 10, text="Xe tự hành AGV – màu và số hiệu riêng",
                           anchor="w", fill=TEXT, font=("Segoe UI", 8))
        _paint_pickup(legend, 20, 31, 20)
        legend.create_text(46, 31, text="Trạm nhận hàng", anchor="w",
                           fill=TEXT, font=("Segoe UI", 8))
        _paint_drop(legend, 20, 52, 22)
        legend.create_text(46, 52, text="Trạm giao hàng", anchor="w",
                           fill=TEXT, font=("Segoe UI", 8))
        _paint_rack(legend, 20, 73, 22)
        legend.create_text(46, 73, text="Kệ hàng (ô chặn)", anchor="w",
                           fill=TEXT, font=("Segoe UI", 8))
        legend.create_oval(12, 87, 28, 101, outline=AMBER, width=2, dash=(3, 3))
        legend.create_text(46, 94, text="Xe đang nhường đường", anchor="w",
                           fill=MUTED, font=("Segoe UI", 8))
        _paint_obstacle(legend, 208, 94, 20)
        legend.create_text(230, 94, text="Vật cản bất ngờ", anchor="w",
                           fill=MUTED, font=("Segoe UI", 8))

    def _build_log(self, parent):
        body = self._card(parent, "NHẬT KÝ ĐIỀU PHỐI", last=True)
        self.event_labels = []
        for _ in range(5):
            lbl = tk.Label(body, text="", bg=CARD, fg=MUTED,
                           font=("Consolas", 8), anchor="w")
            lbl.pack(fill="x", pady=0)
            self.event_labels.append(lbl)

    def _card(self, parent, title, last=False):
        outer = tk.Frame(parent, bg=CARD, highlightthickness=1,
                         highlightbackground=BORDER)
        outer.pack(fill="x", pady=(0, 0 if last else 6))
        tk.Label(outer, text="▎" + title, bg=CARD, fg=ACCENT,
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(
            fill="x", padx=10, pady=(4, 1))
        body = tk.Frame(outer, bg=CARD)
        body.pack(fill="x", padx=10, pady=(0, 8))
        return body

    # ---------- điều khiển ----------
    def toggle_run(self):
        self.running = not self.running
        if self.running:
            self.btn_run.config(text="TẠM DỪNG", bg="#b91c1c", activebackground="#991b1b")
            self.lbl_live.config(text="● TRỰC TIẾP", fg=OK)
            self.last_time = time.perf_counter()
            self.acc = 0.0
        else:
            self.btn_run.config(text="TIẾP TỤC", bg="#15803d", activebackground="#166534")
            self.lbl_live.config(text="● TẠM DỪNG", fg=AMBER)

    def reset(self):
        try:
            count = int(self.var_count.get())
        except Exception:
            count = DEFAULT_AGVS
        count = max(1, min(MAX_AGVS, count))
        self.var_count.set(count)
        self.fleet = Fleet(count)
        self._set_mode(self.manual_mode)
        self.acc = 0.0
        self._paths_tick = -1
        self._draw_static()
        self._update_stats()
        self._render()

    def _speed_click(self, event):
        w = max(1, self.speed_canvas.winfo_width())
        frac = (event.x - 10) / max(1, w - 20)
        frac = max(0.0, min(1.0, frac))
        self.tick_ms = int(round(240 - frac * 200))
        self.lbl_speed.config(text=f"{self.tick_ms} ms/nhịp")
        self._draw_speed()

    def _draw_speed(self):
        cv = self.speed_canvas
        if not cv.winfo_exists():
            return
        cv.delete("all")
        w = cv.winfo_width()
        if w < 40:
            w = 360
        x0, x1 = 10, w - 10
        frac = 1.0 - (self.tick_ms - 40) / 200.0
        x = x0 + frac * (x1 - x0)
        cv.create_line(x0, 10, x1, 10, fill="#08111f", width=6, capstyle="round")
        cv.create_line(x0, 10, x, 10, fill=ACCENT, width=6, capstyle="round")
        cv.create_oval(x - 6, 4, x + 6, 16, fill="#e8eef7", outline=ACCENT, width=2)
        cv.create_text(x0, 25, text="Chậm", anchor="w", fill=MUTED,
                       font=("Segoe UI", 7))
        cv.create_text(x1, 25, text="Nhanh", anchor="e", fill=MUTED,
                       font=("Segoe UI", 7))

    def _toggle_paths(self):
        self.show_paths = bool(self.var_paths.get())
        if not self.show_paths:
            self.canvas.delete("paths")
        self._paths_tick = -1

    # ---------- vật cản: chế độ & thao tác ----------
    def _set_mode(self, manual):
        self.manual_mode = bool(manual)
        self.fleet.auto_mode = not self.manual_mode
        if self.manual_mode:
            self.btn_mode_manual.config(
                bg=DANGER, fg="#2a0a0a",
                activebackground="#ef4444", activeforeground="#2a0a0a")
            self.btn_mode_auto.config(
                bg="#1a2c45", fg=TEXT,
                activebackground="#233a5a", activeforeground=TEXT)
        else:
            self.btn_mode_auto.config(
                bg=ACCENT, fg="#04211d",
                activebackground="#14b8a6", activeforeground="#04211d")
            self.btn_mode_manual.config(
                bg="#1a2c45", fg=TEXT,
                activebackground="#233a5a", activeforeground=TEXT)
        self.canvas.config(cursor="crosshair" if self.manual_mode else "")
        self.lbl_hint.config(
            text=HINT_MANUAL if self.manual_mode else HINT_AUTO, fg=MUTED)

    def _on_map_click(self, event):
        if not self.manual_mode:
            self._flash_hint("Đang ở chế độ TỰ ĐỘNG — chuyển sang THỦ CÔNG để đặt vật cản.", AMBER)
            return
        gx = int(round((event.x - self.MARGIN) / self.CELL))
        gy = GRID_N - 1 - int(round((event.y - self.MARGIN) / self.CELL))
        if not (0 <= gx < GRID_N and 0 <= gy < GRID_N):
            self._flash_hint("Ngoài sơ đồ — hãy chọn một ô trên lưới.")
            return
        if self.fleet.toggle_obstacle(gx, gy) == "invalid":
            self._flash_hint(f"Không thể đặt vật cản tại {(gx, gy)}.")
        self._update_stats()
        self._render()

    def _clear_obstacles(self):
        self.fleet.clear_obstacles()
        self._update_stats()
        self._render()

    def _flash_hint(self, text, color=DANGER):
        if self._hint_job is not None:
            try:
                self.root.after_cancel(self._hint_job)
            except Exception:
                pass
        self.lbl_hint.config(text=text, fg=color)
        self._hint_job = self.root.after(2400, self._restore_hint)

    def _restore_hint(self):
        self._hint_job = None
        self.lbl_hint.config(
            text=HINT_MANUAL if self.manual_mode else HINT_AUTO, fg=MUTED)

    # ---------- bản đồ ----------
    def _center(self, x, y):
        return (
            self.MARGIN + x * self.CELL,
            self.MARGIN + (GRID_N - 1 - y) * self.CELL,
        )

    def _draw_static(self):
        cv = self.canvas
        cv.delete("all")
        size = self.canvas_size
        cv.create_rectangle(0, 0, size, size, fill=MAP_BG, outline="")

        far = self.MARGIN + (GRID_N - 1) * self.CELL
        band = self.CELL * 0.33

        for x in range(GRID_N):
            if x in SKIP_COLS:
                continue
            p = self.MARGIN + x * self.CELL
            cv.create_rectangle(p - band, self.MARGIN - band,
                                p + band, far + band, fill=LANE, outline="")
        for y in range(GRID_N):
            if y in SKIP_ROWS:
                continue
            p = self.MARGIN + (GRID_N - 1 - y) * self.CELL
            cv.create_rectangle(self.MARGIN - band, p - band,
                                far + band, p + band, fill=LANE, outline="")

        for x in range(GRID_N):
            if x in SKIP_COLS:
                continue
            p = self.MARGIN + x * self.CELL
            cv.create_line(p, self.MARGIN, p, far, fill="#16283e", dash=(2, 8))
        for y in range(GRID_N):
            if y in SKIP_ROWS:
                continue
            p = self.MARGIN + (GRID_N - 1 - y) * self.CELL
            cv.create_line(self.MARGIN, p, far, p, fill="#16283e", dash=(2, 8))

        for x in range(GRID_N):
            for y in range(GRID_N):
                cx, cy = self._center(x, y)
                cv.create_oval(cx - 1.3, cy - 1.3, cx + 1.3, cy + 1.3,
                               fill="#233a55", outline="")

        for rx in SKIP_COLS:
            for ry in SKIP_ROWS:
                cx, cy = self._center(rx, ry)
                _paint_rack(cv, cx, cy, self.CELL)

        for x in range(GRID_N):
            if x in SKIP_COLS:
                continue
            p = self.MARGIN + x * self.CELL
            up = x in TrafficManager.COLS_UP
            _paint_arrow(cv, p, self.MARGIN - 17, "N" if up else "S", "#3d6087")
            _paint_arrow(cv, p, far + 17, "N" if up else "S", "#3d6087")
        for y in range(GRID_N):
            if y in SKIP_ROWS:
                continue
            p = self.MARGIN + (GRID_N - 1 - y) * self.CELL
            right = y in TrafficManager.ROWS_RIGHT
            _paint_arrow(cv, self.MARGIN - 17, p, "E" if right else "W", "#3d6087")
            _paint_arrow(cv, far + 17, p, "E" if right else "W", "#3d6087")

        for hx, hy in sorted(set(DELIVERY_NODES)):
            cx, cy = self._center(hx, hy)
            _paint_drop(cv, cx, cy, self.CELL)

        for px, py in PICKUP_NODES:
            cx, cy = self._center(px, py)
            _paint_pickup(cv, cx, cy, self.CELL)

    # ---------- render ----------
    def _path_points(self, r):
        x, y, h = r.x, r.y, r.heading
        pts = [self._center(x, y)]
        for cmd in r.path_queue:
            if cmd == "F":
                dx, dy = DIR[h]
                x, y = x + dx, y + dy
                pts.append(self._center(x, y))
            elif cmd == "L":
                h = LEFT[h]
            elif cmd == "R":
                h = RIGHT[h]
        return pts

    def _render(self):
        cv = self.canvas
        cv.delete("dyn")

        pulse = 0.5 + 0.5 * math.sin(time.perf_counter() * 4.5)
        for (ox, oy), meta in self.fleet.obstacles.items():
            cx, cy = self._center(ox, oy)
            _paint_obstacle(
                cv, cx, cy, self.CELL,
                pulse if meta.get("auto") else 0.0, tag="dyn",
            )

        if self.show_paths:
            if self._paths_tick != self.fleet.tick:
                cv.delete("paths")
                for r in self.fleet.robots:
                    if not r.path_queue:
                        continue
                    pts = self._path_points(r)
                    if len(pts) > 1:
                        coords = [c for p in pts for c in p]
                        cv.create_line(
                            *coords,
                            fill=_mix(r.color, (226, 236, 248), 0.20),
                            width=1.6, dash=(4, 5), capstyle="round",
                            tags="paths",
                        )
                self._paths_tick = self.fleet.tick

        for r in self.fleet.robots:
            cx, cy = self._center(r.anim_x, r.anim_y)
            _paint_agv(
                cv, cx, cy, r.angle, r.color,
                carrying=r.carrying, waiting=r.waiting,
                label=f"{r.idx + 1:02d}", r=self.CELL * 0.25, tag="dyn",
            )

    # ---------- vòng lặp ----------
    def _loop(self):
        now = time.perf_counter()
        dt = now - self.last_time
        self.last_time = now
        if dt > 0:
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / max(dt, 1e-3))

        if self.running:
            self.acc += dt * 1000.0
            steps = 0
            while self.acc >= self.tick_ms and steps < 4:
                self.acc -= self.tick_ms
                self.fleet.tick_update()
                steps += 1
            self._animate(dt)

        self._render()

        if now - self.last_stats >= 0.15:
            self._update_stats()
            self.last_stats = now

        self.root.after(20, self._loop)

    def _animate(self, dt):
        cells_per_sec = 1000.0 / self.tick_ms
        turn_per_sec = 720.0
        for r in self.fleet.robots:
            dx = r.x - r.anim_x
            dy = r.y - r.anim_y
            dist = math.hypot(dx, dy)
            if dist > 1e-6:
                step = min(dist, cells_per_sec * dt)
                r.anim_x += dx / dist * step
                r.anim_y += dy / dist * step

            target = SCREEN_ANGLE[r.heading]
            diff = (target - r.angle + 180.0) % 360.0 - 180.0
            limit = turn_per_sec * dt
            r.angle += max(-limit, min(limit, diff))

    def _update_stats(self):
        robots = self.fleet.robots
        waiting = sum(
            1 for r in robots if r.path_queue and r.path_queue[0] == "WAIT"
        )
        values = {
            "tick": str(self.fleet.tick),
            "fps": str(int(round(self.fps))),
            "deliver": str(self.fleet.total_delivered),
            "collision": str(self.fleet.collisions),
        }
        for key, text in values.items():
            self.stat_values[key].config(text=text)
        self.stat_values["collision"].config(
            fg=DANGER if (self.fleet.collisions or self.fleet.obstacle_hits) else OK
        )
        self.lbl_wait.config(
            text=(
                f"Nhường đường: {waiting}  ·  Vật cản: {len(self.fleet.obstacles)}"
                f"  ·  Lần né: {self.fleet.replans}"
                f"  ·  Chạm VC: {self.fleet.obstacle_hits}"
                f"  ·  RFID: {self.fleet.rfid_confirmed}"
            )
        )
        minutes = max(1e-9, self.fleet.tick * self.tick_ms / 60000.0)
        avg_ticks = (
            sum(self.fleet.completion_ticks) / len(self.fleet.completion_ticks)
            if self.fleet.completion_ticks else 0.0
        )
        self.lbl_tput.config(
            text=(
                f"Công suất: {self.fleet.total_delivered / minutes:.1f} đơn/phút"
                f"  ·  TG giao TB: {avg_ticks:.1f} nhịp"
            )
        )

        for i, chip in enumerate(self.chips):
            if i < len(robots):
                chip.grid()
                r = robots[i]
                chip.config(
                    highlightbackground=(
                        AMBER if r.waiting else (OK if r.carrying else BORDER)
                    )
                )
            else:
                chip.grid_remove()

        events = list(self.fleet.events)
        for i, lbl in enumerate(self.event_labels):
            text = events[i] if i < len(events) else ""
            lbl.config(text=text, fg=TEXT if i == 0 and text else MUTED)
