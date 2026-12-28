"""
AprilTag 目標跟隨與自動搜尋：主程式
=====================================

執行環境：Yahboom JetBot 履帶版（NVIDIA Jetson Nano）＋ JupyterLab，Python 3.6
使用方式：在 JupyterLab 的 notebook 儲存格中執行

    %run src/follow_tag.py

停止方式：按 JupyterLab 工具列的 ■（Interrupt）。
          程式會在 finally 區塊中自動停車、讓鏡頭回正並釋放鏡頭。

整體流程（每一幀畫面執行一次）：
    鏡頭畫面 → AprilTag 偵測 → 雲台控制 → 車身控制 → 馬達

狀態機：
    WAIT   開啟後等待 START_WAIT 秒，期間看到標記就進入 TRACK
    TRACK  看得到標記：雲台鎖定目標、車身跟隨並保持距離
    SEARCH 連續 LOST_LIMIT 幀看不到標記：鏡頭回正，原地「轉一下、停一下」搜尋
    GIVEUP 累計旋轉 FULL_TURN 秒（約一圈）仍找不到：停車等待
    任何狀態下偵測到標記都會立即回到 TRACK。
"""

import sys
sys.path.append("/home/jetbot/yahboom-jetbot")   # Yahboom 驅動 servoserial.py 所在資料夾

import time
import cv2
import numpy as np
import ipywidgets as w
from IPython.display import display
from pupil_apriltags import Detector
from servoserial import ServoSerial               # Yahboom 串列匯流排舵機驅動
from jetbot import Robot                          # JetBot 馬達控制


# ─────────────────────────────────────────────
# 1. 參數設定
# ─────────────────────────────────────────────
# 鏡頭
FRAME_W, FRAME_H = 640, 480

# 雲台（舵機位置以 0～4095 表示，2048 為正中央）
PAN_ID, TILT_ID = 1, 2           # ID 1：左右（pan），ID 2：上下（tilt）
PAN_C, TILT_C = 2048, 2048       # 正前方位置；舵盤需先校正到 2048 對準車頭
LO, HI = 1300, 3600              # 安全範圍，避免舵機轉過頭撞到結構
Kp = 30                          # 雲台比例增益：太大會晃，太小跟不上
DEAD = 0.05                      # 死區：偏差小於此值不動，避免抖動
TILT_GAIN = 0.6                  # 上下方向額外縮小增益，讓俯仰動作較溫和

# 車身
TURN_K = 0.35                    # 轉向增益
FWD_K = 1.0                      # 前進增益
TARGET = 180                     # 目標標記邊長（像素），越大代表跟得越近
MAX_SPD = 0.75                   # 馬達速度上限（-1～1）
L_TRIM, R_TRIM = 1.0, 1.0        # 左右輪補償係數，直走會偏時調整

# 搜尋
START_WAIT = 3.0                 # 開啟後等待幾秒才開始搜尋
LOST_LIMIT = 15                  # 連續幾幀看不到標記才進入搜尋
SEARCH_SPD = 0.6                 # 原地旋轉速度
KICK_SPD = 0.9                   # 起步衝刺速度（克服履帶靜摩擦）
KICK_TIME = 0.1                  # 起步衝刺時間（秒）
ROT_TIME = 0.4                   # 每次旋轉多久（秒）
LOOK_TIME = 0.4                  # 每次停下來看多久（秒）
FULL_TURN = 6.0                  # 轉滿一圈所需的累計旋轉時間（秒），需實測


# ─────────────────────────────────────────────
# 2. 硬體初始化
# ─────────────────────────────────────────────
# CSI 鏡頭的 GStreamer pipeline。
# appsink drop=true max-buffers=1：只保留最新一幀，避免停車後讀到舊的模糊畫面。
GST = ("nvarguscamerasrc ! video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1 ! "
       f"nvvidconv ! video/x-raw, width={FRAME_W}, height={FRAME_H}, format=BGRx ! "
       "videoconvert ! video/x-raw, format=BGR ! appsink drop=true max-buffers=1")

servo = ServoSerial()            # 開啟序列埠 /dev/ttyTHS1
robot = Robot()
time.sleep(0.5)                  # 等序列埠準備好


def clip(v, m):
    """把 v 限制在 -m ～ m 之間"""
    return max(-m, min(m, v))


def set_cam(pan, tilt):
    """設定雲台位置；兩顆舵機的指令之間隔開，避免序列指令擠在一起"""
    servo.Servo_serial_control(PAN_ID, int(pan))
    time.sleep(0.01)
    servo.Servo_serial_control(TILT_ID, int(tilt))


def center_cam():
    """鏡頭回正（多送幾次，確保舵機有收到）"""
    for _ in range(3):
        set_cam(PAN_C, TILT_C)
        time.sleep(0.05)


