# -*- coding: utf-8 -*-
"""Tầng giao diện: các hàm vẽ icon trên canvas tkinter."""

import math

from .theme import AMBER, DANGER, _mix


def _rounded_rect_points(cx, cy, w, h, rad):
    rad = max(0.0, min(rad, w / 2.0, h / 2.0))
    hw, hh = w / 2.0 - rad, h / 2.0 - rad
    pts = []
    for sx, sy, a0 in ((hw, hh, 0), (-hw, hh, 90), (-hw, -hh, 180), (hw, -hh, 270)):
        for i in range(6):
            a = math.radians(a0 + 90.0 * i / 5.0)
            pts.append((cx + sx + rad * math.cos(a), cy + sy + rad * math.sin(a)))
    return pts


def _flatten(pts):
    return [c for p in pts for c in p]


def _paint_agv(cv, cx, cy, angle_deg, color, carrying=False, waiting=False,
               label="", r=12, tag=""):
    kw = {"tags": tag} if tag else {}
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def tp(px, py):
        return cx + px * ca - py * sa, cy + px * sa + py * ca

    def draw_rr(w, h, rad, ox=0.0, oy=0.0, **opts):
        pts = []
        for px, py in _rounded_rect_points(0, 0, w, h, rad):
            x, y = tp(px + ox, py + oy)
            pts.extend((x, y))
        cv.create_polygon(*pts, **kw, **opts)

    if waiting:
        hr = r * 1.75
        cv.create_oval(cx - hr, cy - hr, cx + hr, cy + hr,
                       outline=AMBER, width=2, dash=(3, 3), **kw)

    shadow = []
    for px, py in _rounded_rect_points(0, 0, 2.2 * r, 1.5 * r, 0.34 * r):
        x, y = tp(px, py)
        shadow.extend((x, y + 2.5))
    cv.create_polygon(*shadow, fill="#040a12", outline="", **kw)

    dark = _mix(color, (6, 12, 22), 0.62)

    for sy in (-1, 1):
        draw_rr(1.80 * r, 0.24 * r, 0.10 * r, oy=0.90 * r * sy,
                fill="#0b1726", outline="#06101c", width=1)

    draw_rr(2.00 * r, 1.24 * r, 0.26 * r, fill=color, outline=dark, width=1.6)
    draw_rr(1.44 * r, 0.76 * r, 0.18 * r,
            fill=_mix(color, (255, 255, 255), 0.30), outline="")
    draw_rr(0.16 * r, 0.92 * r, 0.06 * r, ox=0.94 * r,
            fill="#0a1626", outline="#050c16", width=1)

    bx, by = tp(-0.46 * r, 0.0)
    cv.create_oval(bx - 0.16 * r, by - 0.16 * r, bx + 0.16 * r, by + 0.16 * r,
                   fill="#fde68a", outline="#b45309", width=1, **kw)
    for sy in (-1, 1):
        hx, hy = tp(0.80 * r, 0.34 * r * sy)
        hr = 0.075 * r
        cv.create_oval(hx - hr, hy - hr, hx + hr, hy + hr,
                       fill="#e0f7ff", outline="", **kw)

    if carrying:
        draw_rr(0.82 * r, 0.98 * r, 0.10 * r, ox=0.30 * r,
                fill="#f2c14e", outline="#8a5a12", width=1.2)
        x1, y1 = tp(0.30 * r, -0.49 * r)
        x2, y2 = tp(0.30 * r, 0.49 * r)
        cv.create_line(x1, y1, x2, y2, fill="#8a5a12", width=1, **kw)

    if label:
        cv.create_text(cx, cy + r * 1.62, text=label, fill="#7f96b3",
                       font=("Segoe UI", 6, "bold"), **kw)


def _paint_pickup(cv, cx, cy, s):
    t = s * 0.30
    cv.create_polygon(*_flatten(_rounded_rect_points(cx, cy, t * 2, t * 2, t * 0.30)),
                      fill="#2b220e", outline="#f59e0b", width=1.6)
    b = s * 0.115
    cv.create_rectangle(cx - b, cy - b, cx + b, cy + b,
                        fill="#fbbf24", outline="#b45309")
    cv.create_line(cx - b, cy, cx + b, cy, fill="#b45309")
    cv.create_line(cx, cy - b, cx, cy + b, fill="#b45309")


def _paint_drop(cv, cx, cy, s):
    r = s * 0.185
    cv.create_oval(cx - r, cy - r, cx + r, cy + r,
                   fill="#0c2921", outline="#34d399", width=1.5)
    cv.create_line(cx - r * 0.45, cy - r * 0.18, cx, cy + r * 0.30,
                   cx + r * 0.45, cy - r * 0.18,
                   fill="#34d399", width=1.7, capstyle="round", joinstyle="round")
    cv.create_line(cx - r * 0.58, cy + r * 0.52, cx + r * 0.58, cy + r * 0.52,
                   fill="#34d399", width=1.5, capstyle="round")


def _paint_rack(cv, cx, cy, s):
    w = s * 0.84
    cv.create_polygon(*_flatten(_rounded_rect_points(cx, cy, w, w, s * 0.09)),
                      fill="#14253a", outline="#223a57", width=1)
    for i in (-1, 0, 1):
        y = cy + i * w * 0.27
        cv.create_line(cx - w * 0.35, y, cx + w * 0.35, y, fill="#1f3550", width=2)
        for k in (-1, 1):
            x = cx + k * w * 0.22
            cv.create_rectangle(x - 1.5, y - 1.5, x + 1.5, y + 1.5,
                                fill="#2b4562", outline="")


def _paint_arrow(cv, x, y, direction, color):
    if direction == "N":
        pts = (x, y - 5, x - 4, y + 3, x + 4, y + 3)
    elif direction == "S":
        pts = (x, y + 5, x - 4, y - 3, x + 4, y - 3)
    elif direction == "E":
        pts = (x + 5, y, x - 3, y - 4, x - 3, y + 4)
    else:
        pts = (x - 5, y, x + 3, y - 4, x + 3, y + 4)
    cv.create_polygon(*pts, fill=color, outline="")


def _paint_obstacle(cv, cx, cy, s, pulse=0.0, tag=None):
    r = s * 0.30
    if pulse > 0:
        glow = r + pulse * s * 0.10
        cv.create_oval(cx - glow, cy - glow, cx + glow, cy + glow,
                       outline="#7f1d1d", width=1, tags=tag)
    pts = (cx, cy - r, cx + r * 0.94, cy + r * 0.72, cx - r * 0.94, cy + r * 0.72)
    cv.create_polygon(*pts, fill="#3a1212", outline=DANGER, width=1.6, tags=tag)
    cv.create_line(cx, cy - r * 0.28, cx, cy + r * 0.22,
                   fill=DANGER, width=2, capstyle="round", tags=tag)
    cv.create_oval(cx - 1.2, cy + r * 0.40, cx + 1.2, cy + r * 0.40 + 2.4,
                   fill=DANGER, outline="", tags=tag)
