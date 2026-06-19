import threading
import ctypes
import ctypes.wintypes
import atexit
import cv2
import win32gui
import win32con
import pyautogui
pyautogui.FAILSAFE = False
import time
import pyperclip
import re
import sys
import traceback
import win32com.client
import pythoncom
import numpy as np
import pygetwindow as gw
import tkinter as tk
from tkinter import ttk


from tool import match_template, find_target_hwnd, ctrl_c, get_bookname_ss, ctrl_a, \
    ctrl_v, match_book_file, click_share_link, back_to_ship, check_file_type, detect_net_disk_progress, detect_unzip, \
    maximize_baidu_netdisk, check_white_point, has_black_pixel, detect_red_price, recycle_check_four_file, play_alert, \
    activate_window

# 当前闲管家句柄
current_xianguanjia_hwnd = None
global_net_disk_hwnd = None
current_book_info = None


# 识别订单状态(只识别‘待发货’）
def match_order_status():
    # 获取当前活跃窗口
    active_window = gw.getActiveWindow()

    # 定义截图区域
    order_area_left = active_window.left + 1320
    order_area_top = active_window.top + 340
    order_area_width = 130
    order_area_height = 273

    # 稍微等待一下，防止窗口还没切过来就截图
    time.sleep(0.1)

    # 截图并转为 OpenCV 格式
    screenshot = pyautogui.screenshot(
        region=(order_area_left, order_area_top, order_area_width, order_area_height))
    # screenshot.save('order_status.png')
    screen_np = np.array(screenshot)
    screen_cv = cv2.cvtColor(screen_np, cv2.COLOR_RGB2BGR)

    # --- 2. 开始依次匹配 ---
    # 优先级顺序：待发货 > 待付款 > 已发货 > 交易成功
    # 如果匹配到“待发货”，直接返回，不再往下比
    res = match_template(screen_cv, 'img/wait_ship.png')
    if res:
        return "待发货"
    else:
        play_alert('voice/none_ship.mp3')
        return "无订单"


# 从闲鱼管家窗口提取并返回ISBN
def extract_isbn_from_xianguanjia():
    global current_xianguanjia_hwnd
    """从闲鱼管家窗口提取并返回ISBN"""
    active_window = gw.getActiveWindow()
    left = active_window.left + 550
    top = active_window.top + 200
    width = 50
    height = 50
    if not active_window:
        print("❌ 未找到活跃窗口")
        return None

    print(f"✅ 当前活跃窗口: {active_window.title}")

    current_xianguanjia_hwnd = active_window._hWnd

    # 截图区域 找有没有红色的价格 有的话 就是在书籍详情页面
    detect_red_price(region=(left, top, width, height))

    # 模拟点击和拖拽复制文本
    pyautogui.moveTo(active_window.left + 1140, active_window.top + 540)
    pyautogui.scroll(1000)
    time.sleep(.5)
    pyautogui.click(active_window.left + 1140, active_window.top + 540)
    time.sleep(1.5)

    pyautogui.moveTo(active_window.left + 540, active_window.top + 300)
    pyautogui.mouseDown()
    pyautogui.moveTo(active_window.left + 890, active_window.top + 740)
    pyautogui.mouseUp()
    ctrl_c()
    time.sleep(0.5)  # 给系统一点反应时间

    # 解析剪贴板内容提取ISBN
    pasted_text = pyperclip.paste()
    print(f'这是剪切板：{pasted_text}')
    # 1. 定义关键词，这里把 SS 和 ISBN 都放进去，同时兼容中英文冒号
    keywords = [r"【ISBN】", r"ISBN编码[：:]", r"ISBN[：:]", r"SS[：:]", r"ss[：:]", r"ISBN", r"isbn"]

    # 2. 将文本中的换行符替换为空格，防止关键词被换行打断
    pasted_text = pasted_text.replace('\n', ' ')

    for keyword in keywords:
        # 3. 使用正则表达式查找：关键词 + 提取后面紧跟着的数字或字母X
        # \s* 表示允许关键词后有空格，([\dX]+) 表示提取连续的数字或字母X
        pattern = keyword + r"\s*([\dX]+)"
        match = re.search(pattern, pasted_text, re.IGNORECASE)  # re.IGNORECASE 忽略大小写

        if match:
            found_isbn = match.group(1)
            print(f"🎯 已查询到ISBN/SS号: {found_isbn}")
            return found_isbn

    print("❌ 未找到相关号码")
    play_alert('voice/isbn_alert.mp3')
    return None


