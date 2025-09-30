import sys
import asyncio
import os
import json
import traceback
from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from fastapi import HTTPException, APIRouter
from playwright.async_api import async_playwright

# -----------------
# 兼容 Windows loop
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# -----------------
mcp = FastMCP("CtripFlightQueryService")

# -----------------
with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]

# -----------------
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
            user_agent="Mozilla/5.0",
            locale="zh-CN"
        )
        page = await context.new_page()

        future = asyncio.Future()

        async def handle_response(response):
            if "batchSearch" in response.url:
                body = await response.json()
                future.set_result(body)

        page.on("response", handle_response)
        await page.goto(url)

        try:
            raw_data = await asyncio.wait_for(future, timeout=20)
        except asyncio.TimeoutError:
            await browser.close()
            raise Exception("Timeout waiting for batchSearch")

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
            duration = f"{flight_segment['duration'] // 60}时{flight_segment['duration'] % 60}分"

            prices = []
            for price_item in itinerary['priceList']:
                adult_price = price_item['adultPrice']
                discount = price_item['priceUnitList'][0]['flightSeatList'][0].get('discountRate', 1)
                seat_type = "经济舱"
                price_type = f"{round(discount * 10, 1)}折" if discount < 1 else "全价"
                prices.append(SeatInfo(
                    seat_type=seat_type,
                    price=f"¥{adult_price}",
                    price_type=price_type
                ))

            result.append(FlightInfo(
                airline=airline,
                flight_number=flight_number,
                departure={"time": departure_time, "airport": departure_airport},
                arrival={"time": arrival_time, "airport": arrival_airport},
                duration=duration,
                prices=prices,
                base_price=prices[0].price if prices else "",
                fees="机建+燃油：50+20元"
            ))

    return result


# MCP 注册工具
@mcp.tool()
async def query_flights(
    scity: str = Field(..., description="出发城市"),
    ecity: str = Field(..., description="到达城市"),
    sdate: str = Field(..., description="出发日期 YYYY-MM-DD")
) -> FlightResponse:
    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)
    if not scity_code or not ecity_code:
        raise HTTPException(status_code=400, detail="城市匹配不到")
    flights = await scrape_and_parse(scity_code, ecity_code, sdate)
    return FlightResponse(flights=flights)


# FastAPI 路由
router = APIRouter()

@router.post("/query_flights")
async def query_flights_api(scity: str, ecity: str, sdate: str):
    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)
    if not scity_code or not ecity_code:
        return {"code": 1, "msg": "城市匹配不到", "data": []}
    flights = await scrape_and_parse(scity_code, ecity_code, sdate)
    return {"code": 0, "msg": "success", "data": [f.dict() for f in flights]}

# 挂载到 MCP FastAPI
mcp.app.include_router(router, prefix="/api")

# 启动
if __name__ == "__main__":
    mcp.settings.host = "0.0.0.0"
    mcp.settings.port = 9633
    mcp.run(transport="sse")
