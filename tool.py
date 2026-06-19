import win32gui
import win32con
import time
import pyautogui
import numpy as np
import cv2
import pygetwindow as gw
import re
import pyperclip
import traceback
import sys
import os
import pygame
import win32process
import ctypes
import win32com.client
import pythoncom


def resource_path(relative_path):
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def cv_imread(path, flags=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), flags)


def _should_stop():
    return getattr(sys.modules.get("__main__", None), "_stop_all", False)

baidu_net_disk_hwnd = None


def activate_window(hwnd):
    """使用 AttachThreadInput 可靠地将窗口激活到前台"""
    if not win32gui.IsWindow(hwnd):
        print("句柄无效，窗口可能已经关闭了")
        return

    if win32gui.IsIconic(hwnd):
        print("窗口当前是最小化的，正在还原...")
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    current_tid = kernel32.GetCurrentThreadId()
    target_tid = win32process.GetWindowThreadProcessId(hwnd)[0]

    user32.AttachThreadInput(current_tid, target_tid, 1)

    user32.SetForegroundWindow(hwnd)
    user32.SetActiveWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)

    user32.AttachThreadInput(current_tid, target_tid, 0)

    print("窗口已激活到前台！")


def play_alert(sound_file, fadeout_ms=3000):
    pygame.mixer.init()
    pygame.mixer.music.load(resource_path(sound_file))
    pygame.mixer.music.play()
    pygame.mixer.music.fadeout(fadeout_ms)


# 显示窗口
def setWindowActive(hwnd):
    activate_window(hwnd)


# 找到百度网盘句柄函数
def find_target_hwnd(target_title):
    # target_title = "百度网盘"

    # 1. 尝试直接用标题找（Windows 会返回匹配到的第一个窗口，通常就是顶层或者最外层的）
    # 注意：FindWindow 的类名如果不确定，可以填 None，只通过标题找
    hwnd = win32gui.FindWindow(None, target_title)

    if hwnd:
        # 2. 为了保险，我们可以再往上找一层，确保拿到的是最顶级的父窗口
        # GetAncestor(..., 2) 意思是获取根窗口(Root Window)
        root_hwnd = win32gui.GetAncestor(hwnd, 2)
        print(f"找到目标句柄{root_hwnd}")
        return root_hwnd

    return 0


# 截图找消息红点
def find_message_red_dot_and_click(left, top, width, height, offset_x, offset_y):
    active_window = gw.getActiveWindow()

    time.sleep(0.1)
    screenshot = pyautogui.screenshot(region=(left, top, width, height))

    # 将截图转换为 OpenCV 格式 (numpy array)
    # pyautogui 截图是 RGB 格式，需要转为 BGR 才能用 OpenCV 处理
    img_np = np.array(screenshot)
    img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

    # 目标颜色 #FF4444 在 OpenCV(BGR) 中是 (68, 68, 255)
    # 我们给一点点容差 (+- 30)，防止因为压缩或抗锯齿导致颜色有细微偏差
    target_color_bgr = np.array([68, 68, 255])
    tolerance = 30

    lower_bound = target_color_bgr - tolerance
    upper_bound = target_color_bgr + tolerance

    # 创建掩膜：只保留在这个颜色范围内的像素
    mask = cv2.inRange(img_bgr, lower_bound, upper_bound)

    # 寻找非零像素的坐标 (也就是红色的位置)
    # coords 返回的是 (y, x) 格式的数组
    coords = cv2.findNonZero(mask)

    if coords is not None:
        # 获取第一个匹配到的点的坐标 (y, x)
        x, y = coords[0][0]

        # 计算在屏幕上的绝对坐标
        # 需要加上窗口的左上角偏移量
        # 偏移量需要根据实际情况调整
        final_x = active_window.left + x + offset_x
        final_y = active_window.top + y + offset_y

        print(f"🎯 发现红色消息提示! 坐标: {final_x}, {final_y}")

        return final_x, final_y
    else:
        print("ℹ️ 该区域未发现红色消息提示")
        return None, None