# 从觅知音拿到书名和ss 然后拼接
def get_info_from_mizhiyin():
    """切换到觅知音，提取书名和SS并返回拼接好的字符串"""
    mizhiyin_hwnd = find_target_hwnd('云飞阁2.1')
    if not mizhiyin_hwnd:
        print("❌ 未找到觅知音窗口")
        return None

    # 激活窗口并获取坐标
    activate_window(mizhiyin_hwnd)
    left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)
    print("✅ 觅知音窗口已激活到前台！")

    # 觅知音到前台了 先点击首页 确保能检测到
    time.sleep(.5)
    pyautogui.click(left + 40, top + 73)

    # 检测觅知音书籍信息框有没有出现书名信息
    timeout_start = time.time()
    while not _stop_all:
        if time.time() - timeout_start > 30:
            print("⏰ 等待超时(30秒)，觅知音未能读取剪贴板")
            return None
        if has_black_pixel(region=(left + 15, top + 230, 60, 15)):
            print("✅ 觅知音已读取剪切板")
            break
        else:
            print("⏳ 觅知音你快点读剪切板啊！")
        time.sleep(.5)
    # 觅知音有点延迟 等待一下
    time.sleep(1.5)
    # 点击觅知音的书籍信息
    pyautogui.click(left + 70, top + 280)
    time.sleep(1)

    # 复制信息
    ctrl_a()
    ctrl_c()
    time.sleep(0.5)

    # 粘贴并提取书名+ss
    pasted_text = pyperclip.paste()
    book_message = get_bookname_ss(pasted_text)

    # 如果有ss才是确定有信息
    if book_message['ss_number']:
        global current_book_info
        current_book_info = book_message
    else:
        play_alert('voice/none_info.mp3', 4000)
        return False

    # 拼接书名和SS
    return book_message
    # return f"{book_message['book_name']}_{book_message['ss_number']}"


# 拿到完整书名 复制到百度网盘 检索有没有这本书
def chek_net_disk_resource(book_message, zip=None, send_pdf=None):
    global global_net_disk_hwnd
    time.sleep(1.5)  # 就是因为有的网盘反应慢 立刻打开网盘就是搜索不到
    if not book_message:
        print("❌ 参数传递失败 没有拿到书名信息")
        return None

    # 这里有问题 网盘这个关键字检索有问题 直接找ss吧 这个不会错的
    ss_number = book_message['ss_number']

    maximize_baidu_netdisk()

    # 这里试一下点击传输 再点击首页 刷新下网盘
    time.sleep(1)
    pyautogui.click(30,196)
    time.sleep(.5)
    pyautogui.click(30,132)

    # 这里检测1698,73 是不是这个颜色#FFF6E8 每0.5s 右上角黄色的会员
    timeout_start = time.time()
    while not _stop_all:
        if time.time() - timeout_start > 30:
            print("⏰ 等待页面加载超时(30秒)，跳过")
            break
        if pyautogui.pixelMatchesColor(1698, 73, (255, 246, 232)):
            break
        time.sleep(.5)


    # 点击搜索框
    pyautogui.click(270, 65)
    ctrl_a()
    pyperclip.copy(ss_number)
    time.sleep(.5)
    ctrl_v()
    time.sleep(4)

    if not send_pdf:
        pyautogui.click(268, 214)
        time.sleep(1)

    # 这个逻辑不对 没有搜索到结果的时候 f2重命名+复制 导致两个参数穿得都一样！
    # 153，311 检查这个位置是不是 #ffff
    pixel_color = pyautogui.pixel(153, 311)
    r, g, b = pixel_color
    print(f"当前坐标 (153, 311) 的颜色 RGB 值为: {pixel_color}")

    # 设定一个容差值，比如大于等于 250 就算作白色（防止轻微的压缩色差）
    # 如果你需要绝对的纯白，可以把 250 改成 255
    if r >= 250 and g >= 250 and b >= 250 and not zip:
        print("✅ 检测到该位置是白色 (#fff)！ 说明搜索结果为空")
        return False
    else:
        print("❌ 该位置不是白色。 或者该去找zip了")

    # 这里添加一个检测zip文件书名的方法
    if zip:
        # 先点击其他这里 找到zip
        pyautogui.click(505, 220)
        time.sleep(0.1)
        pyautogui.click(942, 315)
        time.sleep(0.5)
        pyautogui.press('esc')
        time.sleep(0.1)
        ctrl_c()
        first_result = pyperclip.paste()
        print(f"网盘第一个检索结果（zip)：{first_result}")
        check_res_one = match_book_file(book_message['ss_number'], first_result)
        if check_res_one:
            print('✨第一个就是')
            return True

    pyautogui.press('esc')
    time.sleep(0.1)
    pyautogui.click(905, 315)
    time.sleep(0.5)
    pyautogui.press('esc')
    time.sleep(0.1)
    ctrl_c()
    first_result = pyperclip.paste()
    print(f"网盘第一个检索结果：{first_result}")
    check_res_one = match_book_file(book_message, first_result)
    if check_res_one:
        print('✨第一个就是')
        return True

    pyautogui.press('esc')
    time.sleep(0.5)
    pyautogui.click(904, 374)
    time.sleep(0.5)
    pyautogui.press('esc')
    time.sleep(0.5)
    ctrl_c()
    second_result = pyperclip.paste()
    print(f"网盘第二个检索结果：{second_result}")
    check_res_two = match_book_file(book_message, second_result)
    if check_res_two:
        print('✨第二个就是')
        return True

    pyautogui.press('esc')
    time.sleep(0.5)
    pyautogui.click(905, 432)
    time.sleep(0.5)
    pyautogui.press('esc')
    time.sleep(0.5)
    ctrl_c()
    third_result = pyperclip.paste()
    print(f"网盘第三个检索结果：{third_result}")
    check_res_three = match_book_file(book_message, third_result)
    if check_res_three:
        print('✨第三个就是')
        return True
    else:
        print('网盘中没有找到资源 返回觅知音获取！')
        return False


