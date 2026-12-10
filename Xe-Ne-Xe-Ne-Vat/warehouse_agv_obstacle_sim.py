# -*- coding: utf-8 -*-
"""
Mô phỏng AGV trong kho hàng: tránh va chạm và né vật cản động bất ngờ.

Điểm vào chính. Toàn bộ logic được chia theo tầng trong gói agv/:

    agv/config.py      bản đồ, hằng số, tham số vật cản, RFID
    agv/traffic.py     luật giao thông một chiều
    agv/planner.py     Cooperative A* không gian - thời gian
    agv/allocator.py   PSO chọn trạm nhận hàng
    agv/robot.py       trạng thái xe AGV
    agv/fleet.py       điều phối đội xe, vật cản tự động/thủ công
    agv/benchmark.py   đo năng suất có thể lặp lại
    agv/ui/            theme, painters, app tkinter
    agv/headless.py    kiểm thử không cần giao diện

Chạy giao diện:      py warehouse_agv_obstacle_sim.py
Kiểm thử nhanh:      py warehouse_agv_obstacle_sim.py --headless 3000
Chạy benchmark:      py -m agv.benchmark
"""

import argparse
import sys

from agv.utils import _utf8_stdout, _enable_dpi_awareness

try:
    import tkinter as tk
except Exception:
    tk = None


def main():
    if tk is None:
        print("Không tìm thấy tkinter.")
        return

    from agv.ui.app import App

    _enable_dpi_awareness()
    root = tk.Tk()
    App(root)
    root.mainloop()


def _parse_args(argv):
    parser = argparse.ArgumentParser(description="Mô phỏng AGV né vật cản trong kho")
    parser.add_argument(
        "--headless", nargs="?", const="3000", default=None,
        metavar="TICKS", help="chạy không giao diện, mặc định 3000 nhịp",
    )
    parser.add_argument("--count", type=int, default=None, help="số xe cho chế độ headless")
    parser.add_argument("--no-obstacles", action="store_true", help="tắt vật cản tự động")
    parser.add_argument("--seed", type=int, default=None, help="seed ngẫu nhiên để tái lập")
    parser.add_argument("--benchmark", action="store_true", help="chạy bộ benchmark và xuất CSV/Markdown")
    return parser.parse_args(argv)


if __name__ == "__main__":
    _utf8_stdout()
    args = _parse_args(sys.argv[1:])

    if args.benchmark:
        from agv.benchmark import main as benchmark_main

        benchmark_main([])
    elif args.headless is not None:
        from agv.headless import run_headless

        ticks = int(args.headless)
        auto = not args.no_obstacles
        if args.count is not None:
            run_headless(ticks, count=args.count, auto_obstacles=auto, seed=args.seed)
        else:
            run_headless(ticks, auto_obstacles=auto, seed=args.seed)
            run_headless(ticks, count=12, auto_obstacles=auto, seed=args.seed)
    else:
        main()