# 模板匹配（识别图片）
def match_template(screen_img, template_path, threshold=0.9):
    template_path = resource_path(template_path)
    template = cv_imread(template_path)
    if template is None:
        print(f"错误：找不到模板图片 {os.path.basename(template_path)}")
        return False, (None, None)

    result = cv2.matchTemplate(screen_img, template, cv2.TM_CCOEFF_NORMED)

    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    if max_val >= threshold:
        x, y = max_loc
        print(f"匹配成功: {os.path.basename(template_path)}, 坐标: ({x}, {y}), 相似度: {max_val:.2f}")
        return True
    else:
        print(f"匹配失败: {os.path.basename(template_path)}, 相似度: {max_val:.2f}")
        return False


# 复制
def ctrl_c():
    pyautogui.hotkey('ctrl', 'c')


# 全选
def ctrl_a():
    pyautogui.hotkey('ctrl', 'a')


# 粘贴
def ctrl_v():
    pyautogui.hotkey('ctrl', 'v')


# 识别觅知音里面的书籍信息获取书名和ss
def get_bookname_ss(text):
    """
    从剪贴板文本中提取书名和SS编号

    参数:
        text: 剪贴板文本内容

    返回:
        dict: 包含 'book_name' 和 'ss_number' 的字典
    """
    result = {
        'book_name': None,
        'ss_number': None
    }

    # 提取书名（第一行非空内容）
    lines = text.strip().split('\n')
    for line in lines:
        line = line.strip()
        if line and not line.startswith(('SS：', 'SS:', '作者', '出版社', '年份', '页数', 'ISBN')):
            result['book_name'] = line
            break

    # 提取SS编号
    ss_pattern = re.compile(r'SS[：:]?\s*(\d+)', re.IGNORECASE)
    match = ss_pattern.search(text)
    if match:
        result['ss_number'] = match.group(1)
    print("提取结果：")
    print(f"书名: {result['book_name']}")
    print(f"SS编号: {result['ss_number']}")
    return result


# 匹配书名_ss 和 网盘搜索的结果
# 第一个是传入的觅知音的书名 第二个是网盘的
# 传入的觅知音书名不要合并 就是原始格式 方便后面用ss找
def match_book_file(target_keyword, found_filename):
    """
    核心逻辑：直接判断网盘文件名中是否包含目标关键词
    """
    # 1. 兜底处理：如果网盘没搜到结果，直接返回 False
    print(f'检测目标字段为: {target_keyword}')
    if not found_filename:
        print("⚠️ 网盘未搜索到相关结果，跳过匹配。")
        return False

    # 2. 提取目标关键词字符串
    # 如果传入的是字典，优先取里面的 ss_number（如果没有 ss_number 就取 book_name）
    # 如果传入的是字符串，直接使用该字符串
    target_str = ""
    if isinstance(target_keyword, dict):
        target_str = target_keyword.get('ss_number') or target_keyword.get('book_name', '')
    else:
        target_str = str(target_keyword)

    target_str = str(target_str).strip()
    if not target_str:
        print("⚠️ 目标关键词为空，无法匹配。")
        return False

    # 3. 预处理网盘文件名（去掉 .zip/.pdf 等后缀，并去除首尾空格）
    clean_filename = re.sub(r'\.[^.]+$', '', str(found_filename)).strip()
    print(f"🔍 开始匹配 | 网盘文件: {clean_filename}")

    # 4. 核心匹配：直接看文件名里有没有包含这个目标关键词
    if target_str in clean_filename:
        print(f"✅ 匹配成功！目标关键词 '{target_str}' 存在于文件名中。")
        return True
    else:
        print(f"❌ 匹配失败。目标关键词 '{target_str}' 未在文件名中找到。")
        return False


# 分享链接
def click_share_link(zip=None):
    if _should_stop():
        return None
    if zip:
        pyautogui.click(1336, 182)
        time.sleep(2)
        pyautogui.click(1262, 749)
        time.sleep(1)
        detect_share_success()
    else:
        pyautogui.click(1430, 215)
        time.sleep(2)
        pyautogui.click(1270, 750)
        time.sleep(1)
        detect_share_success()
    if _should_stop():
        return None
    # pyautogui.hotkey('alt', 'f4')
    # 不要用altf4了 可能会出bug关闭掉咸鱼和觅知音
    pyautogui.click(1334,242)  # 通过点击固定位置关闭吧
    full_address = pyperclip.paste()
    if not full_address or "pan.baidu.com" not in full_address:
        print(f"⚠️ 未获取到有效分享链接(当前剪贴板: {full_address[:50]})，重试一次")
        time.sleep(1)
        pyautogui.click(1270, 750)
        time.sleep(1)
        detect_share_success()
        if _should_stop():
            return None
        time.sleep(1)  # 这里检测成功了 网盘万一粘贴慢了 就会退出 导致没粘贴上!
        # pyautogui.hotkey('alt', 'f4')
        pyautogui.click(1334,242)  # 通过点击固定位置关闭吧
        if not full_address or "pan.baidu.com" not in full_address:
            print(f"❌ 重试后仍未获取到有效分享链接，跳过")
            return None
    return full_address


