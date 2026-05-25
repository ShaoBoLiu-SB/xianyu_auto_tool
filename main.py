import threading, cv2, win32gui, win32con, pyautogui, time, pygame, pyperclip, re, sys, traceback,win32com.client,pythoncom
import numpy as np
import pygetwindow as gw
import tkinter as tk
from tkinter import scrolledtext

from tool import match_template, find_target_hwnd, ctrl_c, get_bookname_ss, ctrl_a, \
    ctrl_v, match_book_file, click_share_link, back_to_ship, check_file_type, detect_net_disk_progress, detect_unzip, \
    maximize_baidu_netdisk, check_white_point, has_black_pixel, detect_red_price, recycle_check_four_file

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
    screenshot.save('order_status.png')
    screen_np = np.array(screenshot)
    screen_cv = cv2.cvtColor(screen_np, cv2.COLOR_RGB2BGR)

    # --- 2. 开始依次匹配 ---
    # 优先级顺序：待发货 > 待付款 > 已发货 > 交易成功
    # 如果匹配到“待发货”，直接返回，不再往下比
    res = match_template(screen_cv, 'img/wait_ship.png')
    if res:
        return "待发货"
    else:
        # 4个都没匹配到
        pygame.mixer.init()
        pygame.mixer.music.load('voice/none_ship.mp3')
        pygame.mixer.music.play()
        # 3000 毫秒 = 3 秒。意思是：播放 3000 毫秒后，自动淡出并停止
        pygame.mixer.music.fadeout(3000)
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
    keywords = [r"【ISBN】", r"ISBN编码[：:]", r"ISBN[：:]", r"SS[：:]", r"ss[：:]"]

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

    # 找不到isbn
    pygame.mixer.init()
    pygame.mixer.music.load('voice/isbn_alert.mp3')
    pygame.mixer.music.play()
    # 3000 毫秒 = 3 秒。意思是：播放 3000 毫秒后，自动淡出并停止
    pygame.mixer.music.fadeout(3000)
    return None


