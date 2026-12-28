"""
馬達測試：校正左右輪補償係數，並量測原地轉一圈所需時間。

使用方式（JupyterLab 儲存格）：
    %run tools/motor_test.py

請先把車架高（履帶離地）確認方向，再放到地上測試。

1. 直走測試：車子以 0.3 前進 2 秒。
   往右偏 → 左輪較快 → 把 follow_tag.py 的 L_TRIM 調小（例如 0.95）
   往左偏 → 右輪較快 → 把 R_TRIM 調小
2. 旋轉測試：以 SEARCH_SPD 原地旋轉 SPIN_SEC 秒。
   觀察轉了幾圈，換算轉滿一圈的秒數，填入 follow_tag.py 的 FULL_TURN。
   若完全轉不動，請提高 SEARCH_SPD（履帶車通常需要 0.6～0.8）。
"""
import time
from jetbot import Robot

L_TRIM, R_TRIM = 1.0, 1.0
SEARCH_SPD = 0.6
SPIN_SEC = 6.0

robot = Robot()
try:
    print("直走 2 秒")
    robot.set_motors(0.3 * L_TRIM, 0.3 * R_TRIM)
    time.sleep(2)
    robot.stop()
    time.sleep(1.5)

    print(f"原地旋轉 {SPIN_SEC} 秒（速度 {SEARCH_SPD}）")
    robot.set_motors(-SEARCH_SPD * L_TRIM, SEARCH_SPD * R_TRIM)
    time.sleep(SPIN_SEC)
finally:
    robot.stop()
    print("已停止")