# 检测是不是分享成功了
def detect_share_success():
    target_color = (11, 214, 167)
    region = (888, 333, 90, 90)
    timeout_start = time.time()
    while not getattr(sys.modules.get("__main__", None), "_stop_all", False):
        if time.time() - timeout_start > 30:
            print("⏰ 分享检测超时(30秒)，跳过")
            return
        if check_color_in_region(target_color, region, 15):
            print("✅ 检测到目标颜色！分享成功。")
            time.sleep(0.8)
            share_link = pyperclip.paste()
            print(f"当前分享链接为: {share_link}")
            break
        else:
            print("没有分享成功，重试...")
            pyautogui.click(1274, 746)
        time.sleep(0.5)


# 返回闲鱼粘贴链接发货
def back_to_ship(hwnd):
    minimize_baidu_netdisk()

    net_disk_link = pyperclip.paste()
    if not net_disk_link or "pan.baidu.com" not in net_disk_link:
        print(f"❌ 剪贴板中无有效分享链接，跳过发货")
        return

    net_disk_link = remove_pdf_prefix(net_disk_link)
    pyperclip.copy(net_disk_link)

    if _should_stop():
        return
    time.sleep(2)
    activate_window(hwnd)
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    pyautogui.click(left + 800, top + 770)
    time.sleep(.5)
    pyautogui.press('esc')
    time.sleep(.5)
    pyautogui.click(left + 800, top + 770)

    if _should_stop():
        return
    ctrl_v()
    pyautogui.hotkey('enter')
    pyautogui.click(left + 1385, top + 775)  # 右下角
    time.sleep(1)
    pyautogui.click(left + 690, top + 430)  # 无需寄件
    time.sleep(1)
    pyautogui.click(left + 920, top + 596)  # 确定发货
    print('✅ 已发货')
    time.sleep(1.5)
    pyautogui.click(left + 1325, top + 512)  # 点小红花
    time.sleep(1)

    click_shortcut_reply(hwnd)

    # win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)  # 然后最小化 解决

# 找到并点击快捷回复 回复欢迎下次再来
def click_shortcut_reply(hwnd):
    """
    截图窗口并在其中查找快捷回复按钮图片，找到后鼠标移过去并点击

    Args:
        hwnd: 窗口句柄
    """
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width = right - left
    height = bottom - top

    screenshot = pyautogui.screenshot(region=(left, top, width, height))
    screen_np = np.array(screenshot)
    screen_cv = cv2.cvtColor(screen_np, cv2.COLOR_RGB2BGR)

    result = get_target_pos(screen_cv, 'img/short_cut_replay.png')
    if result:
        x, y = result
        screen_x = left + x
        screen_y = top + y
        print(f"✅ 找到快捷回复，点击 ({screen_x}, {screen_y})")
        # 点击快捷回复按钮
        pyautogui.click(screen_x, screen_y)
        time.sleep(1)
        # 移动到欢迎下次再来位置
        pyautogui.moveRel(-100, -100, duration=0.2)
        # 点击欢迎下次再来
        pyautogui.click()
    else:
        print("❌ 未找到快捷回复按钮")


