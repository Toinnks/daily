import asyncio
import json
import os
from dataclasses import dataclass, asdict
from typing import List

from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP

from playwright.async_api import async_playwright

mcp = FastMCP("CtripFlightQueryTool")

# === 城市代码 ===
with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]


@dataclass
class SeatInfo:
    seat_type: str
    price: str
    price_type: str


@dataclass
class FlightInfo:
    airline: str
    flight_number: str
    departure: dict
    arrival: dict
    duration: str
    prices: List[SeatInfo]
    base_price: str
    fees: str


class QueryFlightRequest(BaseModel):
    scity: str = Field(..., description="出发城市中文名，如 北京")
    ecity: str = Field(..., description="到达城市中文名，如 上海")
    sdate: str = Field(..., description="出发日期，如 2025-08-13")


def process_raw_data(all_raw_data_list):
    result = []
    for raw_data_item in all_raw_data_list:
        body = raw_data_item.get('body', {})
        if 'data' not in body or 'flightItineraryList' not in body['data']:
            continue

        for itinerary in body['data']['flightItineraryList']:
            if not itinerary.get('flightSegments') or not itinerary['flightSegments'][0].get('flightList'):
                continue

            flight_segment = itinerary['flightSegments'][0]
            flight = flight_segment['flightList'][0]

            airline = flight.get('marketAirlineName', 'N/A')
            flight_number = flight.get('flightNo', 'N/A')

            departure_datetime_str = flight.get('departureDateTime', ' ')
            departure_time = departure_datetime_str.split(' ')[1] if ' ' in departure_datetime_str else 'N/A'

            arrival_datetime_str = flight.get('arrivalDateTime', ' ')
            arrival_time = arrival_datetime_str.split(' ')[1] if ' ' in arrival_datetime_str else 'N/A'

            departure_airport = f"{flight.get('departureAirportCode', '')} {flight.get('departureAirportName', '')} {flight.get('departureTerminal', '')}".strip()
            arrival_airport = f"{flight.get('arrivalAirportCode', '')} {flight.get('arrivalAirportName', '')} {flight.get('arrivalTerminal', '')}".strip()

            duration_minutes = flight_segment.get('duration', 0)
            duration = f"{duration_minutes // 60}时{duration_minutes % 60}分"

            prices = []
            for price_item in itinerary.get('priceList', []):
                adult_price = price_item.get('adultPrice', 0)
                discount = 1
                if price_item.get('priceUnitList') and price_item['priceUnitList'][0].get('flightSeatList'):
                    discount = price_item['priceUnitList'][0]['flightSeatList'][0].get('discountRate', 1)

                seat_type = "经济舱"
                price_type = f"{round(discount * 10, 1)}折" if discount < 1 else "全价"

                prices.append(SeatInfo(
                    seat_type=seat_type,
                    price=f"¥{adult_price}",
                    price_type=price_type
                ))

            if prices:
                flight_info = FlightInfo(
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
                    base_price=prices[0].price,
                    fees="机建+燃油：50+20元"
                )
                result.append(flight_info)

    return result


async def scrape_flights(scity_code: str, ecity_code: str, sdate: str):
    url = f"https://flights.ctrip.com/online/list/oneway-{scity_code}-{ecity_code}?depdate={sdate}&cabin=Y_S_C_F"

    intercepted_responses = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/125.0.0.0 Safari/537.36",
            locale="zh-CN"
        )
        page = await context.new_page()
        await page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        """)
        async def handle_request(route, request):
            if "batchSearch" in request.url:
                response = await route.fetch()
                body_bytes = await response.body()

                with open("batchSearch_stream_response.json", "wb") as f:
                    f.write(body_bytes)

                try:
                    body = json.loads(body_bytes)
                except Exception:
                    body = {}

                intercepted_responses.append({
                    "url": response.url,
                    "status": response.status,
                    "headers": dict(response.headers),
                    "body": body
                })

                await route.fulfill(
                    status=response.status,
                    headers=response.headers,
                    body=body_bytes
                )
            else:
                await route.continue_()

        await context.route("**/*", handle_request)

        await page.goto(url)
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(5)

        await browser.close()

    with open("batchSearch_all_intercepted.json", "w", encoding="utf-8") as f:
        json.dump(intercepted_responses, f, ensure_ascii=False, indent=2)

    processed = process_raw_data(intercepted_responses)
    output_data = [asdict(flight) for flight in processed]

    with open("../processed_flights.json", "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    return output_data


# === 真正的 MCP Tool ===
@mcp.tool()
async def query_flights(
        scity: str = Field(..., description="出发城市"),
        ecity: str = Field(..., description="到达城市"),
        sdate: str = Field(..., description="出发日期，格式 YYYY-MM-DD")
) -> dict:
    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)

    if not scity_code or not ecity_code:
        raise ValueError("城市代码未找到")

    flights = await scrape_flights(scity_code, ecity_code, sdate)
    return {"flights": flights}


if __name__ == "__main__":
    # import asyncio
    # async def local_test():
    #     print("开始本地测试 search_hotel ...")
    #     result = await query_flights(
    #         scity="北京",
    #         ecity="上海",
    #         sdate="2025-08-13"
    #     )
    #     print(result)
    # asyncio.run(local_test())
    mcp.settings.host = os.getenv("MCP_HOST", "0.0.0.0")
    mcp.settings.port = int(os.getenv("MCP_PORT", "9633"))
    mcp.run(transport="sse")