# 觅知音发pdf
def send_pdf():
    file_type = check_file_type()
    print(f"当前文件类型是{file_type}")
    if file_type == 'pdf':
        mizhiyin_hwnd = find_target_hwnd('云飞阁2.1')
        activate_window(mizhiyin_hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)

        time.sleep(2)
        pyautogui.click(left + 415, top + 480)
        time.sleep(1)
        pyautogui.click(left + 235, top + 190)

        book_message = get_info_from_mizhiyin()
        print(f"pdf已转存,书籍信息：{book_message}")

        if not book_message:
            print("❌ 没有获取到书籍信息")
            return

        detect_region = (left + 311, top + 127, 25, 15)

        timeout_start = time.time()
        while not _stop_all:
            if time.time() - timeout_start > 60:
                print("⏰ 等待转存超时(60秒)，跳过")
                break
            if has_black_pixel(region=detect_region):
                print("✅ 觅知音转存成功")
                break
            else:
                print("⏳ 觅知音还没转存好嘛？")
            time.sleep(.5)

        # 转存好后 先把网盘最大化 设为活动应用
        maximize_baidu_netdisk()

        recycle_check_four_file(current_book_info, current_xianguanjia_hwnd)


# 觅知音发zip
def send_zip():
    # 1. 先确定类型是pdf
    file_type = check_file_type()
    print(f"当前文件类型是{file_type}")

    if file_type == 'zip':
        mizhiyin_hwnd = find_target_hwnd('云飞阁2.1')
        activate_window(mizhiyin_hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)

        time.sleep(2)
        pyautogui.click(left + 415, top + 480)

        time.sleep(1)
        pyautogui.click(left + 235, top + 190)

        # 4. 还是从觅知音这里获取书籍的信息 拿到网盘去比对
        book_message = get_info_from_mizhiyin()
        print(f"pdf已转存,书籍信息：{book_message}")

        # 5. 保险还是做一下吧
        if not book_message:
            print("❌ 没有获取到书籍信息")
            return

        # 6. 先去资源管理器 把所有的书都删掉
        clean_ebook_folder()

        # 7. 检测zip转存 然后在用书名 isbn去找
        detect_region = (left + 311, top + 127, 25, 15)

        timeout_start = time.time()
        while not _stop_all:
            if time.time() - timeout_start > 60:
                print("⏰ 等待转存超时(60秒)，跳过")
                break
            if has_black_pixel(region=detect_region):
                print("✅ 觅知音转存成功")
                break
            else:
                print("⏳ 觅知音还没转存好嘛？")
            time.sleep(.5)

        if _stop_all:
            return
        check_res = chek_net_disk_resource(book_message, zip=True)  #
        print(f'check_res 是不是True啊{check_res}')
        shipped = False
        if check_res:
            pyautogui.press('esc')
            time.sleep(1)
            pyautogui.click(867, 312)
            time.sleep(1)

            download_complete = detect_net_disk_progress()

            if download_complete:
                upload_res = detect_unzip()
                if upload_res:
                    maximize_baidu_netdisk()
                    time.sleep(2)

                    upload_result = detect_net_disk_progress()
                    print(f'网盘上传完成: {upload_result}')
                    if upload_result:
                        global current_book_info

                        # 点传输再点首页 刷新下网盘
                        pyautogui.click(31, 202)
                        time.sleep(.5)
                        pyautogui.click(32, 124)
                        check_white_point(155, 293)

                        file_positions = [
                            (1120, 417),
                            (1120, 475),
                            (1120, 533),
                            (1120, 594),
                        ]
                        for pos_x, pos_y in file_positions:
                            time.sleep(.5)
                            pyautogui.moveTo(pos_x, pos_y)
                            # 这里·按下esc没反应 要不要加个点击？！！
                            pyautogui.press('esc')
                            time.sleep(.3)
                            pyautogui.click()   # 这次点击是点击重命名
                            time.sleep(.3)      # 等待重命名框完全弹出
                            ctrl_c()
                            bookname = pyperclip.paste()
                            if match_book_file(current_book_info['ss_number'], bookname):
                                click_share_link('zip')
                                back_to_ship(current_xianguanjia_hwnd)
                                shipped = True
                                break
        if not shipped and not _stop_all:
            print("⚠️ zip发货流程失败，发送异常通知")
            try:
                hwnd = current_xianguanjia_hwnd
                if hwnd:
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                    win32gui.SetForegroundWindow(hwnd)
                    time.sleep(1)
                    rect = win32gui.GetWindowRect(hwnd)
                    pyautogui.click(rect[0] + 500, rect[1] + 765)
                    time.sleep(0.3)
                    pyperclip.copy("抱歉，当前发货流程异常，AI托管已自动跳过，请稍等客服给您处理。")
                    time.sleep(0.2)
                    ctrl_v()
                    time.sleep(0.3)
                    pyautogui.press('enter')
                    print("📨 已发送发货异常通知")
            except Exception as e:
                print(f"发送异常通知失败: {e}")