# opencv模板匹配 检查是pdf还是zip
def check_file_type():
    time.sleep(1)
    # 1. 加载模板图片 (你需要提前截好这两张图)
    # 确保这两张图和你要识别的屏幕区域大小比例一致
    tpl_zip = cv_imread(resource_path('img/tpl_zip.png'), 0)
    tpl_pdf = cv_imread(resource_path('img/tpl_pdf.png'), 0)

    if tpl_zip is None or tpl_pdf is None:
        print("错误：请确保 tpl_zip.png 和 tpl_pdf.png 文件存在！")
        exit()

    mizhiyin_hwnd = find_target_hwnd('云飞阁2.1')
    activate_window(mizhiyin_hwnd)
    left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)

    # 2. 截取屏幕目标区域
    # 你需要根据 Inspect 里的位置 (L:1393, T:691...) 来调整这个区域
    # 这里假设你截取整个屏幕或者那个 Label 所在的区域
    screenshot = pyautogui.screenshot(region=(left + 60, top + 175, 70, 50))
    img = np.array(screenshot)
    img_gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)

    # 3. 进行模板匹配
    # 我们分别计算屏幕和 zip 模板、pdf 模板的相似度
    res_zip = cv2.matchTemplate(img_gray, tpl_zip, cv2.TM_CCOEFF_NORMED)
    res_pdf = cv2.matchTemplate(img_gray, tpl_pdf, cv2.TM_CCOEFF_NORMED)

    # 获取最大相似度
    min_val_zip, max_val_zip, min_loc_zip, max_loc_zip = cv2.minMaxLoc(res_zip)
    min_val_pdf, max_val_pdf, min_loc_pdf, max_loc_pdf = cv2.minMaxLoc(res_pdf)

    # 4. 判断
    # 设定一个阈值，比如 0.9 (90% 相似就算匹配)
    threshold = 0.9

    # 打印相似度用于调试
    # print(f"Zip相似度: {max_val_zip:.4f}, Pdf相似度: {max_val_pdf:.4f}")

    if max_val_zip > threshold and max_val_zip > max_val_pdf:
        return "zip"
    elif max_val_pdf > threshold and max_val_pdf > max_val_zip:
        return "pdf"
    else:
        return "未知"


# 检测百度网盘下载上传进度
def detect_net_disk_progress():
    time.sleep(1)
    # 目标颜色 #FF1A5F 对应的 RGB 值
    target_color = (255, 26, 95)
    # 设定你要检测的屏幕坐标点 (x, y)
    x, y = 47, 185
    print(f"开始检测坐标 ({x}, {y}) 是否出现颜色 {target_color},确定网盘是否在下载")
    while not getattr(sys.modules.get("__main__", None), "_stop_all", False):
        # 获取当前坐标点的颜色
        current_color = pyautogui.pixel(x, y)

        # 判断当前颜色是否与目标颜色一致
        if current_color == target_color:
            print("✅ 检测到目标颜色！网盘正在下载。")
        else:
            print("网盘下载/上传已完成")

            break  # 停止循环
        # 每 0.5 秒检测一次
        time.sleep(0.5)
    if getattr(sys.modules.get("__main__", None), "_stop_all", False):
        return False
    return True


