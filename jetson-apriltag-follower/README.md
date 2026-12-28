# Jetson Nano 履帶小車：AprilTag 目標跟隨與自動搜尋

以 Yahboom JetBot 履帶版（NVIDIA Jetson Nano）實作的目標跟隨系統。小車透過雲台上的鏡頭即時偵測 AprilTag 標記，以「**雲台鎖定目標、車身跟隨雲台**」的雙層控制跟著目標移動並保持距離；目標消失時會自動原地旋轉搜尋。

本專案以 vibe coding（與 AI 對話協作）方式開發。

---

## 目錄

1. [功能](#功能)
2. [硬體](#硬體)
3. [軟體環境](#軟體環境)
4. [專案結構](#專案結構)
5. [安裝與設定](#安裝與設定)
6. [快速開始](#快速開始)
7. [系統架構](#系統架構)
8. [程式說明](#程式說明)
9. [參數說明](#參數說明)
10. [調校指南](#調校指南)
11. [常見問題](#常見問題)
12. [未來工作](#未來工作)

---

## 功能

- **標記偵測**：以 `pupil-apriltags` 即時偵測 tag36h11 標記，取得中心點與四個角的座標。
- **雲台鎖定**：兩軸雲台以比例控制追蹤標記，讓目標保持在畫面中央。
- **車身跟隨**：車身依雲台偏轉角度轉向，並依標記在畫面中的大小前進或後退，與目標保持固定距離。
- **自動搜尋**：目標消失時，鏡頭回正並原地「轉一下、停一下」搜尋，先往目標消失的方向轉；轉滿一圈仍找不到就停車等待。
- **開機等待**：開啟後先等待 3 秒，期間沒看到標記才開始搜尋。

## 硬體

| 部件 | 說明 |
|---|---|
| 運算核心 | NVIDIA Jetson Nano |
| 車體 | Yahboom JetBot 履帶版：履帶底盤、左右兩顆直流馬達、擴充板、鋰電池、OLED |
| 鏡頭 | CSI 鏡頭（排線連接），程式中使用 640×480 |
| 雲台 | 兩軸串列匯流排舵機：**ID 1 左右（pan）**、**ID 2 上下（tilt）**，位置範圍 0～4095，2048 為中央 |
| 標記 | AprilTag **tag36h11**，列印約 10～15 公分，保留白邊並貼在硬紙板上 |

## 軟體環境

| 項目 | 說明 |
|---|---|
| 系統 | Ubuntu（Jetson Nano 映像檔） |
| 語言 | Python 3.6 |
| 開發介面 | JupyterLab（筆電瀏覽器連線至 `http://<小車IP>:8888`） |
| 標記偵測 | `pupil-apriltags` |
| 影像處理 | OpenCV（以 GStreamer `nvarguscamerasrc` 讀取 CSI 鏡頭） |
| 雲台驅動 | Yahboom `servoserial.py`（位於 `/home/jetbot/yahboom-jetbot/`，序列埠 `/dev/ttyTHS1`） |
| 馬達驅動 | `jetbot` 套件的 `Robot` 類別 |
| 即時畫面 | `ipywidgets` |

## 專案結構

```
.
├── README.md            技術手冊（本文件）
├── src/
│   └── follow_tag.py    主程式：偵測、雲台、車身控制與搜尋狀態機
└── tools/
    ├── test_camera.py   鏡頭測試：拍一張照片確認鏡頭正常
    ├── servo_test.py    雲台測試：確認舵機 ID 方向與回正位置
    └── motor_test.py    馬達測試：校正左右輪、量測轉一圈的時間
```

## 安裝與設定

### 1. 連線到小車

小車開機後，OLED 會顯示 IP。筆電與小車連同一個 Wi‑Fi，以瀏覽器開啟 `http://<小車IP>:8888` 進入 JupyterLab。

### 2. 取得程式

在 JupyterLab 開啟終端機（File → New → Terminal）：

```bash
git clone https://github.com/brianchen930/jetson-apriltag-follower.git
cd <repo>
```

### 3. 安裝 AprilTag 偵測函式庫

```bash
pip3 install pupil-apriltags
```

> 若 Python 3.6 安裝失敗，可改從 GitHub 的 AprilRobotics/apriltag 原始碼編譯。

### 4. 設定序列埠權限（控制雲台需要）

```bash
# 暫時解決（重開機後會還原）
sudo chmod 666 /dev/ttyTHS1

# 永久解決：停用佔用序列埠的主控台服務，並把使用者加入 dialout 群組
sudo systemctl stop nvgetty
sudo systemctl disable nvgetty
sudo usermod -aG dialout jetbot
sudo reboot
```

### 5. 校正雲台正前方

在 notebook 儲存格執行：

```python
%run tools/servo_test.py
```

確認 ID 1 是左右、ID 2 是上下，且回正（2048）時鏡頭正對車頭。**若沒有對準，請把雲台舵盤拆下，對準車頭後再裝回。** 正前方若落在舵機範圍邊緣（例如 4096），雲台會只能往一側轉，車身也會一直往同一邊轉。

### 6. 準備標記

從 GitHub 的 AprilRobotics/apriltag-imgs 下載 tag36h11 圖檔（例如 ID 0）。原圖很小，放大時請用「最近鄰」插值，邊緣才不會糊掉。初步測試也可以直接用手機螢幕顯示標記。

## 快速開始

1. 關掉其他會使用鏡頭或雲台的 notebook（Kernel → Shut Down All Kernels）。
2. 新增一個 notebook，依序執行：

```python
%run tools/test_camera.py      # 確認鏡頭正常（印出 True 並出現照片）
%run tools/motor_test.py       # 第一次使用時：校正左右輪、量測 FULL_TURN
%run src/follow_tag.py         # 開始跟隨
```

3. 畫面左上角會顯示目前狀態。拿著標記在鏡頭前移動，小車會開始跟隨。
4. 按工具列的 ■（Interrupt）停止，程式會自動停車並讓鏡頭回正。

> **第一次執行請先把車架高**，讓履帶離開桌面，確認方向正確後再放到地上。

## 系統架構

每讀到一幀畫面，主迴圈就執行一次完整流程：

```mermaid
flowchart LR
    A[CSI 鏡頭<br/>640×480] --> B[AprilTag 偵測<br/>中心點、四個角]
    B --> C[雲台控制<br/>比例控制]
    C --> D[車身控制<br/>轉向＋距離]
    D --> E[馬達<br/>set_motors]
```

控制分為兩層：

- **雲台負責「看」**：只轉鏡頭、反應快，先把目標鎖在畫面中央。
- **車身負責「追」**：不直接看畫面，而是依雲台偏離正前方的程度轉向。車身轉過去後，目標自然回到畫面中央，雲台也會自動轉回正前方，不需要另外寫回正的程式。

### 狀態機

```mermaid
stateDiagram-v2
    [*] --> WAIT
    WAIT --> TRACK: 偵測到標記
    WAIT --> SEARCH: 等待 3 秒仍未看到
    TRACK --> SEARCH: 連續 15 幀看不到
    SEARCH --> TRACK: 偵測到標記
    SEARCH --> GIVEUP: 累計轉滿一圈
    GIVEUP --> TRACK: 偵測到標記
```

| 狀態 | 行為 |
|---|---|
| WAIT | 開啟後停車等待，畫面顯示倒數 |
| TRACK | 雲台鎖定標記，車身跟隨並保持距離 |
| SEARCH | 鏡頭回正，原地「轉 0.4 秒、停 0.4 秒」交替搜尋 |
| GIVEUP | 停車，等標記重新出現 |

## 程式說明

以下說明 `src/follow_tag.py` 的各個部分。

### 1. 讀取鏡頭

```python
GST = ("nvarguscamerasrc ! ... ! appsink drop=true max-buffers=1")
cap = cv2.VideoCapture(GST, cv2.CAP_GSTREAMER)
```

CSI 鏡頭需透過 GStreamer 讀取。`drop=true max-buffers=1` 讓 appsink 只保留最新一幀；若沒有設定，GStreamer 會累積舊畫面，搜尋時停車後讀到的可能還是轉動中的模糊畫面。

### 2. 標記偵測與偏移量

```python
tags = det.detect(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
ex = (t.center[0] - 320) / 320
ey = (t.center[1] - 240) / 240
```

AprilTag 只看黑白格子，先轉灰階再偵測。把標記中心點相對畫面中心的偏移正規化到 −1～+1（負＝左/上、正＝右/下），偏移量就與解析度無關，增益也比較好調。

### 3. 雲台比例控制

```python
if abs(ex) > DEAD: pan  -= Kp * ex
if abs(ey) > DEAD: tilt -= Kp * ey * TILT_GAIN
pan  = max(LO, min(HI, pan))
```

- **比例控制**：偏差越大，這一幀轉得越多。
- **死區 `DEAD`**：偏差很小時不動，避免鏡頭在標記附近抖動。
- **範圍限制 `LO`～`HI`**：避免舵機轉過頭撞到結構。
- 正負號取決於舵機安裝方向，方向相反時對調 `-=` 與 `+=`。

### 4. 車身轉向與距離控制

```python
pan_err = (pan - PAN_C) / 1150
size = tag_size(t.corners)
fwd  = clip(FWD_K * (TARGET - size) / TARGET, MAX_SPD)
turn = clip(TURN_K * pan_err, MAX_SPD)
drive(fwd - turn, fwd + turn)
```

- **轉向 `turn`**：依雲台偏離正前方的程度決定，雲台往哪邊偏，車身就往哪邊轉。
- **距離 `fwd`**：以標記四條邊的平均長度估計遠近。標記看起來比 `TARGET` 小代表太遠，車子前進；比 `TARGET` 大代表太近，車子後退。這種做法**不需要相機校正**。
- `drive()` 會乘上左右輪補償係數 `L_TRIM`、`R_TRIM`。

### 5. 搜尋策略

```python
spd = KICK_SPD if now - phase_t < KICK_TIME else SEARCH_SPD
drive(-last_dir * spd, last_dir * spd)
```

- **轉一下、停一下**：邊轉邊看畫面會模糊而認不出標記，所以每轉 `ROT_TIME` 秒就停 `LOOK_TIME` 秒。
- **往消失的方向找**：追蹤時記錄目標在左或右（`last_dir`），搜尋時先往那一側轉。
- **起步衝刺**：履帶車原地旋轉時兩側履帶需在地面側滑，阻力很大。每次起步前 `KICK_TIME` 秒用 `KICK_SPD` 的力道克服靜摩擦，再降回 `SEARCH_SPD`。
- **一圈判斷**：累計旋轉時間達到 `FULL_TURN` 視為轉滿一圈，進入 GIVEUP。

### 6. 安全停止

```python
finally:
    robot.stop()
    center_cam()
    cap.release()
```

不論是按下 Interrupt 或程式出錯，都會停車、讓鏡頭回正並釋放鏡頭，避免小車失控或鏡頭被佔用。

## 參數說明

所有參數集中在 `src/follow_tag.py` 開頭。

| 參數 | 預設值 | 說明 |
|---|---|---|
| `PAN_ID` / `TILT_ID` | 1 / 2 | 左右、上下舵機的 ID |
| `PAN_C` / `TILT_C` | 2048 / 2048 | 雲台正前方位置 |
| `LO` / `HI` | 1300 / 3600 | 雲台位置安全範圍 |
| `Kp` | 30 | 雲台比例增益 |
| `DEAD` | 0.05 | 雲台死區 |
| `TILT_GAIN` | 0.6 | 上下方向增益縮放 |
| `TURN_K` | 0.35 | 車身轉向增益 |
| `FWD_K` | 1.0 | 前進增益 |
| `TARGET` | 180 | 目標標記邊長（像素），決定跟隨距離 |
| `MAX_SPD` | 0.75 | 馬達速度上限 |
| `L_TRIM` / `R_TRIM` | 1.0 / 1.0 | 左右輪補償係數 |
| `START_WAIT` | 3.0 | 開啟後等待秒數 |
| `LOST_LIMIT` | 15 | 連續幾幀看不到標記才搜尋 |
| `SEARCH_SPD` | 0.6 | 搜尋旋轉速度 |
| `KICK_SPD` / `KICK_TIME` | 0.9 / 0.1 | 起步衝刺速度與時間 |
| `ROT_TIME` / `LOOK_TIME` | 0.4 / 0.4 | 每次旋轉、停看的秒數 |
| `FULL_TURN` | 6.0 | 轉滿一圈的累計旋轉秒數（需實測） |

## 調校指南

建議依下列順序調整，每次只改一個參數：

1. **雲台方向**：標記往左移，鏡頭應跟著往左轉；相反就對調 `pan` 那一行的 `-=`／`+=`，上下同理。
2. **雲台反應**：跟不上就加大 `Kp`；在標記附近來回晃就調小 `Kp` 或加大 `DEAD`。
3. **車身轉向方向**（先架高測試）：標記在右邊時履帶應往右轉；相反就把 `drive(fwd - turn, fwd + turn)` 改成 `drive(fwd + turn, fwd - turn)`。
4. **跟隨距離**：把標記拿在希望小車停住的距離，看畫面上的 `size`，把該數值設為 `TARGET`。
5. **直走偏移**：用 `tools/motor_test.py` 調整 `L_TRIM`／`R_TRIM`。
6. **搜尋**：轉不動就提高 `SEARCH_SPD`；搜尋方向相反就對調 `last_dir` 那一行的 `-1` 與 `1`；改過速度後重新量測 `FULL_TURN`。

## 常見問題

| 問題 | 原因 | 解法 |
|---|---|---|
| `ModuleNotFoundError: No module named 'servoserial'` | `servoserial.py` 是 Yahboom 範例資料夾中的檔案，不是安裝好的套件 | 確認 `sys.path.append("/home/jetbot/yahboom-jetbot")` 的路徑正確，可用 `find ~ -name "servoserial.py"` 查詢 |
| `PermissionError: ... /dev/ttyTHS1` | 序列埠權限不足，或被系統主控台服務使用 | 見[安裝與設定第 4 步](#4-設定序列埠權限控制雲台需要) |
| `could not open port` / `Device or resource busy` | 其他 notebook 正在使用序列埠 | 關掉其他使用雲台的 notebook 的 kernel |
| 鏡頭讀不到畫面（`ok` 為 False） | 鏡頭被其他 notebook 佔用 | Kernel → Shut Down All Kernels，再執行 `sudo systemctl restart nvargus-daemon` |
| `OSError: [Errno 121] Remote I/O error` | 找不到馬達驅動板 | 確認擴充板電源開關已開啟、電池電量足夠，可用 `sudo i2cdetect -y -r 1` 檢查 |
| 開啟後一直往同一邊轉、不前進 | 雲台正前方不在 2048（舵盤裝歪），`pan` 被範圍限制卡住 | 重新安裝舵盤，讓 2048 對準車頭 |
| 搜尋時原地轉不動 | 履帶側滑阻力大、起步扭力不足；或電量太低 | 提高 `SEARCH_SPD`、`KICK_SPD`；充電；先在光滑地面測試 |
| 鏡頭左右或上下擺動方向相反 | 舵機安裝方向與預設不同 | 對調對應那一行的 `-=`／`+=` |

## 未來工作

- **顏色循跡分類搬運**：地板貼不同顏色的線，辨識物品顏色後沿對應的線送到指定區域。
- **AprilTag 路口標記**：在分岔點貼標記，讓小車辨識路口並選擇方向。
- **直接跟隨人**：以 `jetson-inference` 的 detectNet 偵測人物，標記被擋住時改用追蹤器延續。
- **更平順的控制**：由比例控制改為 PD 控制，減少轉向時的來回擺動。

影片連結:https://youtube.com/shorts/5oR-MqCVafI
---

作者：[陳智煒、方泓閔]
