"""
鏡頭測試：拍一張照片並顯示在 notebook 中。

使用方式（JupyterLab 儲存格）：
    %run tools/test_camera.py

印出 True 並出現照片代表鏡頭正常。
印出 False 通常是鏡頭被其他 notebook 佔用：
    Kernel → Shut Down All Kernels，再於終端機執行
    sudo systemctl restart nvargus-daemon
"""
import cv2
from IPython.display import Image, display

GST = ("nvarguscamerasrc ! video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1 ! "
       "nvvidconv ! video/x-raw, width=640, height=480, format=BGRx ! "
       "videoconvert ! video/x-raw, format=BGR ! appsink drop=true max-buffers=1")

cap = cv2.VideoCapture(GST, cv2.CAP_GSTREAMER)
ok, frame = cap.read()
cap.release()
print(ok)
if ok:
    display(Image(data=cv2.imencode(".jpg", frame)[1].tobytes()))
