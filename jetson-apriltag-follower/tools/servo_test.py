"""
雲台測試：讓鏡頭回正，並確認哪個舵機 ID 負責哪個方向。

使用方式（JupyterLab 儲存格）：
    %run tools/servo_test.py

執行後鏡頭會：回正 → ID 1 往一側轉 → 回正 → ID 2 往一側轉 → 回正。
觀察 ID 1、ID 2 分別是左右還是上下，並確認回正時鏡頭是否正對車頭。
若回正後沒有對準車頭，請把雲台舵盤拆下，重新對準後再裝回（讓正前方落在 2048）。

注意：序列埠同一時間只能被一個程式開啟，執行前請關掉其他使用雲台的 notebook。
"""
import sys
sys.path.append("/home/jetbot/yahboom-jetbot")
import time
from servoserial import ServoSerial

CENTER = 2048
servo = ServoSerial()
time.sleep(0.5)


def move(sid, pos, wait=1.0):
    servo.Servo_serial_control(sid, pos)
    time.sleep(wait)


for sid in (1, 2):
    move(1, CENTER, 0.1); move(2, CENTER)
    print(f"舵機 ID {sid} 轉到 2400")
    move(sid, 2400)
move(1, CENTER, 0.1); move(2, CENTER)
print("已回正（2048）")
