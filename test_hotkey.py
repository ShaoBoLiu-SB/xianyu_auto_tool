import ctypes
import ctypes.wintypes
import time
import sys
import threading

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_int64, ctypes.c_int64, ctypes.c_uint]
user32.SetWindowsHookExW.restype = ctypes.c_int64

LowLevelKeyboardProc = ctypes.WINFUNCTYPE(ctypes.c_int64, ctypes.c_int, ctypes.c_uint, ctypes.c_int64)

@LowLevelKeyboardProc
def hook_proc(nCode, wParam, lParam):
    if nCode >= 0 and wParam == 0x0100:
        vk = ctypes.cast(lParam, ctypes.POINTER(ctypes.c_uint)).contents.value
        ctrl = (user32.GetAsyncKeyState(0x11) & 0x8000) != 0
        if ctrl and vk == 0x70:
            print("Ctrl+F1 被触发!", flush=True)
            return 1
        elif ctrl and vk == 0x71:
            print("Ctrl+F2 被触发!", flush=True)
            return 1
    return user32.CallNextHookEx(0, nCode, wParam, lParam)

fn_ptr = ctypes.cast(hook_proc, ctypes.c_void_p).value
hook = user32.SetWindowsHookExW(13, fn_ptr, 0, 0)
print(f"Hook: {hex(hook) if hook else 'FAILED'}")

if hook:
    print("热键钩子就绪! 10秒测试窗口...")
    print("请在其他窗口(如浏览器/记事本)中按 Ctrl+F1 或 Ctrl+F2")
    msg = ctypes.wintypes.MSG()
    start = time.time()
    while time.time() - start < 10:
        while ctypes.windll.user32.PeekMessageW(ctypes.byref(msg), 0, 0, 0, 1):
            ctypes.windll.user32.TranslateMessage(ctypes.byref(msg))
            ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))
        time.sleep(0.02)
    ctypes.windll.user32.UnhookWindowsHookEx(hook)
    print("已卸载")
