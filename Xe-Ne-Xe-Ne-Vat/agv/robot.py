# -*- coding: utf-8 -*-
"""Tầng mô phỏng: trạng thái của một xe tự hành AGV."""

from .config import SCREEN_ANGLE

# ============================================================
# XE TỰ HÀNH AGV
# ============================================================
class AGV:
    def __init__(self, idx, name, color, x, y, heading):
        self.idx = idx
        self.name = name
        self.color = color
        self.x = x
        self.y = y
        self.heading = heading
        self.anim_x = float(x)
        self.anim_y = float(y)
        self.angle = SCREEN_ANGLE[heading]
        self.state = "IDLE"
        self.target_node = None
        self.logical_id = None
        self.current_pickup = None
        self.path_queue = []
        self.wait_timer = 0
        self.carrying = False
        self.delivered = 0
        self.stuck = 0
        self.last_position = (x, y)
        self.waiting = False
        self.plan_fails = 0
        self.avoid = None            # ((x, y), until): ô cần vòng qua
        # ---- thống kê / RFID ----
        self.job_start_tick = None   # nhịp bắt đầu đơn hiện tại
        self.last_delivery_tick = None
        self.waited_ticks = 0        # số nhịp phải nhường đường
        self.replan_count = 0        # số lần phải lập lại lộ trình
        self.rfid_uid = None         # UID quét được ở lần giao gần nhất
        self.rfid_ok = None

    def begin_job(self, tick):
        """Đánh dấu thời điểm bắt đầu một đơn hàng mới."""
        self.job_start_tick = tick

    def complete_job(self, tick):
        """Trả về thời gian hoàn thành đơn (nhịp) và ghi nhận mốc kết thúc."""
        self.last_delivery_tick = tick
        if self.job_start_tick is None:
            return 0
        return max(0, tick - self.job_start_tick)
