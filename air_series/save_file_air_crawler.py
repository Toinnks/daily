import asyncio
import json
from dataclasses import dataclass, asdict
from typing import List
from playwright.async_api import async_playwright

# === 城市代码示例 ===
with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]


# === 数据结构 ===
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


# === 处理函数 ===
def process_raw_data(all_raw_data_list):
    result = []
    for raw_data_item in all_raw_data_list:
        body = raw_data_item.get('body', {})
        if 'data' not in body or 'flightItineraryList' not in body['data']:
            print(f"Warning: Missing 'data' or 'flightItineraryList' in {raw_data_item['url']}")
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


# === 主程序 ===
async def main(scity_code: str, ecity_code: str, sdate: str):
    url = f"https://flights.ctrip.com/online/list/oneway-{scity_code}-{ecity_code}?depdate={sdate}&cabin=Y_S_C_F"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/125.0.0.0 Safari/537.36",
            locale="zh-CN"
        )
        page = await context.new_page()

        intercepted_responses = []

        async def handle_request(route, request):
            if "batchSearch" in request.url:
                print(f"Intercepted batchSearch: {request.url}")

                # 用 route.fetch 发起请求
                response = await route.fetch()

                # 原始 body bytes
                body_bytes = await response.body()

                # 保存原始流文件
                filename = f"batchSearch_stream_response.json"
                with open(filename, "wb") as f:
                    f.write(body_bytes)

                print(f"Saved large response to {filename}")

                # 尝试转 JSON，留给后面处理
                try:
                    body = json.loads(body_bytes)
                except Exception as e:
                    print(f"JSON decode failed: {e}")
                    body = {}

                intercepted_responses.append({
                    "url": response.url,
                    "status": response.status,
                    "headers": dict(response.headers),
                    "body": body
                })

                # 让页面继续用
                await route.fulfill(
                    status=response.status,
                    headers=response.headers,
                    body=body_bytes
                )

            else:
                await route.continue_()

        # 用 route 拦截
        await context.route("**/*", handle_request)

        await page.goto(url)
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(5)

        await browser.close()

    # === 保存所有已解析 ===
    with open("batchSearch_all_intercepted.json", "w", encoding="utf-8") as f:
        json.dump(intercepted_responses, f, ensure_ascii=False, indent=2)

    print(f"已保存 {len(intercepted_responses)} 条批量响应解析结果")

    # === 二次处理 ===
    processed = process_raw_data(intercepted_responses)
    output_data = [asdict(flight) for flight in processed]

    with open("../processed_flights.json", "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"已保存 {len(output_data)} 条航班数据到 processed_flights.json")


# === 启动 ===
if __name__ == "__main__":
    scity = "北京"
    ecity = "上海"
    sdate = "2025-08-13"
    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)
    asyncio.run(main(scity_code, ecity_code, sdate))