# 清理电子书文件夹
def clean_ebook_folder():
    ebook_file_folder_hwnd = find_target_hwnd("电子书1")
    if not ebook_file_folder_hwnd:
        print(f"没有找到对应句柄窗口！")
        return
    activate_window(ebook_file_folder_hwnd)
    # left, top, right, bottom = win32gui.GetWindowRect(ebook_file_folder_hwnd)
    print("✅ 电子书1窗口已激活到前台！")
    ctrl_a()
    pyautogui.press('del')
    print("✅ 文件夹已清理")


# 从闲鱼客户端获取信息自动发货程序
def auto_ship():
    global _active_thread
    _active_thread = threading.current_thread()
    try:
        if sys.modules["__main__"]._stop_all:
            return
        time.sleep(2)
        order_status = match_order_status()
        if order_status != "待发货":
            return

        if sys.modules["__main__"]._stop_all:
            return
        time.sleep(.5)
        isbn = extract_isbn_from_xianguanjia()
        if not isbn:
            print("⚠️ 未能提取到ISBN，流程终止")
            return

        if sys.modules["__main__"]._stop_all:
            return
        pyperclip.copy(isbn)

        book_info_str = get_info_from_mizhiyin()
        if book_info_str:
            print(f"✅ 最终获取到的书籍信息: {book_info_str}")
            print("✅ 最终结果已复制到剪贴板！")

        if sys.modules["__main__"]._stop_all:
            return
        time.sleep(2)
        # 从网盘获取发货
        global current_xianguanjia_hwnd
        net_disk_resource = chek_net_disk_resource(book_info_str)
        if net_disk_resource:
            click_share_link()
            time.sleep(1)
            win32gui.ShowWindow(global_net_disk_hwnd, win32con.SW_MINIMIZE)
            time.sleep(1)
            back_to_ship(current_xianguanjia_hwnd)
            return

        if sys.modules["__main__"]._stop_all:
            return
        # 检查文件类型
        file_type = check_file_type()
        if file_type == 'pdf':
            send_pdf()
            return

        if file_type == 'zip':
            send_zip()
            return

        global current_book_info
        current_book_info = None
        current_xianguanjia_hwnd = None

    except Exception as e:
        play_alert('voice/error_alert.mp3')
        print("\n❌ 程序发生严重错误！")
        print(traceback.format_exc())


# 从觅知音客户端获取信息自动发货
def asure_mizhiyin_resource():
    global _active_thread
    _active_thread = threading.current_thread()
    pythoncom.CoInitialize()
    try:
        if sys.modules["__main__"]._stop_all:
            return
        time.sleep(2)
        # 先拿到闲鱼客户端句柄
        global current_xianguanjia_hwnd
        """从闲鱼管家窗口提取并返回ISBN"""
        active_window = gw.getActiveWindow()
        current_xianguanjia_hwnd = active_window._hWnd
        time.sleep(1)

        # 把觅知音调到前台
        if sys.modules["__main__"]._stop_all:
            return
        mizhiyin_hwnd = find_target_hwnd('云飞阁2.1')
        activate_window(mizhiyin_hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)
        time.sleep(1)

        # 然后要拿到觅知音这里的书籍信息 去网盘查询
        if sys.modules["__main__"]._stop_all:
            return
        book_info_str = get_info_from_mizhiyin()
        if book_info_str:
            print(f"✅ 最终获取到的书籍信息: {book_info_str}")
            print("✅ 最终结果已复制到剪贴板！")

        if sys.modules["__main__"]._stop_all:
            return
        time.sleep(1)
        # 从网盘获取发货
        net_disk_resource = chek_net_disk_resource(book_info_str)
        if net_disk_resource:
            # 这边再点吧
            click_share_link()
            time.sleep(1)
            win32gui.ShowWindow(global_net_disk_hwnd, win32con.SW_MINIMIZE)
            time.sleep(1)
            back_to_ship(current_xianguanjia_hwnd)
            return

        if sys.modules["__main__"]._stop_all:
            return
        # 如果网盘没有就会回到觅知音转存发货
        # 检查文件类型
        file_type = check_file_type()
        if file_type == 'pdf':
            send_pdf()
            return

        if file_type == 'zip':
            send_zip()
            return

        global current_book_info
        current_book_info = None
        current_xianguanjia_hwnd = None

    except Exception as e:
        play_alert('voice/error_alert.mp3')
        print("\n❌ 程序发生严重错误！")
        print(traceback.format_exc())

    finally:
        # 3. (可选但推荐) 函数执行完毕后释放 COM 资源
        pythoncom.CoUninitialize()

