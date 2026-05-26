import cv2, pyautogui, time
import numpy as np
import pygetwindow as gw
import sys
import pyperclip
from tool import find_message_red_dot_and_click, ctrl_v

match_order_status = sys.modules['__main__'].match_order_status


NOTIFICATION_TEXT = "当前客服下班时间，由ai托管自动发货，暂时只能执行发货服务，如ai发货异常，第二天早9点客服会给您发货。"


def _send_notification(active_window):
    """在聊天输入框粘贴通知文字并发送"""
    pyautogui.click(active_window.left + 500, active_window.top + 765)
    time.sleep(0.3)
    pyperclip.copy(NOTIFICATION_TEXT)
    time.sleep(0.2)
    ctrl_v()
    time.sleep(0.3)
    pyautogui.press('enter')
    print("📨 已发送AI托管通知")

# 任务栏消息检测
def task_message_detect():
    # 1. 截取当前屏幕
    task_bar_region = (100, 1040, 1080, 38)
    screenshot = pyautogui.screenshot(region=task_bar_region)

    # 将截图转换为 OpenCV 格式 (BGR) 以便画框
    img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

    # 定义橙色范围 (HSV)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lower_orange = np.array([5, 100, 100])
    upper_orange = np.array([25, 255, 255])
    mask = cv2.inRange(hsv, lower_orange, upper_orange)

    # 找轮廓
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    message_array = []

    # 如果找到了橙色区域
    if contours:
        for cnt in contours:
            # 过滤太小的噪点 (面积大于200像素才算有效图标)
            if cv2.contourArea(cnt) > 200:
                x, y, w, h = cv2.boundingRect(cnt)

                # 1. 在图上画红框 (可视化)
                cv2.rectangle(img, (x, y), (x + w, y + h), (0, 0, 255), 2)

                # 2. 计算图标的中心点坐标 (点击通常点在中间最准)
                center_x = x + w // 2
                center_y = y + h // 2

                # 3. 将坐标存入数组
                # 这里我存的是一个元组 (x, y)，方便后面直接解包使用
                message_array.append((center_x, center_y))

                print(f"🔍 发现消息图标，中心点: {center_x}, {center_y}")

                print(f"需要点击{message_array}")
    # 函数最后返回结果
    return message_array


# 点击对应的消息的窗口
def message_click():
    # 1. 获取结果
    positions = task_message_detect()

    # 2. 安全检查：确保返回值不是 None 且列表里有东西
    if positions and len(positions) > 0:
        # 获取第一个元素的坐标
        first_x, first_y = positions[0]

        # 执行点击 (这里保留了你的 +90 偏移量)
        # 注意：first_y 已经是截图区域的相对坐标了，加上 1040 才是屏幕绝对坐标
        click_x = first_x + 90
        click_y = first_y + 1040

        print(f"🖱️ 点击第一个消息窗口: {click_x}, {click_y}")
        pyautogui.click(click_x, click_y)
        return True
    else:
        print("ℹ️ 没有检测到消息窗口，跳过点击")
        return 0

# 对点开的窗口进行截图(截图上方的店铺 看哪里有消息就点哪里）
def click_active_shop():
    time.sleep(1)

    if not message_click():
        return 0
    else:
        active_window = gw.getActiveWindow()

        print(f"✨ 点击选中的先管家")
        if active_window:
            print(f"✅ 当前活跃窗口: {active_window.title}")

            shop_area_left = active_window.left + 70
            shop_area_top = active_window.top + 5
            shop_area_width = 850
            shop_area_height = 45

            final_x, final_y = find_message_red_dot_and_click(shop_area_left, shop_area_top, shop_area_width,
                                                              shop_area_height, 70, 5)
            pyautogui.click(final_x, final_y)
            if final_x and final_y:
                return 1

# 点击消息的红点 然后点到买家订单 准备识别订单状态
def recheck_shop_messages():
    """在当前闲管家窗口中重新检测更多未读消息（不重新检测任务栏）"""
    active_window = gw.getActiveWindow()
    if not active_window:
        return None

    shop_area_left = active_window.left + 70
    shop_area_top = active_window.top + 5
    shop_area_width = 850
    shop_area_height = 45

    shop_x, shop_y = find_message_red_dot_and_click(shop_area_left, shop_area_top, shop_area_width,
                                                     shop_area_height, 70, 5)
    if not shop_x:
        return None

    pyautogui.click(shop_x, shop_y)
    time.sleep(0.5)

    message_area_left = active_window.left + 60
    message_area_top = active_window.top + 71
    message_area_width = 72
    message_area_height = 680

    msg_x, msg_y = find_message_red_dot_and_click(message_area_left, message_area_top, message_area_width,
                                                   message_area_height, 60, 71)
    if not msg_y:
        print('是第一个消息 直接点击买家订单')
    else:
        pyautogui.moveTo(msg_x, msg_y)
        time.sleep(.2)
        pyautogui.scroll(1200)
        pyautogui.click(msg_x, msg_y)

    time.sleep(.2)
    pyautogui.click(active_window.left + 1090, active_window.top + 422)
    time.sleep(2)

    res = match_order_status()
    print(f"✨ 匹配结果：{res}")
    if res == "待发货":
        return True
    _send_notification(active_window)
    return False


def click_active_message():
    if not click_active_shop():
        return
    else:
        active_window = gw.getActiveWindow()

        message_area_left = active_window.left + 60
        message_area_top = active_window.top + 71
        message_area_width = 72
        message_area_height = 680

        screenshot = pyautogui.screenshot(
            region=(message_area_left, message_area_top, message_area_width, message_area_height))
        final_x, final_y = find_message_red_dot_and_click(message_area_left, message_area_top, message_area_width,
                                                          message_area_height, 60, 71)
        if not final_y:
            print('是第一个消息 直接点击买家订单 忽略')
        else:
            pyautogui.moveTo(final_x, final_y)
            time.sleep(.2)
            pyautogui.scroll(1200)
            pyautogui.click(final_x, final_y)

        time.sleep(.2)
        pyautogui.click(active_window.left + 1090, active_window.top + 422)

        time.sleep(2)

        res = match_order_status()
        print(f"✨ 匹配结果：{res}")
        if res == "待发货":
            return True
        _send_notification(active_window)
        return False