# 重新写一个检测函数要检测坐标的（查找上传到网盘）
def get_target_pos(screen_img, template_path, threshold=0.9):
    template_path = resource_path(template_path)
    if not isinstance(screen_img, np.ndarray):
        screen_img = np.array(screen_img)
        screen_img = cv2.cvtColor(screen_img, cv2.COLOR_RGB2BGR)

    template = cv_imread(template_path)
    if template is None:
        print(f"❌ 错误：找不到模板图片 {os.path.basename(template_path)}")
        return None

    result = cv2.matchTemplate(screen_img, template, cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    if max_val >= threshold:
        x, y = max_loc
        print(f"✅ 匹配成功！坐标: ({x}, {y}), 相似度: {max_val:.2f}")
        return x, y
    else:
        print(f"⚠️ 匹配失败，当前最高相似度: {max_val:.2f}")
        return None

# 检查资源管理器里面的pdf的红色
def check_color_in_image(screenshot, target_color, tolerance, region):
    # 注意：这里的 region 是相对于截图左上角的偏移量
    # 如果 screenshot 本身就是截的 my_region，那这里的 region_offset 就是 (0, 0, 宽, 高)
    width, height = screenshot.size
    for x in range(width):
        for y in range(height):
            r, g, b = screenshot.getpixel((x, y))
            tr, tg, tb = target_color
            if abs(r - tr) <= tolerance and abs(g - tg) <= tolerance and abs(b - tb) <= tolerance:
                return True
    return False


# 检查觅知音解压好了没 然后发货
def detect_unzip():
    ebook_file_folder_hwnd = find_target_hwnd("电子书1")
    if not ebook_file_folder_hwnd:
        print(f"没有找到对应句柄窗口！")
        return
    activate_window(ebook_file_folder_hwnd)
    left, top, right, bottom = win32gui.GetWindowRect(ebook_file_folder_hwnd)
    print("✅ 电子书1窗口已激活到前台！")

    x = left + 195
    y = top + 145
    target_color = (230, 0, 18)
    pyautogui.moveTo(x, y)
    print(f"开始检测坐标 区域 是否出现颜色 {target_color},确定觅知音解码是否完成")
    my_region = (x+9, y+4, 70, 40)
    screen = pyautogui.screenshot(region=my_region)

    timeout_start = time.time()
    while not getattr(sys.modules.get("__main__", None), "_stop_all", False):
        if time.time() - timeout_start > 120:
            print("⏰ 解压检测超时(120秒)，跳过")
            return
        screen = pyautogui.screenshot(region = my_region)

        # 2. 拿着截好的图去查颜色（这一步极快，几乎不耗时）
        if check_color_in_image(screen, target_color, 0.9, my_region):
            print("✅ 发现目标颜色！")
            # 执行你的点击或其他操作
            break

        time.sleep(0.5)  # 稍微休息一下，避免 CPU 占用率跑到 100%

    if _should_stop():
        return

    # 这里右键点击 上传到百度网盘
    pyautogui.rightClick()
    time.sleep(.5)
    screen_shot = pyautogui.screenshot(region=(left, top, right - left, bottom - top))
    res = get_target_pos(screen_shot, 'img/upload_to_net_disk.png')
    if res:
        pyautogui.click(left + res[0], top + res[1])
        return True


# 检测区域内有没有对应的颜色
def check_color_in_region(target_color,region,tolerance):
    """
    截取屏幕指定区域，检测是否存在目标颜色（带容差）
    :param target_color: 目标颜色 (R, G, B)
    :param tolerance: 容差值
    :param region: 屏幕截取区域 (左, 上, 宽, 高)
    """
    # 1. 截取屏幕指定区域
    screenshot = pyautogui.screenshot(region=region)
    width, height = screenshot.size

    # 2. 遍历区域内的每一个像素
    for x in range(width):
        for y in range(height):
            r, g, b = screenshot.getpixel((x, y))
            tr, tg, tb = target_color

            # 3. 判断RGB三个通道是否都在容差范围内
            if (abs(r - tr) <= tolerance and
                    abs(g - tg) <= tolerance and
                    abs(b - tb) <= tolerance):
                # 只要找到一个符合条件的像素，就返回 True 和它的绝对屏幕坐标
                return True, (region[0] + x, region[1] + y)

    return False, None


# 把百度网盘设为活跃并最大化
def maximize_baidu_netdisk():
    # 1. 查找标题包含“百度网盘”的所有窗口
    windows = gw.getWindowsWithTitle('百度网盘')

    if not windows:
        print("❌ 未找到标题包含“百度网盘”的窗口，请确认应用已打开。")
        return

    # 获取第一个匹配的窗口对象
    window = windows[0]
    print(f"✅ 成功找到百度网盘窗口：{window.title}")

    # 2. 先激活窗口（把它提到最前面，防止被遮挡导致渲染异常）
    window.activate()
    time.sleep(0.5)  # 稍微等待一下，让系统反应

    # 3. 执行最大化操作
    window.maximize()
    print("🚀 已将百度网盘窗口最大化！")



# 把百度网盘最小化
def minimize_baidu_netdisk():
    # 1. 查找标题包含“百度网盘”的所有窗口
    windows = gw.getWindowsWithTitle('百度网盘')

    if not windows:
        print("❌ 未找到标题包含“百度网盘”的窗口，请确认应用已打开。")
        return

    # 获取第一个匹配的窗口对象
    window = windows[0]
    print(f"✅ 成功找到百度网盘窗口：{window.title}")

    # 2. 稍微等待一下，让系统反应（保持稳健的交互习惯）
    time.sleep(0.5)

    # 3. 执行最小化操作
    window.minimize()
    print("🚀 已将百度网盘窗口最小化！")

# 检查一个位置是不是白色
def check_white_point(x, y, is_zip=False):
    """
    每 0.5 秒检测一次指定坐标的颜色，直到不是白色为止。
    is_zip: 对应你原来代码中的 zip 变量逻辑
    """
    print(f"开始监测坐标 ({x}, {y})，等待网盘内容加载...")

    timeout_start = time.time()
    while not getattr(sys.modules.get("__main__", None), "_stop_all", False):
        if time.time() - timeout_start > 30:
            print("⏰ 等待网盘加载超时(30秒)，跳过")
            break
        pixel_color = pyautogui.pixel(x, y)
        r, g, b = pixel_color
        # print(f"当前坐标 ({x}, {y}) 的颜色 RGB 值为: {pixel_color}") # 如果不想刷屏可以注释掉这行

        # 设定容差值，大于等于 250 就算作白色
        if r >= 245 and g >= 245 and b >= 245 and not is_zip:
            print(" ❌ 检测到该位置是白色！内容还没加载完，0.5秒后重试...")
            time.sleep(0.5)  # 暂停 0.5 秒
        else:
            print("✅ 检测到目标位置不是白色 加载好了！")
            break  # 退出循环


def remove_pdf_prefix(text):
    """
    删除字符串中 '.pdf' 及其前面的所有内容。

    Args:
        text (str): 输入的原始字符串

    Returns:
        str: 删除指定部分后的新字符串
    """
    # 使用正则表达式，匹配 '.pdf' 及其前面的所有内容，并替换为空
    # re.DOTALL 标志使得 '.' 能够匹配换行符
    result = re.sub(r'.*\.pdf', '', text, flags=re.DOTALL)
    return result


def has_black_pixel(region):
    """
    检测指定区域是否存在 RGB(0, 0, 0) 的像素
    :param region: 屏幕区域 (左, 上, 宽, 高)
    :return: 如果找到黑色像素返回 True，否则返回 False
    """
    # 1. 截取指定区域
    screenshot = pyautogui.screenshot(region=region)
    width, height = screenshot.size
    for x in range(width):
        for y in range(height):
            r, g, b = screenshot.getpixel((x, y))
            # 加上一点容差，防止因为画面噪点检测不到
            if r <= 10 and g <= 10 and b <= 10:
                return True
    return False


# 检测点开书名 有没有红色的价格颜色（区域检测）
#x 550 开始 width50
#y 200开始 height50
def detect_red_price(region):
    """
    检测指定区域是否存在 RGB(255, 79, 36) 的像素
    :param region: 屏幕区域 (左, 上, 宽, 高)
    :return: 如果找到目标红色像素返回 True，否则返回 False
    """
    # 1. 截取指定区域
    screenshot = pyautogui.screenshot(region=region)
    width, height = screenshot.size

    # 设置容差，防止画面噪点或色差导致检测不到
    tolerance = 10

    for x in range(width):
        for y in range(height):
            r, g, b = screenshot.getpixel((x, y))
            # 判断当前像素是否在目标颜色 (255, 79, 36) 的容差范围内
            if (abs(r - 255) <= tolerance and
                    abs(g - 79) <= tolerance and
                    abs(b - 36) <= tolerance):
                return True
    return False


# 把通过重命名获取书名来检测是不是对应书的操作 抽成一个函数
def recycle_check_four_file(current_book_info, current_xianguanjia_hwnd):
    file_positions = [
        (1120, 417),
        (1120, 475),
        (1120, 533),
        (1120, 594),
    ]

    for _ in range(3):
        if getattr(sys.modules.get("__main__", None), "_stop_all", False):
            return
        pyautogui.click(31, 202)
        time.sleep(.5)
        pyautogui.click(32, 124)
        check_white_point(155, 293)

        for pos_x, pos_y in file_positions:
            if getattr(sys.modules.get("__main__", None), "_stop_all", False):
                return
            pyautogui.moveTo(pos_x, pos_y)
            pyautogui.press('esc')
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(0.3)      # 等待重命名框完全弹出
            ctrl_c()
            bookname = pyperclip.paste()
            if match_book_file(current_book_info['ss_number'], bookname):
                book_rename = current_book_info['book_name'] + "_" + current_book_info['ss_number']
                pyperclip.copy(book_rename)
                ctrl_v()
                click_share_link('zip')
                back_to_ship(current_xianguanjia_hwnd)
                return


