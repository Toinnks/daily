from urllib.parse import quote
from playwright.async_api import async_playwright
import json
import asyncio
import time
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
HEAD = False

with open("china_cities.json", "r", encoding="utf-8") as f:
    CITY_LIST = json.load(f)["cities"]


def chinese_to_gbk(text):
    return quote(text.encode('GBK'))


async def get_all_air(url: str):
    async with async_playwright() as p:
        # 打开浏览器，设置无头模式
        browser = await p.chromium.launch(headless=HEAD)
        context = await browser.new_context(
            user_agent=USER_AGENT,
            storage_state="qunar_login_state.json"
        )

        page = await context.new_page()
        # page反爬初始化
        await page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        """)
        await page.goto(url)

        all_flights = []
        page_num = 1
        await page.wait_for_load_state("networkidle")
        while True:
            flights = await page.query_selector_all('div.b-airfly')
            for flight in flights:
                try:
                    flight_data = {}

                    # 提取航空公司信息
                    airline_elem = await flight.query_selector('div.air')
                    if airline_elem:
                        flight_data['airline'] = await airline_elem.inner_text()

                    # 提取航班号
                    num_elem = await flight.query_selector('div.num')
                    if num_elem:
                        flight_data['flight_number'] = await num_elem.inner_text()

                    # 提取出发时间
                    dep_time_elem = await flight.query_selector('div.sep-lf h2')
                    if dep_time_elem:
                        flight_data['departure_time'] = await dep_time_elem.inner_text()

                    # 提取出发机场
                    dep_airport_elem = await flight.query_selector('div.sep-lf p.airport')
                    if dep_airport_elem:
                        flight_data['departure_airport'] = await dep_airport_elem.inner_text()

                    # 提取到达时间
                    arr_time_elem = await flight.query_selector('div.sep-rt h2')
                    if arr_time_elem:
                        flight_data['arrival_time'] = await arr_time_elem.inner_text()

                    # 提取到达机场
                    arr_airport_elem = await flight.query_selector('div.sep-rt p.airport')
                    if arr_airport_elem:
                        flight_data['arrival_airport'] = await arr_airport_elem.inner_text()

                    # 提取飞行时长
                    duration_elem = await flight.query_selector('div.range')
                    if duration_elem:
                        flight_data['duration'] = await duration_elem.inner_text()

                    # 提取价格
                    price_elem = await flight.query_selector('span.fix_price')
                    if price_elem:
                        flight_data['price'] = await price_elem.get_attribute("title")
                    # 提取折扣

                    discount_elem = await flight.query_selector('span.v.dis')
                    if discount_elem:
                        flight_data['discount'] = await discount_elem.inner_text()
                    all_flights.append(flight_data)
                except Exception as e:
                    print("解析航班失败：", e)

            # 检查是否是最后一页
            next_page_disabled = await page.query_selector('em.page-link-disabled:has-text("下一页")')
            if next_page_disabled:
                print("已到达最后一页，停止爬取。")
                break

            # 模拟点击下一页
            next_page_button = await page.query_selector('a.page-link:has-text("下一页")')
            if next_page_button:
                await next_page_button.click()
                page_num += 1
                await page.wait_for_load_state("networkidle")
            else:
                print("找不到下一页按钮，提前结束。")
                break

            page_num += 1

        # 保存数据到JSON文件
        with open('../flights_data.json', 'w', encoding='utf-8') as f:
            json.dump(all_flights, f, ensure_ascii=False, indent=2)

        print(f"共爬取 {len(all_flights)} 条航班信息，已保存到 flights_data.json")

        await browser.close()


if __name__ == '__main__':
    start_time=time.time()
    scity="广州"
    ecity="杭州"
    sdate="2025-08-13"
    scity_code = next((c['dcCode'] for c in CITY_LIST if scity in c['dcCityName']), None)
    ecity_code = next((c['dcCode'] for c in CITY_LIST if ecity in c['dcCityName']), None)

    if not scity_code or not ecity_code:
        raise ValueError("城市代码未找到")
    url = f"https://flight.qunar.com/site/oneway_list.htm?searchDepartureAirport={scity}&searchArrivalAirport={ecity}&searchDepartureTime={sdate}&nextNDays=0&startSearch=true&fromCode={scity_code}&toCode={ecity_code}&from=flight_dom_search&lowestPrice=null"
    asyncio.run(get_all_air(url))
    end_time = time.time()
    print(f"程序运行时间是:{end_time-start_time}")
