# -*- coding: utf-8 -*-
"""Tầng thuật toán: PSO chọn trạm nhận hàng cho từng xe."""

import random

from .config import CONFIG_DELIVERY_LOCATIONS, PICKUP_NODES

# ============================================================
# PSO CHỌN TRẠM NHẬN HÀNG (port algorithms/pso_allocator.py)
# ============================================================
class PSO_TaskAllocator:
    def __init__(self, start_pose, robots, planner, caller_name=None):
        self.robots = robots
        self.planner = planner
        self.start_pos = start_pose
        self.caller_name = caller_name
        self.pickup_options = PICKUP_NODES
        self.logical_ids = list(CONFIG_DELIVERY_LOCATIONS.keys())
        self.scenarios = [
            {"pickup": p, "logical_id": random.choice(self.logical_ids)}
            for p in self.pickup_options
        ]
        self.num_particles = 10
        self.iterations = 4
        self.w, self.c1, self.c2 = 0.5, 1.5, 1.5
        self.min_val = 0
        self.max_val = len(self.pickup_options) - 0.01
        self.particles = [
            {
                "pos": random.uniform(self.min_val, self.max_val),
                "vel": random.uniform(-1, 1),
                "best_pos": 0.0,
                "best_cost": float("inf"),
            }
            for _ in range(self.num_particles)
        ]
        for p in self.particles:
            p["best_pos"] = p["pos"]
        self.global_best_pos = self.particles[0]["pos"]
        self.global_best_cost = float("inf")
        self.cost_cache = {}

    def calculate_fitness(self, float_index):
        idx = max(0, min(int(float_index), len(self.pickup_options) - 1))
        if idx in self.cost_cache:
            return self.cost_cache[idx]

        pickup = self.scenarios[idx]["pickup"]
        logical_id = self.scenarios[idx]["logical_id"]

        penalty = 0
        for r in self.robots:
            if r.name == self.caller_name:
                continue
            if (r.x, r.y) == pickup:
                penalty = 99999
                break
            if r.target_node == pickup and r.state in ("TO_PICKUP", "PICKING"):
                penalty = 99999
                break

        path1 = self.planner.get_heuristic(self.start_pos, pickup)
        path2 = min(
            self.planner.get_heuristic((pickup[0], pickup[1], "N"), pos)
            for pos in CONFIG_DELIVERY_LOCATIONS[logical_id]
        )
        cost = path1 + path2 + penalty
        self.cost_cache[idx] = cost
        return cost

    def run(self):
        for _ in range(self.iterations):
            for p in self.particles:
                cost = self.calculate_fitness(p["pos"])
                if cost < p["best_cost"]:
                    p["best_cost"] = cost
                    p["best_pos"] = p["pos"]
                if cost < self.global_best_cost:
                    self.global_best_cost = cost
                    self.global_best_pos = p["pos"]

            for p in self.particles:
                r1, r2 = random.random(), random.random()
                p["vel"] = (
                    self.w * p["vel"]
                    + self.c1 * r1 * (p["best_pos"] - p["pos"])
                    + self.c2 * r2 * (self.global_best_pos - p["pos"])
                )
                p["pos"] += p["vel"]
                p["pos"] = max(self.min_val, min(self.max_val, p["pos"]))

        best_idx = max(0, min(int(self.global_best_pos), len(self.pickup_options) - 1))
        return self.scenarios[best_idx]["pickup"], self.scenarios[best_idx]["logical_id"]