def tag_size(corners):
    """標記四條邊的平均長度（像素），用來估計遠近"""
    return float(np.mean([np.linalg.norm(corners[i] - corners[(i + 1) % 4]) for i in range(4)]))


def drive(left, right):
    """送出左右輪速度（含補償係數）"""
    robot.set_motors(left * L_TRIM, right * R_TRIM)


center_cam()
pan, tilt = PAN_C, TILT_C

det = Detector(families="tag36h11")
view = w.Image(format="jpeg", width=480)
display(view)
cap = cv2.VideoCapture(GST, cv2.CAP_GSTREAMER)


# ─────────────────────────────────────────────
# 3. 主迴圈
# ─────────────────────────────────────────────
state = "WAIT"
lost = 0                 # 連續看不到標記的幀數
last_dir = 1             # 目標最後消失的方向，搜尋時先往這邊轉
phase, phase_t = "LOOK", 0.0
turned = 0.0             # 搜尋時累計旋轉的時間
t_start = time.time()    # 在鏡頭開啟後才開始計時

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            print("讀不到鏡頭畫面，請確認沒有其他 notebook 佔用鏡頭")
            break

        tags = det.detect(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))

        if tags:
            # ===== TRACK：看得到標記 =====
            lost, state = 0, "TRACK"
            t = tags[0]

            # (1) 偏移量正規化到 -1～+1：負＝左/上，正＝右/下
            ex = (t.center[0] - FRAME_W / 2) / (FRAME_W / 2)
            ey = (t.center[1] - FRAME_H / 2) / (FRAME_H / 2)

            # (2) 雲台比例控制，把目標拉回畫面中央
            #     正負號取決於舵機安裝方向；方向相反時對調 -= 與 +=
            if abs(ex) > DEAD:
                pan -= Kp * ex
            if abs(ey) > DEAD:
                tilt -= Kp * ey * TILT_GAIN
            pan = max(LO, min(HI, pan))
            tilt = max(LO, min(HI, tilt))
            set_cam(pan, tilt)

            # (3) 車身控制
            #     turn：雲台偏離正前方多少，車身就轉多少
            #     fwd ：標記看起來小＝太遠→前進；大＝太近→後退
            pan_err = (pan - PAN_C) / 1150
            size = tag_size(t.corners)
            fwd = clip(FWD_K * (TARGET - size) / TARGET, MAX_SPD)
            turn = clip(TURN_K * pan_err, MAX_SPD)
            drive(fwd - turn, fwd + turn)          # 轉向相反時改成 (fwd + turn, fwd - turn)
            last_dir = -1 if pan_err >= 0 else 1   # 搜尋方向相反時對調 -1 與 1

            cv2.polylines(frame, [t.corners.astype(int)], True, (0, 255, 0), 2)
            msg, color = f"TRACK size={size:.0f} fwd={fwd:.2f} turn={turn:.2f}", (0, 255, 0)

        else:
            lost += 1
            now = time.time()

            if state == "WAIT":
                # ===== WAIT：開啟後等待 =====
                robot.stop()
                if now - t_start >= START_WAIT:
                    state, phase, phase_t, turned = "SEARCH", "LOOK", now, 0.0

            elif state == "TRACK":
                # 剛跟丟：先停車，連續 LOST_LIMIT 幀都看不到才開始搜尋
                robot.stop()
                if lost >= LOST_LIMIT:
                    state, phase, phase_t, turned = "SEARCH", "LOOK", now, 0.0
                    pan, tilt = PAN_C, TILT_C
                    center_cam()

            elif state == "SEARCH":
                # ===== SEARCH：轉一下、停一下 =====
                # 邊轉邊看畫面會模糊而認不出標記，所以每轉一段就停下來看
                if phase == "LOOK" and now - phase_t > LOOK_TIME:
                    if turned >= FULL_TURN:
                        state = "GIVEUP"
                        robot.stop()
                    else:
                        phase, phase_t = "ROT", now
                elif phase == "ROT":
                    # 前 KICK_TIME 秒用較大力道起步，之後以 SEARCH_SPD 穩定旋轉
                    spd = KICK_SPD if now - phase_t < KICK_TIME else SEARCH_SPD
                    drive(-last_dir * spd, last_dir * spd)
                    if now - phase_t > ROT_TIME:
                        robot.stop()
                        turned += now - phase_t
                        phase, phase_t = "LOOK", now

            # GIVEUP：保持停車，等標記重新出現（由上方 if tags 分支切回 TRACK）

            if state == "WAIT":
                msg = f"WAIT {max(0.0, START_WAIT - (now - t_start)):.1f}s"
            else:
                msg = f"{state} turned={turned:.1f}/{FULL_TURN}s"
            color = (0, 0, 255)

        cv2.putText(frame, msg, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        view.value = cv2.imencode(".jpg", frame)[1].tobytes()

finally:
    robot.stop()
    center_cam()
    cap.release()
    print("已停止：馬達停止、鏡頭回正")