_auto_monitoring = False
_auto_minimize = True
_stop_all = False
_active_thread = None


def _force_stop():
    global _active_thread, _auto_monitoring, _stop_all
    _auto_monitoring = False
    _stop_all = True
    thread = _active_thread
    _active_thread = None
    if thread and thread is not threading.current_thread():
        tid = thread.ident
        if tid:
            ret = ctypes.pythonapi.PyThreadState_SetAsyncExc(
                ctypes.c_ulong(tid), ctypes.py_object(SystemExit))
            if ret == 0:
                print("⚠️ 强制停止失败：线程不存在")
            elif ret > 1:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(tid), None)
                print("⚠️ 强制停止异常")
    print("🛑 所有程序已强制停止")


class Watchdog:
    def __init__(self, timeout=120):
        self.timeout = timeout
        self.last_feed = time.time()
        self.expired = False
        self._stopped = False
        self._monitor_thread = None

    def feed(self):
        self.last_feed = time.time()

    def stop(self):
        self._stopped = True
        self.expired = True

    def start(self):
        self.last_feed = time.time()
        self.expired = False
        self._stopped = False
        def _run():
            while _auto_monitoring and not self._stopped:
                if time.time() - self.last_feed > self.timeout:
                    self.expired = True
                    print("⏰ 看门狗超时！当前流程已卡住2分钟")
                    return
                time.sleep(1)
        self._monitor_thread = threading.Thread(target=_run, daemon=True)
        self._monitor_thread.start()


def _send_watchdog_error(active_window):
    """看门狗超时后给客户发送异常通知"""
    try:
        pyautogui.click(active_window.left + 500, active_window.top + 765)
        time.sleep(0.3)
        pyperclip.copy("抱歉，当前发货流程异常，AI托管已自动跳过，请稍等客服给您处理。")
        time.sleep(0.2)
        ctrl_v()
        time.sleep(0.3)
        pyautogui.press('enter')
        print("📨 已发送发货异常通知")
    except Exception as e:
        print(f"发送异常通知失败: {e}")


def auto_monitor():
    global _auto_monitoring, _active_thread
    _active_thread = threading.current_thread()
    from useless import click_active_message, recheck_shop_messages

    while _auto_monitoring and not _stop_all:
        wd = Watchdog(30)
        wd.start()
        wd.feed()
        try:
            result = click_active_message()
            if result is True:
                wd.feed()
                while _auto_monitoring and not _stop_all:
                    if wd.expired:
                        try:
                            win = gw.getActiveWindow()
                            if win:
                                _send_watchdog_error(win)
                        except:
                            pass
                        break

                    time.sleep(1)
                    isbn = extract_isbn_from_xianguanjia()
                    if not isbn:
                        time.sleep(3)
                        break
                    wd.feed()

                    pyperclip.copy(isbn)
                    book_info_str = get_info_from_mizhiyin()
                    if not book_info_str:
                        time.sleep(3)
                        break
                    wd.feed()

                    global current_xianguanjia_hwnd
                    net_disk_resource = chek_net_disk_resource(book_info_str)
                    if net_disk_resource:
                        link = click_share_link()
                        if link is None:
                            print("⚠️ 获取分享链接失败，跳过当前客户")
                            break
                        time.sleep(1)
                        win32gui.ShowWindow(global_net_disk_hwnd, win32con.SW_MINIMIZE)
                        time.sleep(1)
                        back_to_ship(current_xianguanjia_hwnd)
                        time.sleep(3)
                        wd.feed()
                        more = recheck_shop_messages()
                        if more is True:
                            continue
                        break

                    file_type = check_file_type()
                    if file_type == 'pdf':
                        send_pdf()
                    elif file_type == 'zip':
                        send_zip()
                    wd.feed()

                    more = recheck_shop_messages()
                    if more is True:
                        continue
                    break
            hwnd = current_xianguanjia_hwnd
            if not hwnd:
                try:
                    win = gw.getActiveWindow()
                    if win and ("闲管家" in win.title or "闲鱼" in win.title):
                        hwnd = win._hWnd
                    else:
                        hwnd = None
                except:
                    hwnd = None
            if hwnd and _auto_minimize:
                win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
                print("📦 闲管家已最小化，等待新消息")
            if hwnd == current_xianguanjia_hwnd:
                current_xianguanjia_hwnd = None
            time.sleep(3)
        except Exception as e:
            print(f"自动监控异常: {e}")
            time.sleep(3)
        finally:
            wd.stop()


start_auto_monitoring_btn = None
stop_auto_monitoring_btn = None


