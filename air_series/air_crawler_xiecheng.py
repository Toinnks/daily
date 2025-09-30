import json
from playwright.sync_api import sync_playwright
from typing import List, Dict, Any

# 账号
accounts = "19730046531"
# 密码
passwords = "s123456789"

def scrape_and_parse(scity: str, ecity: str, sdate: str,url:str) -> List[Dict[str, Any]]:

    result = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # 这里可以先用 False，方便看浏览器
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0"
        )
        page = context.new_page()
        page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });.
        """)

        response_data = {}

        def handle_response(response):
            if "batchSearch" in response.url:
                try:
                    body = response.json()
                    print(str(body)[:500])
                    response_data.update(body)
                except Exception as e:
                    print(f"Failed to parse JSON: {e}")

        page.on("response", handle_response)

        page.goto(url)

        print(f"已经跳转: {url}")
        page.wait_for_timeout(1000*180)  # 可调长一点，如 8000ms

        browser.close()

        if not response_data:
            raise Exception("No batchSearch response received")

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


if __name__ == "__main__":
    scity = "上海"
    ecity = "郑州"
    sdate = "2025-08-09"

    with open("china_cities.json", "r", encoding="utf-8") as f:
        city_list = json.load(f)['cities']

    scity_code = next((c['dcCode'] for c in city_list if c['dcCityName'] == scity), None)
    ecity_code = next((c['dcCode'] for c in city_list if c['dcCityName'] == ecity), None)

    if not scity_code or not ecity_code:
        print("城市名匹配不到城市编码")
        exit()
    url = f"https://flights.ctrip.com/online/list/oneway-cgo-hgh?_=1&depdate=2025-08-06&cabin=Y_S_C_F"
    result = scrape_and_parse(scity_code, ecity_code, sdate,url)
    print(json.dumps(result, ensure_ascii=False, indent=2))
