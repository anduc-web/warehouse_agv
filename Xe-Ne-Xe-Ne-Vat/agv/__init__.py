# -*- coding: utf-8 -*-
"""Mô phỏng AGV né vật cản - kiến trúc phân tầng.

    config      hằng số bản đồ và tham số
    traffic     luật làn một chiều
    planner     Cooperative A* không gian - thời gian
    allocator   PSO chọn trạm nhận hàng
    robot       trạng thái một xe
    fleet       điều phối đội xe + vật cản động + metrics/RFID
    benchmark   đo năng suất, xuất CSV/Markdown
    ui/         tkinter: theme, painters, app
    headless    kiểm thử không giao diện
"""

from .config import DEFAULT_AGVS
from .fleet import Fleet

__all__ = ["Fleet", "DEFAULT_AGVS"]
