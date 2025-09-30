from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any
from playwright.async_api import async_playwright
import json

app = FastAPI()


# ------- 参数模型 -------
class QueryParams(BaseModel):
    scity: str  # 出发城市中文名
    ecity: str  # 到达城市中文名
    sdate: str  # 出发日期，如 2025-08-02


# ------- 异步爬虫函数 -------
async def scrape_and_parse(scity: str, ecity: str, sdate: str) -> List[Dict[str, Any]]:
    # 城市编码映射
    with open("china_cities.json", "r", encoding="utf-8") as f:
        city_list = json.load(f)['cities']
    print(1111)
    scity_code = next((c['dcCode'] for c in city_list if c['dcCityName'] == scity), None)
    ecity_code = next((c['dcCode'] for c in city_list if c['dcCityName'] == ecity), None)

    if not scity_code or not ecity_code:
        raise ValueError("城市名匹配不到城市编码")

    url = (
        f"https://flights.ctrip.com/online/list/oneway-{scity_code}-{ecity_code}"
        f"?depdate={sdate}&cabin=y_s_c_f&adult=1&child=0&infant=0"
    )

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/125.0.0.0 Safari/537.36",
            locale="zh-CN"
        )
        page = await context.new_page()

        response_data = {}

        async def handle_response(response):
            if "batchSearch" in response.url:
                try:
                    body = await response.json()
                    response_data.update(body)
                except Exception as e:
                    print(f"Failed to parse JSON: {e}")

        page.on("response", handle_response)

        await page.goto(url)
        print(f"Loaded: {url}")

        await page.wait_for_timeout(5000)  # 等 5 秒

        await browser.close()

        if not response_data:
            raise Exception("No batchSearch response received")

        result = []
        raw_data = response_data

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
                seat_type = "经济舱"
                price_type = f"{round(discount * 10, 1)}折" if discount < 1 else "全价"
                prices.append({
                    "seat_type": seat_type,
                    "price": f"¥{adult_price}",
                    "price_type": price_type
                })

            result.append({
                "airline": airline,
                "flight_number": flight_number,
                "seat_type": prices[0]['seat_type'],
                "departure": {
                    "time": departure_time,
                    "airport": departure_airport
                },
                "arrival": {
                    "time": arrival_time,
                    "airport": arrival_airport
                },
                "duration": duration,
                "prices": prices,
                "base_price": prices[0]['price'],
                "fees": "机建+燃油：50+20元"
            })

    return result


# ------- FastAPI 接口 -------
@app.post("/query_flights")
async def query_flights(params: QueryParams):
    try:
        flights = await scrape_and_parse(params.scity, params.ecity, params.sdate)
        return {"code": 0, "msg": "success", "data": flights}
    except Exception as e:
        return {"code": 1, "msg": str(e), "data": []}


# 启动命令（终端里执行）
# uvicorn air_api:app --reload