# 从觅知音拿到书名和ss 然后拼接
def get_info_from_mizhiyin():
    """切换到觅知音，提取书名和SS并返回拼接好的字符串"""
    mizhiyin_hwnd = find_target_hwnd('觅知音1.0')
    if not mizhiyin_hwnd:
        print("❌ 未找到觅知音窗口")
        return None

    # 激活窗口并获取坐标
    win32gui.ShowWindow(mizhiyin_hwnd, win32con.SW_RESTORE)
    win32gui.SetForegroundWindow(mizhiyin_hwnd)
    left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)
    print("✅ 觅知音窗口已激活到前台！")

    # 觅知音到前台了 先点击首页 确保能检测到
    time.sleep(.5)
    pyautogui.click(left + 40, top + 73)

    # 检测觅知音书籍信息框有没有出现书名信息
    while True:
        if has_black_pixel(region=(left + 15, top + 230, 60, 15)):
            print("✅ 觅知音已读取剪切板")
            break
        else:
            print("⏳ 觅知音你快点读剪切板啊！")
        time.sleep(.5)

    # 点击觅知音的书籍信息
    pyautogui.click(left + 70, top + 280)
    time.sleep(1)  # 妈的就算检测到了 还是会有延迟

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
        # 就是没找到呗
        pygame.mixer.music.load('voice/none_info.mp3')
        pygame.mixer.music.play()
        # 3000 毫秒 = 3 秒。意思是：播放 3000 毫秒后，自动淡出并停止
        pygame.mixer.music.fadeout(4000)
        return False  # 找不到信息就停止 后面全是报错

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
    while True:
        if pyautogui.pixelMatchesColor(1698, 73, (255, 246, 232)):
            break
        time.sleep(.5)


    # 点击搜索框
    pyautogui.click(270, 65)
    ctrl_a()
    # 用ss来找 ！！
    pyperclip.copy(ss_number)
    time.sleep(.5)
    ctrl_v()
    # 分两种情况 一种没有检索到结果 会有一个灰色的放大镜 1000 300这个位置#F0F5F8
    # 检测到结果 这个位置154，313 #FF8890
    # color12, 165, 250   left top970,278 widht60height60
    time.sleep(4)  # 这里停三秒 防止出现网盘搜索延迟的问题
    # while True:
    #     # 我操了 这里没有考虑到zip的情况 妈的
    #     fail_research = pyautogui.pixelMatchesColor(989, 306, (236, 241, 246), tolerance=15)
    #     success_research = pyautogui.pixelMatchesColor(165, 320, (255, 144, 148), tolerance=15)
    #     print('正在等待搜索结果。。。')
    #     if fail_research or success_research:
    #         break
    #     time.sleep(.5)

    # 这里影响到的 发pdf 这里会点击一下
    # 可能会遇到检索遇到文件夹的情况 先点击网盘分类 文档这一块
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
        # 点击第一个重命名 然后f2拿到书籍信息 检测ss和书名是不是匹配的
        pyautogui.click(942, 315)
        ctrl_c()
        first_result = pyperclip.paste()
        print(f"网盘第一个检索结果（zip)：{first_result}")
        check_res_one = match_book_file(book_message['ss_number'], first_result)
        if check_res_one:
            print('✨第一个就是')
            return True

    pyautogui.click(905, 315)
    ctrl_c()
    first_result = pyperclip.paste()
    print(f"网盘第一个检索结果：{first_result}")
    # first_result是网盘的书名  keyword是传入的参数
    check_res_one = match_book_file(book_message, first_result)
    if check_res_one:
        print('✨第一个就是')
        return True

    pyautogui.click(904, 374)
    ctrl_c()
    secound_result = pyperclip.paste()
    print(f"网盘第二个检索结果：{secound_result}")
    check_res_two = match_book_file(book_message, secound_result)
    if check_res_two:
        print('✨第二个就是')
        return True

    pyautogui.click(905, 432)
    ctrl_c()
    third_result = pyperclip.paste()
    print(f"网盘第二个检索结果：{secound_result}")
    check_res_three = match_book_file(book_message, third_result)
    if check_res_three:
        print('✨第三个就是')
        return True
    else:
        print('网盘中没有找到资源 返回觅知音获取！')
        return False