def set_ai_buttons(start_btn, stop_btn):
    global start_auto_monitoring_btn, stop_auto_monitoring_btn
    start_auto_monitoring_btn = start_btn
    stop_auto_monitoring_btn = stop_btn


def start_auto_monitoring():
    global _auto_monitoring, _stop_all
    if _auto_monitoring:
        print("⏳ AI托管已在运行中")
        return
    _auto_monitoring = True
    _stop_all = False
    if start_auto_monitoring_btn:
        start_auto_monitoring_btn.set_enabled(False)
    if stop_auto_monitoring_btn:
        stop_auto_monitoring_btn.set_enabled(True)
    threading.Thread(target=auto_monitor, daemon=True).start()
    play_alert('voice/ai_on.mp3')
    print("🚀 AI托管已启动")


def stop_auto_monitoring():
    global _auto_monitoring
    _auto_monitoring = False
    if stop_auto_monitoring_btn:
        stop_auto_monitoring_btn.set_enabled(False)
    if start_auto_monitoring_btn:
        start_auto_monitoring_btn.set_enabled(True)
    play_alert('voice/ai_off.mp3')
    print("⏹️ AI托管已停止")


# --- 下面是创建 UI 界面的代码 ---

# 全局热键常量
MOD_CONTROL = 0x0002
WM_HOTKEY = 0x0312
VK_F1 = 0x70
VK_F2 = 0x71
VK_F11 = 0x7A
VK_F12 = 0x7B
HOTKEY_ID_AUTO_SHIP = 1001
HOTKEY_ID_MANUAL_SHIP = 1002

VK_RCONTROL = 0xA3

_hook_handle = None
_keyboard_hook_callback = None


def register_global_hotkeys(root):
    global _hook_handle, _keyboard_hook_callback

    user32 = ctypes.windll.user32

    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_int64, ctypes.c_int64, ctypes.c_uint]
    user32.SetWindowsHookExW.restype = ctypes.c_int64
    user32.CallNextHookEx.argtypes = [ctypes.c_int64, ctypes.c_int, ctypes.c_uint, ctypes.c_int64]
    user32.CallNextHookEx.restype = ctypes.c_int64
    user32.UnhookWindowsHookEx.argtypes = [ctypes.c_int64]
    user32.UnhookWindowsHookEx.restype = ctypes.c_int

    LowLevelKeyboardProc = ctypes.WINFUNCTYPE(ctypes.c_int64, ctypes.c_int, ctypes.c_uint, ctypes.c_int64)

    @LowLevelKeyboardProc
    def hook_proc(nCode, wParam, lParam):
        global _stop_all
        if nCode >= 0 and wParam == 0x0100:
            vk = ctypes.cast(lParam, ctypes.POINTER(ctypes.c_uint)).contents.value
            if vk == VK_RCONTROL:
                _force_stop()
                if stop_auto_monitoring_btn:
                    stop_auto_monitoring_btn.set_enabled(False)
                if start_auto_monitoring_btn:
                    start_auto_monitoring_btn.set_enabled(True)
                return 1
            ctrl_pressed = (user32.GetAsyncKeyState(0x11) & 0x8000) != 0
            if ctrl_pressed:
                if vk == VK_F1:
                    _stop_all = False
                    threading.Thread(target=auto_ship, daemon=True).start()
                    return 1
                elif vk == VK_F2:
                    _stop_all = False
                    threading.Thread(target=asure_mizhiyin_resource, daemon=True).start()
                    return 1
            else:
                if vk == VK_F11:
                    _stop_all = False
                    threading.Thread(target=start_auto_monitoring, daemon=True).start()
                    return 1
                elif vk == VK_F12:
                    threading.Thread(target=stop_auto_monitoring, daemon=True).start()
                    return 1
        return user32.CallNextHookEx(0, nCode, wParam, lParam)

    _keyboard_hook_callback = hook_proc
    _hook_handle = user32.SetWindowsHookExW(13, ctypes.cast(_keyboard_hook_callback, ctypes.c_void_p).value, 0, 0)

    if not _hook_handle:
        print("热键钩子设置失败")

    atexit.register(unregister_global_hotkeys)


def unregister_global_hotkeys():
    global _hook_handle, _keyboard_hook_callback
    if _hook_handle:
        ctypes.windll.user32.UnhookWindowsHookEx(_hook_handle)
        _hook_handle = None
    _keyboard_hook_callback = None


