# -*- coding: utf-8 -*-
"""Tầng giao diện: bảng màu và tiện ích pha màu."""

# ============================================================
# BẢNG MÀU
# ============================================================
BG = "#070e18"
PANEL = "#0b1626"
CARD = "#101e32"
CARD2 = "#0b1728"
BORDER = "#1d3149"
TEXT = "#e8eef7"
MUTED = "#8aa0bb"
ACCENT = "#2dd4bf"
ACCENT2 = "#38bdf8"
OK = "#4ade80"
AMBER = "#fbbf24"
DANGER = "#f87171"
MAP_BG = "#0a1626"
LANE = "#101f33"


def _mix(hex_color, target, amount):
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    tr, tg, tb = target
    return "#%02x%02x%02x" % (
        int(r + (tr - r) * amount),
        int(g + (tg - g) * amount),
        int(b + (tb - b) * amount),
    )
