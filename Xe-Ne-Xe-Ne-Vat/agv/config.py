# -*- coding: utf-8 -*-
"""Tầng cấu hình: bản đồ kho, hằng số mô phỏng, tham số vật cản."""

# ============================================================
# CẤU HÌNH BẢN ĐỒ (port từ config/settings.py)
# ============================================================
GRID_N = 11
SKIP_COLS = {2, 5, 8}
SKIP_ROWS = {2, 5, 8}

PICKUP_NODES = [(0, 0), (3, 0), (6, 0), (9, 0), (1, 10), (4, 10), (7, 10), (10, 10)]

CONFIG_DELIVERY_LOCATIONS = {
    1: [(2, 1), (8, 4), (2, 7)],
    2: [(1, 2), (9, 5), (1, 8)],
    3: [(3, 2), (7, 5), (3, 8)],
    4: [(2, 3), (8, 6), (2, 9)],
    5: [(5, 1), (5, 4), (5, 7)],
    6: [(4, 2), (6, 5), (4, 8)],
    7: [(6, 2), (4, 5), (6, 8)],
    8: [(5, 3), (5, 6), (5, 9)],
    9: [(8, 1), (2, 4), (8, 7)],
    10: [(7, 2), (3, 5), (7, 8)],
    11: [(9, 2), (1, 5), (9, 8)],
    12: [(8, 3), (2, 6), (8, 9)],
}
DELIVERY_NODES = [pos for locs in CONFIG_DELIVERY_LOCATIONS.values() for pos in locs]

# ============================================================
# RFID XÁC NHẬN GIAO HÀNG (port từ config/settings.py)
# 36 ô giao ứng với 36 thẻ. Trong mô phỏng, mỗi ô có một UID
# cố định; khi xe DROPPING tại ô, hệ thống "quét" UID để xác nhận.
# ============================================================
RFID_DELIVERY_MAP = {}
_rfid_cell = 1
for _logical_id in sorted(CONFIG_DELIVERY_LOCATIONS):
    for _coord in CONFIG_DELIVERY_LOCATIONS[_logical_id]:
        RFID_DELIVERY_MAP[f"RFID-{_rfid_cell:02d}"] = {
            "cell": _rfid_cell,
            "coord": _coord,
            "address": _logical_id,
            "name": f"Ô giao {_rfid_cell}",
        }
        _rfid_cell += 1

DIR = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}
DELTA_DIR = {(0, 1): "N", (1, 0): "E", (0, -1): "S", (-1, 0): "W"}
LEFT = {"N": "W", "W": "S", "S": "E", "E": "N"}
RIGHT = {"N": "E", "E": "S", "S": "W", "W": "N"}
SCREEN_ANGLE = {"E": 0.0, "S": 90.0, "W": 180.0, "N": -90.0}

DEFAULT_AGVS = 8
MAX_AGVS = 16
PICK_TICKS = 6
DROP_TICKS = 6
MAX_STUCK = 60

STATE_LABEL = {
    "IDLE": "Chờ việc",
    "TO_PICKUP": "Tới trạm nhận",
    "PICKING": "Đang nhận hàng",
    "TO_DROP": "Đang giao hàng",
    "DROPPING": "Đang xếp dỡ",
}

PALETTE = [
    "#38bdf8", "#f472b6", "#a3e635", "#fbbf24", "#c084fc", "#fb7185",
    "#34d399", "#fb923c", "#60a5fa", "#e879f9", "#4ade80", "#facc15",
    "#f87171", "#2dd4bf", "#a78bfa", "#fda4af",
]

# ---- vật cản động ----
STATION_KEYS = set(PICKUP_NODES) | set(DELIVERY_NODES)
OBS_MAX_AUTO = 5          # số vật cản tự động tối đa cùng lúc
OBS_MAX_TOTAL = 9         # tổng vật cản tối đa (tự động + thủ công)
OBS_TTL_MIN = 80          # tuổi thọ tối thiểu của vật cản tự động (nhịp)
OBS_TTL_MAX = 150
OBS_SPAWN_MIN = 18        # khoảng cách giữa hai lần xuất hiện (nhịp)
OBS_SPAWN_MAX = 42
OBS_AVOID_TICKS = 6       # số nhịp ép xe vòng qua ô đang bị xe khác chiếm
ASTAR_MAX_EXPAND = 6000   # trần số nút A* mở rộng cho một lần tìm đường

HINT_AUTO = "TỰ ĐỘNG: vật cản xuất hiện ngẫu nhiên và tự hết hạn."
HINT_MANUAL = "THỦ CÔNG: nhấp lên ô trống để đặt / gỡ vật cản."

# ============================================================
# BENCHMARK
# ============================================================
BENCHMARK_TICKS = 3000          # số nhịp mặc định cho một lần đo
BENCHMARK_COUNTS = (4, 8, 12, 16)
BENCHMARK_SEEDS = (11, 23, 37)
UI_TICK_MS = 110                # 1 nhịp ≈ 110 ms ở giao diện mặc định
