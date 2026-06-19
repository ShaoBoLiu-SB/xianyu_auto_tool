# 测试 click_shortcut_reply
import time
import pygetwindow as gw
from tool import click_shortcut_reply

time.sleep(2)
active = gw.getActiveWindow()
if active:
    hwnd = active._hWnd
    print(f"当前活跃窗口: {active.title}, 句柄: {hwnd}")
    click_shortcut_reply(hwnd)
else:
    print("❌ 未获取到活跃窗口")
