# -*- coding: utf-8 -*-
"""Tầng thuật toán: luật giao thông một chiều trên lưới kho."""

from .config import DELTA_DIR, DIR, SKIP_COLS, SKIP_ROWS

# ============================================================
# LUẬT GIAO THÔNG MỘT CHIỀU (port algorithms/traffic.py)
# ============================================================
class TrafficManager:
    COLS_DOWN = {0, 3, 6, 9}
    COLS_UP = {1, 4, 7, 10}
    ROWS_RIGHT = {0, 3, 6, 9}
    ROWS_LEFT = {1, 4, 7, 10}

    def __init__(self, grid_n, obstacles=()):
        self.grid_n = grid_n
        self.obstacles = set(obstacles)

    def is_valid_move(self, curr_pos, next_pos):
        cx, cy = curr_pos
        nx, ny = next_pos
        if not (0 <= nx < self.grid_n and 0 <= ny < self.grid_n) or next_pos in self.obstacles:
            return False, 0
        direction = DELTA_DIR.get((nx - cx, ny - cy))
        if direction is None:
            return False, 0
        if direction in "NS" and cx in SKIP_COLS:
            return False, 0
        if direction in "EW" and cy in SKIP_ROWS:
            return False, 0
        allowed = {
            "N": cx in self.COLS_UP,
            "S": cx in self.COLS_DOWN,
            "E": cy in self.ROWS_RIGHT,
            "W": cy in self.ROWS_LEFT,
        }
        return (True, 1) if allowed[direction] else (False, 0)

    def get_valid_neighbors(self, cx, cy):
        out = []
        for d, (dx, dy) in DIR.items():
            ok, _ = self.is_valid_move((cx, cy), (cx + dx, cy + dy))
            if ok:
                out.append(((cx + dx, cy + dy), d))
        return out
