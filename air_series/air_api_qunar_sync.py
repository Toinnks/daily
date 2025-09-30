from playwright.sync_api import sync_playwright
import json
from datetime import datetime, timedelta
import time
import os

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
HEAD = False  # False表示有头模式，方便调试
filename = "../test.json"

with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]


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
        "price": flight_data["minPrice"],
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


def get_all_air(url: str):
    if not os.path.exists(SAVE_DIR):
        os.makedirs(SAVE_DIR)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEAD)
        context = browser.new_context(
            user_agent=USER_AGENT,
            storage_state="qunar_login_state.json",
            bypass_csp=True,  # 绕过 CSP 限制
            java_script_enabled=True,
            ignore_https_errors=True,
            record_har_path=None,
            record_har_omit_content=True,
            viewport={'width': 1280, 'height': 800},
            # 禁用缓存，避免缓存溢出
            permissions=[],
            locale="zh-CN"
        )

        page = context.new_page()

        # 防反爬脚本注入
        page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        """)

        # 设置拦截器
        def handle_response(response):
            try:
                if "wbdflightlist" in response.url and response.status == 200:
                    print(f" 捕获目标接口: {response.url}")
                    body = response.body()
                    json_data = process_flight_data(json.loads(body.decode('utf-8', errors='ignore')))
                    # timestamp = int(time.time())
                    # filename = os.path.join(SAVE_DIR, f"flightlist_{timestamp}.json")

                    with open(filename, "w", encoding="utf-8") as f:
                        json.dump(json_data, f, ensure_ascii=False, indent=2)
                    print(f" 数据保存成功: {filename}")
            except Exception as e:
                print(f" 解析错误: {e}")

        # 监听响应
        page.on("response", handle_response)

        page.goto(url, wait_until="networkidle", timeout=10000)

        time.sleep(2)  # 等待 JS 渲染加载完成

        browser.close()


if __name__ == '__main__':
    start_time = time.time()

    scity = "北京"
    ecity = "上海"
    sdate = "2025-08-13"

    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)

    if not scity_code or not ecity_code:
        raise ValueError("城市代码未找到")

    url = f"https://flight.qunar.com/site/oneway_list.htm?searchDepartureAirport={scity}&searchArrivalAirport={ecity}&searchDepartureTime={sdate}&nextNDays=0&startSearch=true&fromCode={scity_code}&toCode={ecity_code}&from=flight_dom_search&lowestPrice=null"

    get_all_air(url)

    end_time = time.time()

    print(f"程序运行时间是: {end_time - start_time:.2f} 秒")