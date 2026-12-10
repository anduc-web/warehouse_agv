# -*- coding: utf-8 -*-
"""Tầng kiểm thử: chạy mô phỏng không cần giao diện."""

import time

from .config import DEFAULT_AGVS, GRID_N, PICKUP_NODES, STATE_LABEL
from .fleet import Fleet
from .utils import _utf8_stdout

# ============================================================
# CHẾ ĐỘ KIỂM THỬ (không cần giao diện)
# ============================================================
def run_headless(ticks, count=DEFAULT_AGVS, auto_obstacles=True, seed=None, verbose=True):
    _utf8_stdout()
    fleet = Fleet(count, auto_obstacles=auto_obstacles, seed=seed)
    max_obstacles = 0
    start = time.perf_counter()
    for _ in range(ticks):
        fleet.tick_update()
        max_obstacles = max(max_obstacles, len(fleet.obstacles))
    elapsed = time.perf_counter() - start

    states = {}
    for r in fleet.robots:
        states[r.state] = states.get(r.state, 0) + 1
    states_text = ", ".join(f"{STATE_LABEL.get(k, k)} {v}" for k, v in sorted(states.items()))

    m = fleet.metrics()
    if verbose:
        print(f"Số xe AGV       : {count}")
        print(f"Số nhịp         : {ticks}")
        print(f"Vật cản         : {'bật' if auto_obstacles else 'tắt'}  (seed={seed})")
        print(f"Thời gian       : {elapsed:.2f}s  ({ticks / elapsed:.0f} nhịp/s)")
        print(f"Đơn đã giao     : {m['delivered']}")
        print(f"Va chạm         : {m['collisions']}")
        print(f"Chạm vật cản    : {m['obstacle_hits']}")
        print(f"Lộ trình lập lại: {m['replans']}")
        print(f"Vật cản tối đa  : {max_obstacles}  (còn lại {len(fleet.obstacles)})")
        print(f"RFID xác nhận   : {m['rfid_confirmed']}  (lệch: {m['rfid_mismatch']})")
        print(f"TG giao TB      : {m['avg_delivery_ticks']:.1f} nhịp/đơn")
        print(f"Xe đã giao hàng : {sum(1 for r in fleet.robots if r.delivered > 0)}/{count}")
        print(f"Trạng thái cuối : {states_text}")

    assert fleet.collisions == 0, "Phát hiện va chạm!"
    assert fleet.obstacle_hits == 0, "Xe đã chạy vào vật cản!"
    assert fleet.total_delivered > 0, "Không có xe nào giao được hàng!"
    if auto_obstacles:
        assert max_obstacles > 0, "Không có vật cản tự động nào xuất hiện!"

    free = next(
        ((x, y) for x in range(GRID_N) for y in range(GRID_N)
         if fleet.can_place_obstacle(x, y)),
        None,
    )
    assert free is not None, "Không còn ô trống để kiểm thử đặt vật cản!"
    assert fleet.toggle_obstacle(*free) == "placed"
    assert fleet.has_obstacle(*free)
    assert fleet.toggle_obstacle(*free) == "removed"
    assert not fleet.has_obstacle(*free)
    assert fleet.toggle_obstacle(*PICKUP_NODES[0]) == "invalid", \
        "Không được đặt vật cản lên trạm nhận hàng!"
    if verbose:
        print("Đặt/gỡ vật cản thủ công: OK")
        print("OK")
    return fleet
