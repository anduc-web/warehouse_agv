# -*- coding: utf-8 -*-
"""Tầng mô phỏng: điều phối đội xe, vật cản động và vòng lặp nhịp."""

import random
import time
from collections import deque

from .allocator import PSO_TaskAllocator
from .config import (
    CONFIG_DELIVERY_LOCATIONS,
    DEFAULT_AGVS,
    DELIVERY_NODES,
    DELTA_DIR,
    DIR,
    DROP_TICKS,
    GRID_N,
    LEFT,
    MAX_STUCK,
    OBS_AVOID_TICKS,
    OBS_MAX_AUTO,
    OBS_MAX_TOTAL,
    OBS_SPAWN_MAX,
    OBS_SPAWN_MIN,
    OBS_TTL_MAX,
    OBS_TTL_MIN,
    PALETTE,
    PICK_TICKS,
    RFID_DELIVERY_MAP,
    RIGHT,
    SKIP_COLS,
    SKIP_ROWS,
    STATION_KEYS,
    UI_TICK_MS,
)
from .planner import CooperativePlanner
from .robot import AGV
from .traffic import TrafficManager

# ============================================================
# ĐIỀU PHỐI ĐỘI XE (rút gọn từ FleetManager)
# ============================================================
class Fleet:
    def __init__(self, count=DEFAULT_AGVS, auto_obstacles=True, seed=None):
        if seed is not None:
            random.seed(seed)
        self.traffic = TrafficManager(GRID_N)
        self.planner = CooperativePlanner(GRID_N, self.traffic)
        self.robots = []
        self.tick = 0
        self.total_delivered = 0
        self.collisions = 0
        self.events = deque(maxlen=14)
        self.obstacles = {}            # (x, y) -> {"auto": bool, "born": float, "expire": int}
        self.planner.obstacles = self.obstacles
        self.auto_mode = bool(auto_obstacles)
        self.next_spawn_tick = 12
        self.replans = 0
        self.obstacle_hits = 0
        # ---- thống kê phục vụ báo cáo / benchmark ----
        self.obstacles_spawned = 0
        self.max_obstacles = 0
        self.peak_waiting = 0
        self.total_wait_ticks = 0
        self.completion_ticks = []     # thời gian hoàn thành từng đơn (nhịp)
        self.rfid_confirmed = 0
        self.rfid_mismatch = 0
        self.rfid_log = []             # {"tick", "robot", "uid", "coord", "logical_id"}
        self.spawn(count)

    # ---------- khởi tạo ----------
    def spawn(self, count):
        self.robots = []
        self.tick = 0
        self.total_delivered = 0
        self.collisions = 0
        self.events.clear()
        self.planner.reservations.clear()
        self.obstacles.clear()
        self.planner.avoid = None
        self.next_spawn_tick = 12
        self.replans = 0
        self.obstacle_hits = 0
        self.obstacles_spawned = 0
        self.max_obstacles = 0
        self.peak_waiting = 0
        self.total_wait_ticks = 0
        self.completion_ticks = []
        self.rfid_confirmed = 0
        self.rfid_mismatch = 0
        self.rfid_log = []

        cells = [
            (x, y)
            for x in range(GRID_N)
            for y in range(GRID_N)
            if not (x in SKIP_COLS and y in SKIP_ROWS)
        ]
        random.shuffle(cells)

        for i in range(min(count, len(cells))):
            x, y = cells[i]
            heading = self._default_heading(x, y)
            self.robots.append(AGV(i, f"AGV-{i + 1:02d}", PALETTE[i % len(PALETTE)], x, y, heading))

    def _default_heading(self, x, y):
        if x in TrafficManager.COLS_UP:
            return "N"
        if x in TrafficManager.COLS_DOWN:
            return "S"
        if y in TrafficManager.ROWS_RIGHT:
            return "E"
        if y in TrafficManager.ROWS_LEFT:
            return "W"
        return "N"

    # ---------- vật cản động ----------
    def has_obstacle(self, x, y):
        return (x, y) in self.obstacles

    def can_place_obstacle(self, x, y):
        if not (0 <= x < GRID_N and 0 <= y < GRID_N):
            return False
        if x in SKIP_COLS and y in SKIP_ROWS:
            return False           # ô kệ hàng
        if (x, y) in self.obstacles or (x, y) in STATION_KEYS:
            return False
        return not any((r.x, r.y) == (x, y) for r in self.robots)

    def add_obstacle(self, x, y, auto=False):
        if not self.can_place_obstacle(x, y):
            return False
        self.obstacles[(x, y)] = {
            "auto": bool(auto),
            "born": time.perf_counter(),
            "expire": self.tick + random.randint(OBS_TTL_MIN, OBS_TTL_MAX) if auto else None,
        }
        self.events.appendleft(f"t={self.tick}  Vật cản xuất hiện tại {x, y}")
        self.obstacles_spawned += 1
        self._invalidate_plans_at(x, y)
        return True

    def remove_obstacle(self, x, y):
        if self.obstacles.pop((x, y), None) is None:
            return False
        self.events.appendleft(f"t={self.tick}  Vật cản tại {x, y} đã được gỡ")
        return True

    def toggle_obstacle(self, x, y):
        if (x, y) in self.obstacles:
            self.remove_obstacle(x, y)
            return "removed"
        return "placed" if self.add_obstacle(x, y, auto=False) else "invalid"

    def clear_obstacles(self):
        if not self.obstacles:
            return
        self.obstacles.clear()
        self.events.appendleft(f"t={self.tick}  Đã xóa toàn bộ vật cản")

    def _plan_cells(self, r, limit):
        x, y, h = r.x, r.y, r.heading
        out = []
        for cmd in r.path_queue:
            if len(out) >= limit:
                break
            if cmd == "F":
                dx, dy = DIR[h]
                x, y = x + dx, y + dy
                out.append((x, y))
            elif cmd == "L":
                h = LEFT[h]
            elif cmd == "R":
                h = RIGHT[h]
        return out

    def _plan_crosses(self, r, ox, oy):
        x, y, h = r.x, r.y, r.heading
        for cmd in r.path_queue:
            if cmd == "F":
                dx, dy = DIR[h]
                x, y = x + dx, y + dy
                if (x, y) == (ox, oy):
                    return True
            elif cmd == "L":
                h = LEFT[h]
            elif cmd == "R":
                h = RIGHT[h]
        return False

    def _invalidate_plans_at(self, ox, oy):
        for r in self.robots:
            if not r.path_queue or not self._plan_crosses(r, ox, oy):
                continue
            r.path_queue.clear()
            self.planner.clear_reservation(r.name, self.tick, (r.x, r.y))
            self.replans += 1
            r.replan_count += 1
            self.events.appendleft(
                f"t={self.tick}  {r.name} gặp vật cản tại {(ox, oy)} -> tìm đường mới"
            )

    def _spawn_auto_obstacle(self):
        order = list(self.robots)
        random.shuffle(order)
        for r in order:
            cells = self._plan_cells(r, 4)
            if len(cells) < 3:
                continue
            x, y = cells[random.randint(1, min(3, len(cells) - 1))]
            if self.can_place_obstacle(x, y):
                return self.add_obstacle(x, y, auto=True)
        for _ in range(60):
            x = random.randrange(GRID_N)
            y = random.randrange(GRID_N)
            if self.can_place_obstacle(x, y):
                return self.add_obstacle(x, y, auto=True)
        return False

    def _update_obstacles(self, t):
        if self.auto_mode and t >= self.next_spawn_tick:
            self.next_spawn_tick = t + random.randint(OBS_SPAWN_MIN, OBS_SPAWN_MAX)
            auto_count = sum(1 for o in self.obstacles.values() if o["auto"])
            if auto_count < OBS_MAX_AUTO and len(self.obstacles) < OBS_MAX_TOTAL:
                self._spawn_auto_obstacle()
        for pos, o in list(self.obstacles.items()):
            if o["expire"] is not None and t >= o["expire"]:
                del self.obstacles[pos]

    # ---------- vòng lặp logic ----------
    def tick_update(self):
        self.tick += 1
        t = self.tick
        self.planner.clear_old_reservations(t - 2)
        self._update_obstacles(t)
        self.max_obstacles = max(self.max_obstacles, len(self.obstacles))

        for r in self.robots:
            self.planner.reservations[(r.x, r.y, t)] = r.name
            self.planner.reservations[(r.x, r.y, t + 1)] = r.name

        order = sorted(self.robots, key=lambda r: (0 if r.state == "TO_DROP" else 1, r.idx))
        for r in order:
            self._step(r, t)

        waiting = sum(1 for r in self.robots if r.waiting)
        self.peak_waiting = max(self.peak_waiting, waiting)
        self.total_wait_ticks += waiting
        for r in self.robots:
            if r.waiting:
                r.waited_ticks += 1

        self._check_collisions()

    def _step(self, r, t):
        r.waiting = False

        if r.last_position == (r.x, r.y):
            r.stuck += 1
        else:
            r.stuck = 0
            r.last_position = (r.x, r.y)

        if r.wait_timer > 0:
            for k in range(r.wait_timer + 2):
                self.planner.reservations[(r.x, r.y, t + k)] = r.name
            r.wait_timer -= 1
            return

        if r.stuck >= MAX_STUCK and r.path_queue:
            r.path_queue.clear()
            self.planner.clear_reservation(r.name, t, (r.x, r.y))
            r.stuck = 0   # mở lại chu kỳ kẹt để lộ trình mới còn cơ hội chạy

        if r.path_queue:
            if r.target_node and (r.x, r.y) == r.target_node:
                r.path_queue.clear()
                self.planner.clear_reservation(r.name, t, (r.x, r.y))
            else:
                cmd = r.path_queue[0]
                dx, dy = DIR[r.heading]
                if cmd == "F" and self.has_obstacle(r.x + dx, r.y + dy):
                    # vật cản chắn ngay ô kế tiếp: hủy lộ trình để máy trạng thái tìm lại
                    r.path_queue.clear()
                    self.planner.clear_reservation(r.name, t, (r.x, r.y))
                    self.replans += 1
                    r.replan_count += 1
                    self.events.appendleft(
                        f"t={self.tick}  {r.name} gặp vật cản tại {(r.x + dx, r.y + dy)} -> tìm đường mới"
                    )
                else:
                    r.path_queue.pop(0)
                    if cmd == "WAIT":
                        r.waiting = True
                        for k in range(3):
                            self.planner.reservations[(r.x, r.y, t + k)] = r.name
                    else:
                        self._execute(r, cmd, t)
                    return

        # ---------- máy trạng thái ----------
        if r.state == "IDLE":
            pickup, logical_id = PSO_TaskAllocator(
                (r.x, r.y, r.heading), self.robots, self.planner, r.name
            ).run()
            r.begin_job(self.tick)
            r.target_node = pickup
            r.logical_id = logical_id
            r.current_pickup = pickup
            if (r.x, r.y) == pickup:
                self._begin_pick(r, pickup)
            elif self._plan(r, pickup):
                r.state = "TO_PICKUP"
            else:
                self._hold(r, t)

        elif r.state == "TO_PICKUP":
            if (r.x, r.y) == r.target_node:
                self._begin_pick(r, r.target_node)
            elif not self._plan(r, r.target_node):
                if not self._try_escape(r, t):
                    self._hold(r, t)

        elif r.state == "PICKING":
            node = self._resolve_delivery(r.logical_id, r)
            r.target_node = node
            r.carrying = True
            r.state = "TO_DROP"
            if not self._plan(r, node):
                self._hold(r, t)

        elif r.state == "TO_DROP":
            if (r.x, r.y) == r.target_node:
                r.state = "DROPPING"
                r.wait_timer = DROP_TICKS
            elif not self._plan(r, r.target_node):
                if not self._try_escape(r, t):
                    self._hold(r, t)

        elif r.state == "DROPPING":
            # Xác nhận giao hàng bằng RFID (mô phỏng quét thẻ tại ô giao)
            uid, rfid_info = self._scan_rfid(r.target_node)
            r.rfid_uid, r.rfid_ok = uid, bool(rfid_info)
            if rfid_info:
                self.rfid_confirmed += 1
                self.rfid_log.append({
                    "tick": self.tick,
                    "robot": r.name,
                    "uid": uid,
                    "coord": rfid_info["coord"],
                    "logical_id": r.logical_id,
                })
            else:
                self.rfid_mismatch += 1

            r.delivered += 1
            self.total_delivered += 1
            self.completion_ticks.append(r.complete_job(self.tick))
            self.events.appendleft(
                f"t={self.tick}  {r.name} giao đơn {r.logical_id:02d} tại {r.target_node}"
                + (f"  RFID={uid}" if uid else "  RFID=--")
            )
            r.state = "IDLE"
            r.target_node = None
            r.logical_id = None
            r.current_pickup = None
            r.carrying = False
            self.planner.clear_reservation(r.name, t, (r.x, r.y))

    def _begin_pick(self, r, pickup):
        r.state = "PICKING"
        r.wait_timer = PICK_TICKS
        self.events.appendleft(f"t={self.tick}  {r.name} nhận hàng tại {pickup}")

    # ---------- lập kế hoạch ----------
    def _plan(self, r, goal):
        self.planner.clear_reservation(r.name, self.tick, (r.x, r.y))
        avoid = r.avoid if r.avoid and r.avoid[1] > self.tick and r.avoid[0] != tuple(goal) else None
        self.planner.avoid = avoid
        path, states = self.planner.find_path_space_time(
            (r.x, r.y, r.heading), goal, self.tick, r.name
        )
        if path is None and avoid is not None:
            self.planner.avoid = None   # đường vòng bí thì chấp nhận chờ như cũ
            path, states = self.planner.find_path_space_time(
                (r.x, r.y, r.heading), goal, self.tick, r.name
            )
        self.planner.avoid = None
        if path is None:
            for k in range(2):
                self.planner.reservations[(r.x, r.y, self.tick + k)] = r.name
            r.plan_fails += 1
            return False
        r.plan_fails = 0
        r.avoid = None
        r.path_queue = path
        self.planner.reserve_path(
            r.name, states, (r.x, r.y, r.heading, self.tick)
        )
        return True

    def _hold(self, r, t):
        # lùi dần nhịp thử lại khi không tìm được đường, tránh quét A* lại mỗi nhịp
        wait = max(1, min(OBS_AVOID_TICKS, r.plan_fails or 1))
        r.path_queue = ["WAIT"] * wait
        for k in range(wait + 2):
            self.planner.reservations[(r.x, r.y, t + k)] = r.name

    # ---------- RFID / thống kê ----------
    @staticmethod
    def _scan_rfid(coord):
        """Mô phỏng quét thẻ RFID tại ô giao; trả về (uid, info)."""
        for uid, info in RFID_DELIVERY_MAP.items():
            if info["coord"] == coord:
                return uid, info
        return None, None

    def metrics(self, tick_ms=UI_TICK_MS):
        """Tổng hợp chỉ số phục vụ benchmark và báo cáo."""
        n = len(self.robots)
        avg_ticks = (
            sum(self.completion_ticks) / len(self.completion_ticks)
            if self.completion_ticks else 0.0
        )
        sim_minutes = self.tick * tick_ms / 60000.0
        return {
            "robots": n,
            "ticks": self.tick,
            "delivered": self.total_delivered,
            "throughput_1000": (1000.0 * self.total_delivered / self.tick) if self.tick else 0.0,
            "throughput_min": (self.total_delivered / sim_minutes) if sim_minutes else 0.0,
            "avg_delivery_ticks": avg_ticks,
            "collisions": self.collisions,
            "obstacle_hits": self.obstacle_hits,
            "replans": self.replans,
            "obstacles_spawned": self.obstacles_spawned,
            "max_obstacles": self.max_obstacles,
            "peak_waiting": self.peak_waiting,
            "total_wait_ticks": self.total_wait_ticks,
            "rfid_confirmed": self.rfid_confirmed,
            "rfid_mismatch": self.rfid_mismatch,
            "completion_samples": len(self.completion_ticks),
            "per_robot": [
                {
                    "name": r.name,
                    "delivered": r.delivered,
                    "waited": r.waited_ticks,
                    "replans": r.replan_count,
                }
                for r in self.robots
            ],
        }

    def _resolve_delivery(self, logical_id, robot):
        candidates = CONFIG_DELIVERY_LOCATIONS.get(logical_id) or DELIVERY_NODES
        occupied = set()
        for other in self.robots:
            if other is robot:
                continue
            occupied.add((other.x, other.y))
            if other.target_node:
                occupied.add(other.target_node)
        available = [p for p in candidates if p not in occupied and not self.has_obstacle(*p)]
        if not available:
            available = [p for p in candidates if not self.has_obstacle(*p)] or candidates
        return min(
            available,
            key=lambda p: self.planner.get_heuristic((robot.x, robot.y, robot.heading), p),
        )

    def _try_escape(self, r, t):
        if r.stuck < 10:
            return False
        if r.target_node and abs(r.x - r.target_node[0]) + abs(r.y - r.target_node[1]) <= 2:
            return False

        moves = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        random.shuffle(moves)
        for dx, dy in moves:
            nx, ny = r.x + dx, r.y + dy
            allowed, _ = self.traffic.is_valid_move((r.x, r.y), (nx, ny))
            if not allowed:
                continue
            if self.has_obstacle(nx, ny):
                continue
            if any(o is not r and (o.x, o.y) == (nx, ny) for o in self.robots):
                continue
            if not self.planner.is_free(nx, ny, t + 1, r.name):
                continue

            want = DELTA_DIR[(dx, dy)]
            turns = self._turn_commands(r.heading, want)
            cmds = turns + ["F"]
            r.path_queue = cmds
            self.planner.clear_reservation(r.name, t, (r.x, r.y))
            tt = t
            for _ in turns:
                self.planner.reservations[(r.x, r.y, tt)] = r.name
                tt += 1
            self.planner.reservations[(nx, ny, tt)] = r.name
            r.stuck = 0
            return True
        return False

    @staticmethod
    def _turn_commands(cur, want):
        if cur == want:
            return []
        if LEFT[cur] == want:
            return ["L"]
        if RIGHT[cur] == want:
            return ["R"]
        return ["L", "L"]

    # ---------- thực thi lệnh (port robot_proxy.py) ----------
    def _execute(self, r, cmd, t):
        if cmd == "F":
            dx, dy = DIR[r.heading]
            nx, ny = r.x + dx, r.y + dy

            allowed, _ = self.traffic.is_valid_move((r.x, r.y), (nx, ny))
            if not allowed:
                r.path_queue.clear()
                self._hold(r, t)
                return

            if self.has_obstacle(nx, ny):
                r.path_queue.clear()
                self.planner.clear_reservation(r.name, t, (r.x, r.y))
                self.replans += 1
                r.replan_count += 1
                self.events.appendleft(
                    f"t={self.tick}  {r.name} gặp vật cản tại {(nx, ny)} -> tìm đường mới"
                )
                self._hold(r, t)
                return

            blocker = next(
                (o for o in self.robots if o is not r and (o.x, o.y) == (nx, ny)),
                None,
            )
            if blocker is not None:
                self.planner.clear_reservation(r.name, t, (r.x, r.y))
                for k in range(4):
                    self.planner.reservations[(r.x, r.y, t + k)] = r.name
                r.waiting = True
                if blocker.wait_timer > 0:
                    # xe trước đang nhận/giao hàng: chờ đúng nhịp rồi đi tiếp
                    r.path_queue.insert(0, "F")
                    wait_for = max(2, min(blocker.wait_timer + 2, 20))
                    for _ in range(wait_for):
                        r.path_queue.insert(0, "WAIT")
                    return
                # xe trước đang kẹt: đánh dấu ô đó để nhịp sau A* vòng qua
                r.path_queue.clear()
                r.avoid = ((nx, ny), t + OBS_AVOID_TICKS)
                return

            r.x, r.y = nx, ny
            self.planner.reservations[(r.x, r.y, t)] = r.name
            self.planner.reservations[(r.x, r.y, t + 1)] = r.name

        elif cmd in ("L", "R"):
            r.heading = (LEFT if cmd == "L" else RIGHT)[r.heading]
            self.planner.reservations[(r.x, r.y, t)] = r.name
            self.planner.reservations[(r.x, r.y, t + 1)] = r.name

    def _check_collisions(self):
        seen = {}
        for r in self.robots:
            seen[(r.x, r.y)] = seen.get((r.x, r.y), 0) + 1
            if self.has_obstacle(r.x, r.y):
                self.obstacle_hits += 1
        self.collisions += sum(c - 1 for c in seen.values() if c > 1)
