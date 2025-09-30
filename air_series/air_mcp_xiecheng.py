import os
import json
import traceback
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from fastapi import HTTPException

from playwright.async_api import async_playwright

mcp = FastMCP("CtripFlightQueryService")

# -----------------------------
# 可选：加载城市映射
with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]

# -----------------------------
# Pydantic 定义
class SeatInfo(BaseModel):
    seat_type: str
    price: str
    price_type: str

class FlightInfo(BaseModel):
    airline: str
    flight_number: str
    departure: Dict[str, str]
    arrival: Dict[str, str]
    duration: str
    prices: List[SeatInfo]
    base_price: str
    fees: str

class FlightResponse(BaseModel):
    flights: List[FlightInfo]


async def scrape_and_parse(scity_code: str, ecity_code: str, sdate: str) -> List[FlightInfo]:
    url = f"https://flights.ctrip.com/online/list/oneway-{scity_code}-{ecity_code}?depdate={sdate}&cabin=y_s_c_f&adult=1&child=0&infant=0"

    result: List[FlightInfo] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/125.0.0.0 Safari/537.36",
            locale="zh-CN"
        )
        page = await context.new_page()

        future = asyncio.Future()

        async def handle_response(response):
            if "batchSearch" in response.url:
                try:
                    body = await response.json()
                    future.set_result(body)
                except Exception as e:
                    print(f"Failed to parse JSON: {e}")

        page.on("response", handle_response)

        await page.goto(url)
        print(f"Loaded: {url}")

        try:
            raw_data = await asyncio.wait_for(future, timeout=20)
        except asyncio.TimeoutError:
            await browser.close()
            raise Exception("Timeout: batchSearch response not received in time")

        await browser.close()

        for itinerary in raw_data['data']['flightItineraryList']:
            flight_segment = itinerary['flightSegments'][0]
            flight = flight_segment['flightList'][0]

            airline = flight['marketAirlineName']
            flight_number = flight['flightNo']
            departure_time = flight['departureDateTime'].split(' ')[1]
            arrival_time = flight['arrivalDateTime'].split(' ')[1]
            departure_airport = f"{flight['departureAirportCode']} {flight['departureAirportName']} {flight['departureTerminal'] or ''}".strip()
            arrival_airport = f"{flight['arrivalAirportCode']} {flight['arrivalAirportName']} {flight['arrivalTerminal'] or ''}".strip()
            duration_minutes = flight_segment['duration']
            duration = f"{duration_minutes // 60}时{duration_minutes % 60}分"

            prices = []
            for price_item in itinerary['priceList']:
                adult_price = price_item['adultPrice']
                discount = price_item['priceUnitList'][0]['flightSeatList'][0].get('discountRate', 1)
                seat_type = "经济舱"  # 可根据实际 seatClass 判断
                price_type = f"{round(discount * 10, 1)}折" if discount < 1 else "全价"
                prices.append(SeatInfo(
                    seat_type=seat_type,
                    price=f"¥{adult_price}",
                    price_type=price_type
                ))

            result.append(FlightInfo(
                airline=airline,
                flight_number=flight_number,
                departure={
                    "time": departure_time,
                    "airport": departure_airport
                },
                arrival={
                    "time": arrival_time,
                    "airport": arrival_airport
                },
                duration=duration,
                prices=prices,
                base_price=prices[0].price if prices else "",
                fees="机建+燃油：50+20元"
            ))

    return result


@mcp.tool()
async def query_flights(
    scity: str = Field(..., description="出发城市"),
    ecity: str = Field(..., description="到达城市"),
    sdate: str = Field(..., description="出发日期，格式 YYYY-MM-DD")
) -> FlightResponse:
    """携程航班查询"""

    print(f"开始查询: {scity} -> {ecity} on {sdate}")

    try:
        datetime.strptime(sdate, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，应为 YYYY-MM-DD")

    try:
        scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
        ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)

        if not scity_code or not ecity_code:
            raise HTTPException(status_code=400, detail=f"城市匹配不到，请检查输入")

        print(f"城市代码：{scity_code} -> {ecity_code}")

        flights = await scrape_and_parse(scity_code, ecity_code, sdate)

        return FlightResponse(flights=flights)

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"查询异常: {str(e)}")


if __name__ == "__main__":
    import asyncio
    async def local_test():
        print("开始本地测试 search_hotel ...")
        result = await query_flights(
            scity="北京",
            ecity="上海",
            sdate="2025-08-13"
        )
        print(result)
    asyncio.run(local_test())
    # mcp.settings.host = os.getenv("MCP_HOST", "0.0.0.0")
    # mcp.settings.port = int(os.getenv("MCP_PORT", "9633"))
    # mcp.run(transport="sse")
