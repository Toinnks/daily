from playwright.async_api import async_playwright
import json
import asyncio
from datetime import datetime, timedelta
import time

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
login_url = "https://user.qunar.com/mobile/login.jsp?goback=1&loginType=normal&ret="
COUNT = "17518895890"
PW = "Sh"
HEADLESS_MODE = False  # False表示有头模式，方便调试
login_file = "qunar_login_state.json"  # 保存登录数据的文件
filename= "../test.json"
RETRY=3
with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]

async def init_page(page):
    await page.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
    """)


def parse_time(time_str):
    """将时间字符串转换为datetime.time对象"""
    return datetime.strptime(time_str, "%H:%M").time()


def calculate_time_difference(start_time_str, end_time_str, cross_day=0):
    """计算两个时间之间的差值（考虑跨天）"""
    start_time = parse_time(start_time_str)
    end_time = parse_time(end_time_str)

    start_dt = datetime.combine(datetime.today(), start_time)
    end_dt = datetime.combine(datetime.today() + timedelta(days=cross_day), end_time)

    time_diff = end_dt - start_dt
    return str(time_diff)


def process_flight_data(raw_data):
    """处理航班数据"""
    result = {
        "summary": {
            "departure_city": raw_data["data"]["geographyInfo"]["depCity"]["cityZh"],
            "arrival_city": raw_data["data"]["geographyInfo"]["arrCity"]["cityZh"],
            "total_flights": raw_data["data"]["total"],
            "min_price": raw_data["data"]["min_flight"]["all"]["price"]
        },
        "flights": []
    }

    for flight in raw_data["data"]["flights"]:
        # 处理直飞航班
        if "binfo" in flight:
            flight_info = process_direct_flight(flight["binfo"], flight)
            result["flights"].append(flight_info)
        # 处理中转航班
        elif "binfo1" in flight and "binfo2" in flight:
            flight_info = process_transfer_flight(flight["binfo1"], flight["binfo2"], flight)
            result["flights"].append(flight_info)

    return result


def process_direct_flight(binfo, flight_data):
    """处理直飞航班信息"""
    flight_time = calculate_time_difference(
        binfo["depTime"],
        binfo["arrTime"],
        binfo.get("crossDay", 0)
    )

    return {
        "type": "direct",
        "flight_number": binfo["airCode"],
        "airline": binfo["fullName"],
        "departure": {
            "airport": binfo["depAirport"],
            "terminal": binfo["depTerminal"],
            "time": binfo["depTime"],
            "date": binfo["depDate"],
            "highlight": binfo.get("depAirportHighlight", False)
        },
        "arrival": {
            "airport": binfo["arrAirport"],
            "terminal": binfo["arrTerminal"],
            "time": binfo["arrTime"],
            "date": binfo["arrDate"],
            "highlight": binfo.get("arrAirportHighlight", False)
        },
        "flight_time": flight_time,
        "plane_type": binfo["planeFullType"],
        "meal": binfo["mealDesc"],
        "price": flight_data["minPrice"] if flight_data["minPrice"] else 0,
        "discount": flight_data.get("discountStr", ""),
        "stops": binfo["stops"],
        "stop_info": {
            "cities": binfo.get("stopCitys", []),
            "airports": binfo.get("stopAirports", []),
            "stop_time": binfo.get("stopTime", "")
        } if binfo["stops"] else None,
        "cross_day": binfo.get("crossDayDesc", ""),
        "late_time": binfo.get("lateTime", ""),
        "price_labels": [label["name"] for label in flight_data.get("priceLabel", [])]
    }


def process_transfer_flight(binfo1, binfo2, flight_data):
    """处理中转航班信息"""
    # 计算第一段航班时间
    flight1_time = calculate_time_difference(
        binfo1["depTime"],
        binfo1["arrTime"],
        binfo1.get("crossDay", 0)
    )

    # 计算第二段航班时间
    flight2_time = calculate_time_difference(
        binfo2["depTime"],
        binfo2["arrTime"],
        binfo2.get("crossDay", 0)
    )

    # 计算中转等待时间
    transfer_wait_time = calculate_time_difference(
        binfo1["arrTime"],
        binfo2["depTime"],
        binfo2.get("crossDay", 0) - binfo1.get("crossDay", 0)
    )

    return {
        "type": "transfer",
        "flight_number": flight_data["code"],
        "price": flight_data["minPrice"],
        "discount": flight_data.get("discountStr", ""),
        "total_flight_time": flight_data.get("transTime", ""),
        "transfer_city": flight_data.get("transCity", ""),
        "transfer_wait_time": transfer_wait_time,
        "transfer_service": flight_data.get("transitServiceLabel", ""),
        "flights": [
            {
                "segment": 1,
                "flight_number": binfo1["airCode"],
                "airline": binfo1["fullName"],
                "departure": {
                    "airport": binfo1["depAirport"],
                    "terminal": binfo1["depTerminal"],
                    "time": binfo1["depTime"],
                    "date": binfo1["depDate"]
                },
                "arrival": {
                    "airport": binfo1["arrAirport"],
                    "terminal": binfo1["arrTerminal"],
                    "time": binfo1["arrTime"],
                    "date": binfo1["arrDate"]
                },
                "flight_time": flight1_time,
                "plane_type": binfo1["planeFullType"],
                "meal": binfo1.get("mealDesc", "无餐食")
            },
            {
                "segment": 2,
                "flight_number": binfo2["airCode"],
                "airline": binfo2["fullName"],
                "departure": {
                    "airport": binfo2["depAirport"],
                    "terminal": binfo2["depTerminal"],
                    "time": binfo2["depTime"],
                    "date": binfo2["depDate"]
                },
                "arrival": {
                    "airport": binfo2["arrAirport"],
                    "terminal": binfo2["arrTerminal"],
                    "time": binfo2["arrTime"],
                    "date": binfo2["arrDate"]
                },
                "flight_time": flight2_time,
                "plane_type": binfo2["planeFullType"],
                "meal": binfo2.get("mealDesc", "无餐食")
            }
        ],
        "price_labels": [label["name"] for label in flight_data.get("priceLabel", [])],
        "transfer_services": flight_data.get("transitServiceLabelContent", "")
    }
async def button_drag(button, offset_x=500):
    box = await button.bounding_box()
    if not box:
        raise ValueError("按钮元素未找到或不可见")

    start_x = box["x"] + box["width"] / 2
    start_y = box["y"] + box["height"] / 2
    page = button.page

    await page.mouse.move(start_x, start_y)
    await page.mouse.down()

    current_x = start_x
    steps = 30
    for _ in range(steps):
        move_x = current_x + offset_x / steps + random.uniform(-1, 1)
        await page.mouse.move(move_x, start_y + random.uniform(-0.5, 0.5))
        current_x = move_x

    await page.mouse.up()


async def login():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS_MODE)
        context = await browser.new_context()
        page = await context.new_page()

        try:
            await init_page(page)  # 添加反检测脚本

            await page.goto(login_url, wait_until="domcontentloaded")

            # 使用更可靠的选择器
            username_input = page.locator("input#username.form-control")
            password_input = page.locator("input#password.form-control")

            await username_input.type(COUNT,delay=100)
            await password_input.type(PW, delay=100)

            await page.locator("input#checkbox").click()
            await page.wait_for_timeout(1000)
            await page.locator("div.jumpButton").click()

            # 等待滑块元素出现
            move_button = page.locator('xpath=//*[@id="app"]/div/div[2]/div/div[7]/div/div/div[3]/div[3]')
            await move_button.wait_for(state="visible")

            await button_drag(move_button)

            # 等待可能的页面跳转
            await page.wait_for_url(lambda url: url != login_url, timeout=5000)

            # 保存登录状态
            await context.storage_state(path=login_file)
            print(f"登录信息已保存到{login_file}")

        except Exception as e:
            print(f"登录过程中出现错误: {str(e)}")
            # 可以在这里添加截图功能以便调试
            await page.screenshot(path="../login_error.png")

        finally:
            # 确保浏览器总是会被关闭
            await browser.close()

async def get_all_air(url: str):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS_MODE)


        context = await browser.new_context(
            user_agent=USER_AGENT,
            storage_state="qunar_login_state.json",
            bypass_csp=True,  # 绕过 CSP 限制
            java_script_enabled=True,
            ignore_https_errors=True,
            record_har_path=None,
            record_har_omit_content=True,
            viewport={'width': 1280, 'height': 800},
            #禁用缓存，避免缓存溢出
            permissions=[],
            locale="zh-CN"
        )

        page = await context.new_page()

        # 防反爬脚本注入
        await init_page(page)

        # 设置拦截器
        async def handle_response(response):
            try:
                if "wbdflightlist" in response.url and response.status == 200:
                    print(f" 捕获目标接口: {response.url}")
                    body = await response.body()
                    json_data = process_flight_data(json.loads(body.decode('utf-8', errors='ignore')))
                    with open(filename, "w", encoding="utf-8") as f:
                        json.dump(json_data, f, ensure_ascii=False, indent=2)
                    print(f" 数据保存成功: {filename}")
            except Exception as e:
                print(f" 解析错误: {e}")

        page.on("response", handle_response)
        await page.goto(url, wait_until="networkidle", timeout=10000)
        # i=0
        # while i<RETRY:
        #     i=i+1
        #     fail_txt= await page.wait_for_selector('div.e-txt',timeout=5000)
        #     if fail_txt:
        #         print(f"第{i}次尝试重启页面")
        #         await page.reload()
        #         await page.wait_for_timeout(5000)
        #     else:
        #         print("正常加载出页面")
        #         break
        # if i>=RETRY:
        #     await browser.close()
        #     print("连续三次刷新页面失败，可能是cookie失效，要重新获取cookie。若重新获取cookie仍失败则可能账号挂掉了")
        #     asyncio.run(login())
        #     #要继续获取



        await page.wait_for_timeout(2000)

        await browser.close()


if __name__ == '__main__':
    start_time = time.time()

    scity = "杭州"
    ecity = "上海"
    sdate = "2025-08-07"

    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)

    if not scity_code or not ecity_code:
        raise ValueError("城市代码未找到")

    url = f"https://flight.qunar.com/site/oneway_list.htm?searchDepartureAirport={scity}&searchArrivalAirport={ecity}&searchDepartureTime={sdate}&nextNDays=0&startSearch=true&fromCode={scity_code}&toCode={ecity_code}&from=flight_dom_search&lowestPrice=null"

    asyncio.run(get_all_air(url))

    end_time = time.time()

    print(f"程序运行时间是: {end_time - start_time:.2f} 秒")