class RoundedButton:
    def __init__(self, parent, text, command, bg="#3A3A3C", fg="white",
                 hover_bg="#48484A", disabled_bg="#2C2C2E", disabled_fg="#636366",
                 icon_type=None,
                 width=200, height=45, radius=22):
        self.parent = parent
        self.text = text
        self.command = command
        self.bg = bg
        self.fg = fg
        self.hover_bg = hover_bg
        self.disabled_bg = disabled_bg
        self.disabled_fg = disabled_fg
        self.icon_type = icon_type
        self.width = width
        self.height = height
        self.radius = radius
        self.enabled = True

        parent_bg = parent.cget('bg')
        self.canvas = tk.Canvas(parent, width=width, height=height,
                                 bg=parent_bg, highlightthickness=0, bd=0,
                                 cursor="hand2")

        self._draw(bg, fg)

        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Enter>", self._on_enter)
        self.canvas.bind("<Leave>", self._on_leave)

    def _draw_icon(self, cx, cy):
        circle_colors = {
            "green": "#34C759",
            "blue": "#007AFF",
            "red": "#FF3B30",
            "orange": "#FF9500",
        }
        if self.icon_type in circle_colors:
            dot_color = circle_colors[self.icon_type]
            r = 5
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=dot_color, outline=dot_color)

    def _draw(self, color, text_color=None):
        if text_color is None:
            text_color = self.fg
        self.canvas.delete("all")
        points = self._rounded_rect_points(0, 0, self.width, self.height, self.radius)
        self.canvas.create_polygon(points, fill=color, outline=color, smooth=True)

        if self.icon_type:
            icon_x = 26
            icon_y = self.height // 2
            self._draw_icon(icon_x, icon_y)
            self.canvas.create_text(icon_x + 18, icon_y, text=self.text,
                                     fill=text_color, font=("微软雅黑", 11),
                                     anchor="w")
        else:
            self.canvas.create_text(self.width / 2, self.height / 2, text=self.text,
                                     fill=text_color, font=("微软雅黑", 11))

    def _rounded_rect_points(self, x1, y1, x2, y2, r):
        return [
            x1 + r, y1, x2 - r, y1,
            x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2,
            x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r,
            x1, y1 + r, x1, y1,
        ]

    def _on_enter(self, event):
        if self.enabled:
            self._draw(self.hover_bg)

    def _on_leave(self, event):
        if self.enabled:
            self._draw(self.bg)

    def _on_click(self, event):
        if self.enabled and self.command:
            threading.Thread(target=self.command, daemon=True).start()

    def set_enabled(self, enabled):
        self.enabled = enabled
        if enabled:
            self.canvas.config(cursor="hand2")
            self._draw(self.bg, self.fg)
        else:
            self.canvas.config(cursor="no")
            self._draw(self.disabled_bg, self.disabled_fg)


class PrintToBox:
    def __init__(self, text_widget, root, max_lines=500):
        self.text_widget = text_widget
        self.root = root
        self.max_lines = max_lines

    def write(self, message):
        if threading.current_thread() is threading.main_thread():
            self._insert(message)
        else:
            self.root.after(0, self._insert, message)

    def _insert(self, message):
        self.text_widget.insert(tk.END, message)

        current_lines = int(self.text_widget.index('end-1c').split('.')[0])
        if current_lines > self.max_lines:
            self.text_widget.delete("1.0", "2.0")

        self.text_widget.see(tk.END)
        self.text_widget.update_idletasks()

    def flush(self):
        pass


