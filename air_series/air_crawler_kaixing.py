

from datetime import datetime
from playwright.sync_api import sync_playwright
import json
import time

#pip install playwright
#playwright install

BASE_URL="https://www.airkx.com/domesticAirTickets"

HEADLESS_MODE = False    #是否不显示浏览器，登录时默认显示
start_date='2025-09-12'
start_city='上海'
end_city='北京'
time_gap=200
def calculate_month_diff(target_date_str):

    current = datetime.now()
    target = datetime.strptime(target_date_str, "%Y-%m-%d")
    return max(0, (target.year - current.year) * 12 + (target.month - current.month))

def extract_flight_info(flight_item):
    """提取单个航班信息"""
    return {
        "airline": flight_item.locator(".fiab--air-company__name").inner_text().strip(),
        "flight_number": flight_item.locator(".fiab--air-info__no").inner_text().strip(),
        "seat_type": flight_item.locator(".fiab--air-info__seat").inner_text().strip(),
        "departure": {
            "time": flight_item.locator(".fipb--info >> nth=0 >> .fipb--date").inner_text().strip(),
            "airport": flight_item.locator(".fipb--info >> nth=0 >> .fipb--airport").inner_text().strip()
        },
        "arrival": {
            "time": flight_item.locator(".fipb--info >> nth=1 >> .fipb--date").inner_text().strip(),
            "airport": flight_item.locator(".fipb--info >> nth=1 >> .fipb--airport").inner_text().strip()
        },
        "duration": flight_item.locator(".fipb--toinfo__time").inner_text().strip(),
        "prices": [
            {
                "seat_type": item.locator(".flight-item--moreseat--seatitem__seat").inner_text().strip(),
                "price": item.locator(".fibb-price").inner_text().strip(),
                "price_type": item.locator(".fibb-other > span:first-child").inner_text().strip()
            }
            for item in flight_item.locator(".flight-item--moreseat--seatitem").all()
        ],
        "base_price": flight_item.locator(".fibb-price").first.inner_text().strip(),
        "fees": flight_item.locator(".flight-item--footer > span:last-child").inner_text().strip()
    }
#<span class="ant-picker-next-icon"></span>
def search_chrome():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS_MODE,
                                    args=['--disable-blink-features=AutomationControlled']
                                    )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
        page=context.new_page()
        page.add_init_script("""
           Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
           Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
           Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
           """)
        page.goto(BASE_URL)
        page.wait_for_load_state("networkidle")
        page.locator("input#rc_select_0").type(start_city, delay=time_gap)
        page.wait_for_timeout(time_gap)
        page.query_selector_all("div.ant-select-item-option-content")[0].click()

        # class ="ant-select-item-option-content" > 乌海(WUA) < / div >
        page.locator("input#rc_select_1").type(end_city, delay=time_gap)
        page.wait_for_timeout(time_gap)
        page.query_selector_all("div.ant-select-item-option-content")[1].click()

        page.locator('input[placeholder="请选择"]').click()
        page.wait_for_timeout(time_gap)
        month_diff = calculate_month_diff(start_date)
        next_month_button = page.locator("button.ant-picker-header-next-btn")
        next_month_button.click(delay=time_gap, click_count=month_diff)

        page.locator(f'td[title="{start_date}"]').click()
        page.wait_for_timeout(time_gap)
        page.locator('div.btn-search').click()

        page.wait_for_load_state("networkidle")

        flights = page.locator(".flight-item").all()
        flight_data = []
        for flight in flights:
            flight_data.append(extract_flight_info(flight))

            # 保存为JSON文件
        with open("../flights.json", "w", encoding="utf-8") as f:
            json.dump(flight_data, f, ensure_ascii=False, indent=2)
        browser.close()
if __name__ == '__main__':
    start_time = time.time()
    search_chrome()
    end_time = time.time()  # 记录结束时间
    elapsed_time = end_time - start_time  # 计算耗时
    print(f"程序运行时间: {elapsed_time:.6f} 秒")

    # pip install playwright -i https: // pypi.tuna.tsinghua.edu.cn / simple