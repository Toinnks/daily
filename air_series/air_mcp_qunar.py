import os
import json
import traceback
import asyncio
import time
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from fastapi import HTTPException

from playwright.async_api import async_playwright

mcp = FastMCP("QunarFlightQueryService")

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

# -----------------------------
# 加载城市映射
with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]


# -----------------------------
# Pydantic 定义
class StopInfo(BaseModel):
    cities: List[str]
    airports: List[str]
    stop_time: str


class FlightDeparture(BaseModel):
    airport: str
    terminal: str
    time: str
    date: str
    highlight: bool = False


class FlightArrival(BaseModel):
    airport: str
    terminal: str
    time: str
    date: str
    highlight: bool = False


class DirectFlightInfo(BaseModel):
    type: str = "direct"
    flight_number: str
    airline: str
    departure: FlightDeparture
    arrival: FlightArrival
    flight_time: str
    plane_type: str
    meal: str
    price: int
    discount: str = ""
    stops: int
    stop_info: Optional[StopInfo] = None
    cross_day: str = ""
    late_time: str = ""
    price_labels: List[str] = []


class TransferSegment(BaseModel):
    segment: int
    flight_number: str
    airline: str
    departure: FlightDeparture
    arrival: FlightArrival
    flight_time: str
    plane_type: str
    meal: str = "无餐食"


class TransferFlightInfo(BaseModel):
    type: str = "transfer"
    flight_number: str
    price: int
    discount: str = ""
    total_flight_time: str = ""
    transfer_city: str = ""
    transfer_wait_time: str
    transfer_service: str = ""
    flights: List[TransferSegment]
    price_labels: List[str] = []
    transfer_services: str = ""


class FlightSummary(BaseModel):
    departure_city: str
    arrival_city: str
    total_flights: int
    min_price: int


class FlightResponse(BaseModel):
    summary: FlightSummary
    flights: List[Any]  # Can be DirectFlightInfo or TransferFlightInfo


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


async def scrape_and_parse(scity_code: str, ecity_code: str, scity: str, ecity: str, sdate: str) -> Dict[str, Any]:
    """爬取并解析去哪儿航班数据"""

    url = f"https://flight.qunar.com/site/oneway_list.htm?searchDepartureAirport={scity}&searchArrivalAirport={ecity}&searchDepartureTime={sdate}&nextNDays=0&startSearch=true&fromCode={scity_code}&toCode={ecity_code}&from=flight_dom_search&lowestPrice=null"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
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

        page = await context.new_page()

        # 防反爬脚本注入
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        """)
        #????????????????????????????????????????????????????????
        future = asyncio.Future()

        # 设置拦截器
        async def handle_response(response):
            try:
                #wbdflightlist是要拦截的请求，携带着所需要的数据
                if "wbdflightlist" in response.url and response.status == 200:
                    print(f"捕获目标接口: {response.url}")
                    body = await response.body()
                    raw_data = json.loads(body.decode('utf-8', errors='ignore'))
                    json_data = process_flight_data(raw_data)
                    future.set_result(json_data)
                    print("数据解析成功")
            except Exception as e:
                print(f"解析错误: {e}")

        # 监听响应
        page.on("response", handle_response)

        await page.goto(url, wait_until="networkidle", timeout=30000)
        print(f"页面加载完成: {url}")

        try:
            result = await asyncio.wait_for(future, timeout=20)
        except asyncio.TimeoutError:
            await browser.close()
            raise Exception("Timeout: wbdflightlist response not received in time")

        await browser.close()
        return result


@mcp.tool()
async def query_flights(
        scity: str = Field(..., description="出发城市"),
        ecity: str = Field(..., description="到达城市"),
        sdate: str = Field(..., description="出发日期，格式 YYYY-MM-DD")
) -> FlightResponse:
    """去哪儿航班查询"""

    print(f"开始查询: {scity} -> {ecity} on {sdate}")

    try:
        datetime.strptime(sdate, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，应为 YYYY-MM-DD")

    try:
        scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
        ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)

        if not scity_code or not ecity_code:
            raise HTTPException(status_code=400, detail=f"城市匹配不到，请检查输入: {scity}, {ecity}")

        print(f"城市代码：{scity_code} -> {ecity_code}")

        flight_data = await scrape_and_parse(scity_code, ecity_code, scity, ecity, sdate)

        return FlightResponse(**flight_data)

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"查询异常: {str(e)}")


if __name__ == "__main__":
    async def local_test():
        print("开始本地测试 query_flights ...")
        start_time = time.time()

        result = await query_flights(
            scity="郑州",
            ecity="兰州",
            sdate="2025-08-08"
        )

        end_time = time.time()

        print(f"查询结果: {result}")
        print(f"程序运行时间是: {end_time - start_time:.2f} 秒")


    asyncio.run(local_test())
    #
    # mcp.settings.host = os.getenv("MCP_HOST", "0.0.0.0")
    # mcp.settings.port = int(os.getenv("MCP_PORT", "9633"))
    # mcp.run(transport="sse")