def create_ui():
    root = tk.Tk()
    root.title("闲鱼自动发货助手")
    root.geometry("480x560")
    root.configure(bg="#1C1C1E")

    title_frame = tk.Frame(root, bg="#2C2C2E", height=55)
    title_frame.pack(fill=tk.X)
    title_frame.pack_propagate(False)

    title_center = tk.Frame(title_frame, bg="#2C2C2E")
    title_center.place(relx=0.5, rely=0.5, anchor="center")

    title_icon = tk.Label(title_center, text="⚡", bg="#2C2C2E",
                          fg="#FFD700", font=("微软雅黑", 14))
    title_icon.pack(side=tk.LEFT, padx=(0, 4))
    title_label = tk.Label(title_center, text="闲鱼自动发货助手", bg="#2C2C2E",
                           fg="#F2F2F7", font=("微软雅黑", 15, "bold"))
    title_label.pack(side=tk.LEFT)

    # ========== 快捷操作区 ==========
    section1 = tk.Frame(root, bg="#1C1C1E")
    section1.pack(fill=tk.X, pady=(12, 2))

    group_label1 = tk.Label(section1, text="▎快捷操作", bg="#1C1C1E",
                            fg="#AEAEB2", font=("微软雅黑", 9, "bold"),
                            anchor="w")
    group_label1.pack(fill=tk.X, padx=30, pady=(0, 6))

    btn_frame = tk.Frame(root, bg="#1C1C1E")
    btn_frame.pack(fill=tk.X)

    btn_inner = tk.Frame(btn_frame, bg="#1C1C1E")
    btn_inner.pack(expand=True)

    btn1 = RoundedButton(btn_inner, "自动发货", auto_ship,
                         bg="#3A3A3C", hover_bg="#48484A", icon_type="green",
                         width=185, height=42, radius=21)
    btn1.canvas.pack(side=tk.LEFT, padx=5)

    btn2 = RoundedButton(btn_inner, "手动查书发货", asure_mizhiyin_resource,
                         bg="#3A3A3C", hover_bg="#48484A", icon_type="blue",
                         width=185, height=42, radius=21)
    btn2.canvas.pack(side=tk.LEFT, padx=5)

    shortcut1 = tk.Frame(root, bg="#1C1C1E")
    shortcut1.pack(fill=tk.X, pady=(2, 8))
    tk.Label(shortcut1, text="Ctrl+F1 自动发货          Ctrl+F2 手动查书发货",
             bg="#1C1C1E", fg="#636366", font=("微软雅黑", 9)).pack()

    # ========== AI 自动托管区 ==========
    section2 = tk.Frame(root, bg="#1C1C1E")
    section2.pack(fill=tk.X, pady=(2, 2))

    group_label2 = tk.Label(section2, text="▎AI 自动托管", bg="#1C1C1E",
                            fg="#AEAEB2", font=("微软雅黑", 9, "bold"),
                            anchor="w")
    group_label2.pack(fill=tk.X, padx=30, pady=(0, 6))

    auto_frame = tk.Frame(root, bg="#1C1C1E")
    auto_frame.pack(fill=tk.X)

    auto_inner = tk.Frame(auto_frame, bg="#1C1C1E")
    auto_inner.pack(expand=True)

    btn_start_ai = RoundedButton(auto_inner, "开始AI托管", start_auto_monitoring,
                                 bg="#3A3A3C", hover_bg="#48484A", icon_type="orange",
                                 disabled_bg="#2C2C2E",
                                 width=185, height=42, radius=21)
    btn_start_ai.canvas.pack(side=tk.LEFT, padx=5)

    btn_stop_ai = RoundedButton(auto_inner, "停止AI托管", stop_auto_monitoring,
                                bg="#3A3A3C", hover_bg="#48484A", icon_type="red",
                                disabled_bg="#2C2C2E",
                                width=185, height=42, radius=21)
    btn_stop_ai.canvas.pack(side=tk.LEFT, padx=5)
    btn_stop_ai.set_enabled(False)

    set_ai_buttons(btn_start_ai, btn_stop_ai)

    mode_frame = tk.Frame(auto_frame, bg="#1C1C1E")
    mode_frame.pack(fill=tk.X, pady=(4, 0))
    minimize_label = tk.Label(mode_frame, text="🌙 晚间托管模式", fg="#D1D1D6",
                               bg="#1C1C1E", font=("微软雅黑", 9), cursor="hand2")
    minimize_label.pack(side=tk.LEFT, padx=(20, 0))

    def toggle_minimize():
        global _auto_minimize
        _auto_minimize = not _auto_minimize
        minimize_label.config(text="🌙 晚间托管模式" if _auto_minimize else "☀️ 日间托管模式")

    minimize_label.bind("<Button-1>", lambda e: toggle_minimize())

    shortcut2 = tk.Frame(root, bg="#1C1C1E")
    shortcut2.pack(fill=tk.X, pady=(2, 8))
    tk.Label(shortcut2, text="F11 开始AI托管    F12 停止AI托管",
             bg="#1C1C1E", fg="#636366", font=("微软雅黑", 9)).pack()

    register_global_hotkeys(root)

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Dark.Vertical.TScrollbar", background="#3A3A3C", troughcolor="#2C2C2E",
                    arrowcolor="#D1D1D6", bordercolor="#2C2C2E", lightcolor="#3A3A3C",
                    darkcolor="#2C2C2E")

    log_frame = tk.Frame(root, bg="#1C1C1E")
    log_frame.pack(padx=15, pady=(0, 12), fill=tk.BOTH, expand=True)

    log_label_frame = tk.Frame(log_frame, bg="#1C1C1E")
    log_label_frame.pack(fill=tk.X, pady=(0, 4))

    log_icon = tk.Label(log_label_frame, text="📋", bg="#1C1C1E",
                        fg="#AEAEB2", font=("微软雅黑", 9))
    log_icon.pack(side=tk.LEFT, padx=(0, 2))
    log_label = tk.Label(log_label_frame, text="运行日志", bg="#1C1C1E",
                         fg="#AEAEB2", font=("微软雅黑", 9, "bold"),
                         anchor="w")
    log_label.pack(side=tk.LEFT)

    log_inner = tk.Frame(log_frame, bg="#1C1C1E")
    log_inner.pack(fill=tk.BOTH, expand=True)

    log_box = tk.Text(log_inner, height=20,
                       bg="#2C2C2E", fg="#D1D1D6",
                       insertbackground="#D1D1D6",
                       font=("Consolas", 10),
                       relief="flat",
                       highlightbackground="#2C2C2E",
                       highlightthickness=1,
                       bd=0)
    log_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scrollbar = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=log_box.yview, style="Dark.Vertical.TScrollbar")
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    log_box.config(yscrollcommand=scrollbar.set)

    sys.stdout = PrintToBox(log_box, root, max_lines=500)

    root.mainloop()


create_ui()
