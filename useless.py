import cv2, pyautogui, time
import numpy as np
import pygetwindow as gw
from main import match_order_status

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
        # 这里的便宜是我手动加的！！！！ 应该需要个参数来自定义修改！！
        final_x = active_window.left + x + offset_x
        final_y = active_window.top + y + offset_y

        print(f"🎯 发现红色消息提示! 坐标: {final_x}, {final_y}")

        return final_x, final_y
    else:
        print("ℹ️ 该区域未发现红色消息提示")
        return 0

# 对点开的窗口进行截图(截图上方的店铺 看哪里有消息就点哪里）
def click_active_shop():
    time.sleep(1)

    # 如果上面没有点 后面不执行！
    if not message_click():
        return 0
    else:

        # 1. 获取当前最前端的活跃窗口
        active_window = gw.getActiveWindow()

        print(f"✨ 点击选中的先管家")
        if active_window:
            print(f"✅ 当前活跃窗口: {active_window.title}")

            # 先截取店铺名字这一栏：
            shop_area_left = active_window.left + 70
            shop_area_top = active_window.top + 5
            shop_area_width = 850
            shop_area_height = 45

            # 调用tool里面的函数 识别消息红点 直接点击这里
            final_x, final_y = find_message_red_dot_and_click(shop_area_left, shop_area_top, shop_area_width,
                                                              shop_area_height, 70, 5)
            pyautogui.click(final_x, final_y)
            if final_x and final_y:
                return 1

# 点击消息的红点 然后点到买家订单 准备识别订单状态
def click_active_message():
    if not click_active_shop():
        return
    else:
        # 1. 获取当前最前端的活跃窗口
        active_window = gw.getActiveWindow()

        message_area_left = active_window.left + 60
        message_area_top = active_window.top + 71
        message_area_width = 72
        message_area_height = 680

        screenshot = pyautogui.screenshot(
            region=(message_area_left, message_area_top, message_area_width, message_area_height))
        # screenshot.save('active_message.png')
        # 调用tool里面的函数 识别消息红点 直接点击这里
        final_x, final_y = find_message_red_dot_and_click(message_area_left, message_area_top, message_area_width,
                                                          message_area_height, 60, 71)
        # 现在有这么个情况 默认是第一个消息是红点，点店铺头像 这个红点就会消失 那就直接回复这个消息
        if not final_y:
            print('是第一个消息 直接点击买家订单 忽略')
        else:
            # 这要鼠标移动到这个位置然后鼠标滚轮滚一下 网上滚
            pyautogui.moveTo(final_x, final_y)
            time.sleep(.2)
            pyautogui.scroll(1200)
            pyautogui.click(final_x, final_y)

        # 然后这里要执行 点击买家订单！
        time.sleep(.2)
        pyautogui.click(active_window.left + 1090, active_window.top + 422)

        # 这里要等2s 要不然ui还没渲染出来就开始检测了
        time.sleep(2)

        res = match_order_status()
        print(f"✨ 匹配结果：{res}")
        if res == "待发货":
            # 要发货才return True 给后面的函数用
            return True
        return None
