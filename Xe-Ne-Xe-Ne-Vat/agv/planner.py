# -*- coding: utf-8 -*-
"""Tầng thuật toán: Cooperative A* không gian - thời gian + bảng đặt chỗ."""

import heapq
from collections import deque

from .config import ASTAR_MAX_EXPAND, DIR, LEFT, RIGHT

# ============================================================
# COOPERATIVE A* (port algorithms/coop_astar.py)
# ============================================================
class CooperativePlanner:
    def __init__(self, grid_n, traffic_mgr):
        self.grid_n = grid_n
        self.traffic_mgr = traffic_mgr
        self.reservations = {}          # (x, y, tick) -> tên xe
        self.bfs_cache = {}
        self.obstacles = None           # set/dict (x, y) do Fleet gắn vào
        self.avoid = None               # ((x, y), until): ô đang bị xe khác chiếm
        self.all_nodes = [(x, y) for x in range(grid_n) for y in range(grid_n)]
        self.precompute_all_pairs()

    def precompute_all_pairs(self):
        for node in self.all_nodes:
            self._bfs_from_source(node)

    def _bfs_from_source(self, start):
        q = deque([(start, 0)])
        seen = {start}
        while q:
            (cx, cy), dist = q.popleft()
            self.bfs_cache[(start, (cx, cy))] = dist
            for nxt, _ in self.traffic_mgr.get_valid_neighbors(cx, cy):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append((nxt, dist + 1))
        for target in self.all_nodes:
            self.bfs_cache.setdefault((start, target), 9999)

    def get_heuristic(self, start_pose, target_xy):
        sx, sy = start_pose[0], start_pose[1]
        return self.bfs_cache.get(
            ((sx, sy), target_xy),
            abs(sx - target_xy[0]) + abs(sy - target_xy[1]),
        )

    def is_free(self, x, y, t, robot_name):
        owner = self.reservations.get((x, y, t))
        return owner is None or owner == robot_name

    def blocked(self, x, y):
        return self.obstacles is not None and (x, y) in self.obstacles

    def reachable(self, start, target):
        """BFS ngược trên luật một chiều (bỏ qua thời gian) để loại sớm đích bị vật cản cắt rời."""
        if start == target:
            return True
        seen = {target}
        q = deque([target])
        while q:
            cx, cy = q.popleft()
            for d, (dx, dy) in DIR.items():
                px, py = cx - dx, cy - dy
                if not (0 <= px < self.grid_n and 0 <= py < self.grid_n):
                    continue
                if (px, py) in seen or self.blocked(px, py):
                    continue
                ok, _ = self.traffic_mgr.is_valid_move((px, py), (cx, cy))
                if not ok:
                    continue
                if (px, py) == start:
                    return True
                seen.add((px, py))
                q.append((px, py))
        return False

    def clear_reservation(self, robot_name, keep_time=None, keep_pos=None):
        for key in [k for k, owner in self.reservations.items() if owner == robot_name]:
            if keep_time is not None and keep_pos is not None:
                if key[0] == keep_pos[0] and key[1] == keep_pos[1] and key[2] >= keep_time:
                    continue
            del self.reservations[key]

    def clear_old_reservations(self, current_time):
        for key in [k for k in self.reservations if k[2] < current_time]:
            del self.reservations[key]

    def reserve_path(self, robot_name, path_states, start_pos=None):
        if start_pos:
            sx, sy, _, st = start_pos
            self.reservations[(sx, sy, st)] = robot_name
        for (x, y, _h, t) in path_states:
            self.reservations[(x, y, t)] = robot_name
        if path_states:
            last_x, last_y, _, last_t = path_states[-1]
            for i in range(1, 3):
                self.reservations[(last_x, last_y, last_t + i)] = robot_name

    def find_path_space_time(self, start_pose, target_xy, current_time, robot_name, max_depth=170):
        sx, sy, sh = start_pose
        if self.get_heuristic((sx, sy), target_xy) >= 9999:
            return None, None
        if self.blocked(*target_xy):
            return None, None
        if not self.reachable((sx, sy), target_xy):
            return None, None

        counter = 0
        expanded = 0
        heap = [(0, 0, counter, sx, sy, sh, current_time, (), ())]
        visited = {}
        avoid = self.avoid if self.avoid and self.avoid[1] > current_time else None

        while heap:
            _f, g, _c, cx, cy, ch, ct, path, states = heapq.heappop(heap)
            if g > max_depth:
                continue
            expanded += 1
            if expanded > ASTAR_MAX_EXPAND:
                return None, None

            if (cx, cy) == target_xy:
                if all(self.is_free(cx, cy, ct + i, robot_name) for i in range(1, 5)):
                    return list(path), list(states)

            key = (cx, cy, ch, ct)
            if visited.get(key, 1e9) <= g:
                continue
            visited[key] = g

            # Tiến thẳng
            dx, dy = DIR[ch]
            nx, ny = cx + dx, cy + dy
            allowed, penalty = self.traffic_mgr.is_valid_move((cx, cy), (nx, ny))
            if (allowed
                    and not self.blocked(nx, ny)
                    and not (avoid and (nx, ny) == avoid[0] and ct + 1 < avoid[1])
                    and self.is_free(nx, ny, ct + 1, robot_name)):
                ng = g + penalty
                counter += 1
                heapq.heappush(
                    heap,
                    (ng + self.get_heuristic((nx, ny), target_xy), ng, counter,
                     nx, ny, ch, ct + 1,
                     path + ("F",), states + ((nx, ny, ch, ct + 1),)),
                )

            # Xoay tại chỗ (tốn 1 nhịp)
            for cmd, next_h in (("L", LEFT[ch]), ("R", RIGHT[ch])):
                if self.is_free(cx, cy, ct + 1, robot_name):
                    ng = g + 1
                    counter += 1
                    heapq.heappush(
                        heap,
                        (ng + self.get_heuristic((cx, cy), target_xy), ng, counter,
                         cx, cy, next_h, ct + 1,
                         path + (cmd,), states + ((cx, cy, next_h, ct + 1),)),
                    )

            # Chờ (bị phạt nhẹ để ưu tiên di chuyển)
            if self.is_free(cx, cy, ct + 1, robot_name):
                ng = g + 1
                counter += 1
                heapq.heappush(
                    heap,
                    (ng + self.get_heuristic((cx, cy), target_xy) + 0.5, ng, counter,
                     cx, cy, ch, ct + 1,
                     path + ("WAIT",), states + ((cx, cy, ch, ct + 1),)),
                )

        return None, None