# 觅知音发pdf
def send_pdf():
    # 1. 先确定类型是pdf
    file_type = check_file_type()
    print(f"当前文件类型是{file_type}")
    if file_type == 'pdf':
        # 2. 先清空表格
        mizhiyin_hwnd = find_target_hwnd('觅知音1.0')
        win32gui.ShowWindow(mizhiyin_hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(mizhiyin_hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)

        # 点击清理表格
        time.sleep(2)
        pyautogui.click(left + 415, top + 480)

        # 3. 再直接点转存
        time.sleep(1)
        pyautogui.click(left + 235, top + 190)

        # 4. 还是从觅知音这里获取书籍的信息 拿到网盘去比对
        # 这里做一下修改 如果觅知音信息栏目里面没有书名isbn 就需要直接转存
        # 鼠标移动到转存成功 右键可以复制书名和ss信息

        book_message = get_info_from_mizhiyin()
        print(f"pdf已转存,书籍信息：{book_message}")

        # 5. 保险还是做一下吧
        if not book_message:
            print("❌ 没有获取到书籍信息")
            return

        # 6. 现在跳到网盘直接搜ss和书名就好了 然后发货
        # 转存需要时间，现在可以time.sleep 后面需要有检查
        detect_region = (left + 311, top + 127, 25, 15)

        while True:
            if has_black_pixel(region=detect_region):
                print("✅ 觅知音转存成功")
                break
            else:
                print("⏳ 觅知音还没转存好嘛？")
        time.sleep(2.5)

        # 转存好后 先把网盘最大化 设为活动应用
        maximize_baidu_netdisk()

        recycle_check_four_file(current_book_info, current_xianguanjia_hwnd)


# 觅知音发zip
def send_zip():
    # 1. 先确定类型是pdf
    file_type = check_file_type()
    print(f"当前文件类型是{file_type}")

    if file_type == 'zip':
        # 2. 拉觅知音到前台
        mizhiyin_hwnd = find_target_hwnd('觅知音1.0')
        win32gui.ShowWindow(mizhiyin_hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(mizhiyin_hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)

        # # 点击情况表格
        time.sleep(2)
        pyautogui.click(left + 415, top + 480)

        # 3. 再直接点转存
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

        while True:
            if has_black_pixel(region=detect_region):
                print("✅ 觅知音转存成功")
                break
            else:
                print("⏳ 觅知音还没转存好嘛？")
            time.sleep(.5)

        # 这里不能直接调用这个函数了 或者加个参数 然后再函数if里面判断下
        check_res = chek_net_disk_resource(book_message, zip=True)  #
        print(f'check_res 是不是True啊{check_res}')
        if check_res:
            # 这里检测到第一个应该就是 而且zip格式的文件名不用改
            pyautogui.press('esc')  # 取消重命名
            time.sleep(1)
            pyautogui.click(867, 312)  # 点击下载
            time.sleep(1)

            # 定一个死循环 检测#FF1A5F 这个颜色判断网盘是不是还在下载
            pregress_res = detect_net_disk_progress()

            # 这就是下载完了
            if pregress_res:
                # 然后要去检测觅知音是不是解码好了
                # 1. 先拿电子书1文件夹句柄
                # 2. 然后 检测固定位置有没有 pdf图标的哪个红色 #E60012
                # 这里下载完了 操作上传
                upload_res = detect_unzip()
                if upload_res:

                    # 这里要把网盘拉到前台 然后才是检测
                    maximize_baidu_netdisk()  # 网盘最大化
                    time.sleep(2)

                    # 检测网盘上传完了吗
                    upload_result = detect_net_disk_progress()
                    print(f'我chovy 这里检测上传完了吗{upload_result}')
                    # 上传完了
                    if upload_result:
                        # 现在要检查下书名了
                        # 思路：
                        # 现在要存一下书名作为全局变量 要不然没有信息没法查找
                        # 然后还是原来的搜索 f2 文字匹配 然后发货

                        global current_book_info
                        # print(f'卧槽啊， 这里全局信息有没有啊{current_book_info}')
                        time.sleep(.5)
                        # 1. 先点击搜索框
                        pyautogui.click(271, 70)
                        print('点击搜索框')
                        time.sleep(1)
                        # 粘贴保存好的全局书名
                        pyperclip.copy(current_book_info['ss_number'])
                        ctrl_v()
                        time.sleep(4)
                        # 2. 搜索结果应该有个压缩包 先点击其他分类 找到压缩包
                        pyautogui.click(508, 217)
                        print('点击其他找压缩包')
                        time.sleep(2)
                        # 直接删除就好了 肯定就只有这一个
                        pyautogui.click(903, 315)
                        time.sleep(.5)
                        pyautogui.click(903, 315)
                        print('点击删除压缩包')
                        time.sleep(2)
                        # 点击确认删除
                        pyautogui.click(1024, 580)
                        print('点击确认删除')
                        time.sleep(2)

                        # 还要把删除成功给关掉 1160，412
                        pyautogui.click(1160, 412)
                        time.sleep(1)

                        # 这里不行 网盘检索延迟很高！！！ 必须去首页里面吗一个个找了
                        # 点击传输点击首页确保能够回到首页
                        pyautogui.click(31, 202)
                        time.sleep(.5)
                        pyautogui.click(32, 124)
                        # 这里要等网盘加载一下  # 这里改成颜色检测 然后才能进行下面的操作
                        check_white_point(155, 293)

                        # 鼠标移动到第一个文件重命名
                        pyautogui.moveTo(1120, 417)
                        pyautogui.click()
                        # 复制
                        ctrl_c()
                        bookname_one = pyperclip.paste()
                        # 调用匹配书名和ss的函数
                        res_one = match_book_file(current_book_info['ss_number'], bookname_one)
                        if res_one:
                            click_share_link('zip')
                            back_to_ship(current_xianguanjia_hwnd)
                            return

                        # 检测第二个
                        pyautogui.moveTo(1120, 475)
                        pyautogui.click()
                        ctrl_c()
                        bookname_two = pyperclip.paste()
                        res_two = match_book_file(current_book_info['ss_number'], bookname_two)
                        if res_two:
                            click_share_link('zip')
                            back_to_ship(current_xianguanjia_hwnd)
                            return

                        # 检测第三个
                        pyautogui.moveTo(1120, 533)
                        pyautogui.click()
                        bookname_three = pyperclip.paste()
                        res_three = match_book_file(current_book_info['ss_number'], bookname_three)
                        if res_three:
                            click_share_link('zip')
                            back_to_ship(current_xianguanjia_hwnd)
                            return

                        # 检测第四个
                        pyautogui.moveTo(1120, 594)
                        pyautogui.click()
                        ctrl_c()
                        bookname_four = pyperclip.paste()
                        res_four = match_book_file(current_book_info['ss_number'], bookname_four)
                        if res_four:
                            click_share_link('zip')
                            back_to_ship(current_xianguanjia_hwnd)
                            return


# 清理电子书文件夹
def clean_ebook_folder():
    ebook_file_folder_hwnd = find_target_hwnd("电子书1")
    if not ebook_file_folder_hwnd:
        print(f"没有找到对应句柄窗口！")
        return
    win32gui.ShowWindow(ebook_file_folder_hwnd, win32con.SW_RESTORE)
    win32gui.SetForegroundWindow(ebook_file_folder_hwnd)
    # left, top, right, bottom = win32gui.GetWindowRect(ebook_file_folder_hwnd)
    print("✅ 电子书1窗口已激活到前台！")
    ctrl_a()
    pyautogui.press('del')
    print("✅ 文件夹已清理")


# 从闲鱼客户端获取信息自动发货程序
def auto_ship():
    try:

        time.sleep(2)
        order_status = match_order_status()
        if order_status != "待发货":
            return

        time.sleep(.5)
        """执行自动发货的完整流程"""
        # 1. 从闲鱼管家提取ISBN
        isbn = extract_isbn_from_xianguanjia()
        if not isbn:
            print("⚠️ 未能提取到ISBN，流程终止")
            return

        # 2. 将ISBN复制到剪贴板 觅知音会自动识别剪切版的isbn
        pyperclip.copy(isbn)

        # 3. 跳转到觅知音提取书籍信息
        book_info_str = get_info_from_mizhiyin()
        if book_info_str:
            print(f"✅ 最终获取到的书籍信息: {book_info_str}")
            print("✅ 最终结果已复制到剪贴板！")

        time.sleep(1)
        # 从网盘获取发货
        global current_xianguanjia_hwnd
        net_disk_resource = chek_net_disk_resource(book_info_str)
        if net_disk_resource:
            # 这边再点吧
            click_share_link()
            time.sleep(1)
            win32gui.ShowWindow(global_net_disk_hwnd, win32con.SW_MINIMIZE)
            time.sleep(1)
            back_to_ship(current_xianguanjia_hwnd)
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
        # 如果在上面运行的过程中有任何报错，都会被这里捕获
        # 并且把详细的报错信息打印到你的 UI 打印框里
        pygame.mixer.init()
        pygame.mixer.music.load('voice/error_alert.mp3')
        pygame.mixer.music.play()
        # 3000 毫秒 = 3 秒。意思是：播放 3000 毫秒后，自动淡出并停止
        pygame.mixer.music.fadeout(3000)
        print("\n❌ 程序发生严重错误！")
        print(traceback.format_exc())  # 打印具体的报错原因和行数


# 从觅知音客户端获取信息自动发货
def asure_mizhiyin_resource():
    pythoncom.CoInitialize()
    try:
        time.sleep(2)
        # 先拿到闲鱼客户端句柄
        global current_xianguanjia_hwnd
        """从闲鱼管家窗口提取并返回ISBN"""
        active_window = gw.getActiveWindow()
        current_xianguanjia_hwnd = active_window._hWnd
        time.sleep(1)

        # 把觅知音调到前台
        mizhiyin_hwnd = find_target_hwnd('觅知音1.0')
        win32gui.ShowWindow(mizhiyin_hwnd, win32con.SW_RESTORE)
        # 2. 【关键步骤】先模拟发送一个 Alt 键，解除系统的前台锁定限制
        shell = win32com.client.Dispatch("WScript.Shell")
        shell.SendKeys('%')
        win32gui.SetForegroundWindow(mizhiyin_hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(mizhiyin_hwnd)
        time.sleep(1)

        # 然后要拿到觅知音这里的书籍信息 去网盘查询
        book_info_str = get_info_from_mizhiyin()
        if book_info_str:
            print(f"✅ 最终获取到的书籍信息: {book_info_str}")
            print("✅ 最终结果已复制到剪贴板！")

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
        pygame.mixer.init()
        pygame.mixer.music.load('voice/error_alert.mp3')
        pygame.mixer.music.play()
        # 3000 毫秒 = 3 秒。意思是：播放 3000 毫秒后，自动淡出并停止
        pygame.mixer.music.fadeout(3000)
        print("\n❌ 程序发生严重错误！")
        print(traceback.format_exc())  # 打印具体的报错原因和行数

    finally:
        # 3. (可选但推荐) 函数执行完毕后释放 COM 资源
        pythoncom.CoUninitialize()

# --- 下面是创建 UI 界面的代码 ---
# --- 核心魔法：把 print 的内容“偷”到文本框里，并限制行数 ---
# --- 核心魔法：把 print 的内容“偷”到文本框里，并限制行数 ---
class PrintToBox:
    def __init__(self, text_widget, max_lines=500):
        self.text_widget = text_widget
        self.max_lines = max_lines

    def write(self, message):
        self.text_widget.insert(tk.END, message)

        # 限制行数：如果超过500行，删除最旧的第1行
        current_lines = int(self.text_widget.index('end-1c').split('.')[0])
        if current_lines > self.max_lines:
            self.text_widget.delete("1.0", "2.0")

        self.text_widget.see(tk.END)
        self.text_widget.update_idletasks()  # 2. 【关键】强制刷新界面，实现真正的“实时”显示

    def flush(self):
        pass


# --- 下面是修改后的 UI 界面代码 ---
def create_ui():
    root = tk.Tk()
    root.title("自动发货脚本")
    root.geometry("400x500")

    # 3. 【关键】按钮点击时，开启一个后台线程去跑 auto_ship，而不是直接跑
    # 这样主界面就不会被卡住了
    btn1 = tk.Button(root, text="自动发货！", command=lambda: threading.Thread(target=auto_ship, daemon=True).start(),
                     width=15, height=2)
    btn1.pack(pady=10)

    btn2 = tk.Button(root, text="手动查书自动发货", command=lambda: threading.Thread(target=asure_mizhiyin_resource, daemon=True).start(),
                     width=15, height=2)
    btn2.pack(pady=10)

    # 创建带滚动条的打印输出框
    log_box = scrolledtext.ScrolledText(root, state='normal', height=20)
    log_box.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    # 把系统的标准输出替换成我们的文本框
    sys.stdout = PrintToBox(log_box, max_lines=500)

    root.mainloop()



create_ui()
