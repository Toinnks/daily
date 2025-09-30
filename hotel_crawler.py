import json
import os
import random
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

START_DATE = '2025-07-25'
END_DATE = '2025-07-26'
LOW_SWIPE_STEP = 400  # 随机滑动最小像素
HIGH_SWIPE_STEP = 500  # 随机滑动最大像素
SWIPE_INTERVAL = 0.8  # 单次滑动间隔
WAIT_BETWEEN_HOTELS = 3  # 爬完一个酒店后等待时间
MAX_RETRY = 3          #解析单个酒店的最大尝试次数
COUNT = 1      #从哪里开始爬酒店
HEADLESS_MODE = False    #是否不显示浏览器，登录时默认显示
DATA_FOLDER = "hotel_data"
base_url = "https://touch.qunar.com"
hotel_url = f"{base_url}/hotelcn/hangzhou/?city=%E6%9D%AD%E5%B7%9E&cityUrl=hangzhou&checkInDate=f{START_DATE}&checkOutDate=f{END_DATE}&sort=0"
login_url = "https://user.qunar.com/mobile/login.jsp?goback=1&loginType=normal&ret="
login_file = "air_series/qunar_login_state.json"  #保存登录数据的文件
Path(DATA_FOLDER).mkdir(parents=True, exist_ok=True)

'''
保存的单个酒店url是https://touch.qunar.com/hotelcn/hangzhou/dt-59162
访问时酒店的实际url是https://touch.qunar.com/hotelcn/hangzhou/dt-59162?checkInDate=2025-07-24&checkOutDate=2025-07-26&seq=hangzhou_59162
也就加了一些字段
'''


def anti_detect(page):
    page.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });.
    """)


def parse_detail(page, href, index, price):
    page.wait_for_timeout(1000 * random.randint(1, 3))
    hotel_data = {}

    try:
        hotel_name_ele = page.query_selector("div.hotel-name-left")
        hotel_name = hotel_name_ele.inner_text().strip() if hotel_name_ele else f"unknown_{index}"
        hotel_data["url"] = f"https://touch.qunar.com{href}"
        hotel_data["hotel_name"] = hotel_name
        hotel_data["hotel_low_price"] = price

        img_wrap = page.query_selector("div.multiImageWrap")
        img_list = []
        if img_wrap:
            imgs = img_wrap.query_selector_all("img")
            img_list = [img.get_attribute("src") for img in imgs if img.get_attribute("src")]
        hotel_data["img_list"] = img_list

        dangci_ele = page.query_selector("span.dangci")
        hotel_data["dangci"] = dangci_ele.inner_text().strip() if dangci_ele else ""

        deco_ele = page.query_selector("p.decoration")
        if deco_ele:
            deco_list = [span.inner_text().strip() for span in deco_ele.query_selector_all("span")]
            hotel_data["decoration"] = ",".join(deco_list)
        else:
            hotel_data["decoration"] = ""

        score_ele = page.query_selector("span.num")
        hotel_data["score"] = score_ele.inner_text().strip() if score_ele else ""

        address_ele = page.query_selector("p.sub-desc")
        hotel_data["address"] = address_ele.inner_text().strip() if address_ele else ""

        map_ele = page.query_selector("div.map-car-right")
        hotel_data["map_car_info"] = map_ele.inner_text().strip() if map_ele else ""

        more_button = page.query_selector("p.more-price") or page.query_selector("p.physic-show-more")
        if more_button:
            print(f'抓取{hotel_name}已售完房型')
            more_button.click()
        hotel_data["room_list"] = []
        prod_items = page.query_selector_all("li.prod-item") or page.query_selector_all("div.phy-item")

        for idx, room in enumerate(prod_items):
            room_dict = {}
            img = room.query_selector("div.img-box img")
            room_dict["room_img"] = img.get_attribute("src") if img else ""

            name = room.query_selector("p.vendor-romm-title span") or room.query_selector("p.room-title")
            room_dict["room_name"] = name.inner_text().strip() if name else ""

            info_spans = room.query_selector_all("p.room-price-info span") or room.query_selector_all(
                "div.room-info-list span")
            room_dict["room_info"] = [span.inner_text().strip() for span in info_spans] if info_spans else []

            price_ele = room.query_selector("p.price") or room.query_selector("p span.price")
            room_dict["room_price"] = ''.join([p for p in price_ele.inner_text() if p.isdigit()]) if price_ele else ""

            rule = room.query_selector("p.basic-list span")
            room_dict["room_rule"] = rule.inner_text().strip() if rule else ""

            hotel_data["room_list"].append(room_dict)
        safe_hotel_name = "".join(c for c in hotel_name if c.isalnum() or c in (" ", "_", "-", "·")).strip()
        json_file = f"{DATA_FOLDER}/{index}_{safe_hotel_name}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(hotel_data, f, ensure_ascii=False, indent=2)
        print(f" 已保存: {json_file}")

    except Exception as e:
        print(f" 解析失败: {e}")


def search_hotel():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS_MODE,
                                    args=['--disable-blink-features=AutomationControlled']
                                    )
        context = browser.new_context(
            storage_state=login_file,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        anti_detect(page)

        page.goto(hotel_url)
        page.wait_for_load_state("networkidle")

        hotel_index = 1
        crawled_hrefs = set()

        while True:
            hotel_queue = []
            href_items = page.query_selector_all("a.mh-list-seo-a")
            print(f"当前检测到酒店总数: {len(href_items)}")
            if len(href_items)<COUNT:
                hotel_index=len(href_items)
                print(f'未满足从第{COUNT}个酒店开始的要求')
            else:
                if hotel_index<COUNT:
                    hotel_index=COUNT
                price_items = page.query_selector_all("span.price")
                for i in range(COUNT,len(href_items)):
                    try:
                        href = href_items[i].get_attribute("href")
                        if not href or href in crawled_hrefs:
                            continue

                        price = price_items[i].inner_text().strip() if price_items[i] else ""

                        hotel_queue.append((href, price))
                        crawled_hrefs.add(href)
                    except Exception as e:
                        print(f" 解析单个酒店失败: {e}")

            if hotel_queue:
                print(f"新增 {len(hotel_queue)} 条酒店，开始爬取...")
                for href, price in hotel_queue:
                    retry = 0
                    while retry < MAX_RETRY:
                        detail = None
                        try:
                            detail = context.new_page()
                            anti_detect(detail)
                            detail.goto(f"https://touch.qunar.com{href}")
                            detail.wait_for_load_state("networkidle")
                            parse_detail(detail, href, hotel_index, price)
                            detail.close()
                            hotel_index += 1
                            time.sleep(random.randint(2, 5))
                            break
                        except Exception as e:
                            print(f" 失败，重试({retry + 1}/{MAX_RETRY}): {e}")
                            if detail:
                                detail.close()
                            time.sleep(5)
                            retry += 1

                    if retry == MAX_RETRY:
                        print(f" 放弃：{hotel_index} - {href}")

            else:
                print(" 继续滑动加载......")
                page.evaluate(f"window.scrollBy(0, {random.randint(LOW_SWIPE_STEP, HIGH_SWIPE_STEP)})")
                time.sleep(SWIPE_INTERVAL)

                # 等待新酒店元素出现（可选）
                page.wait_for_timeout(1000)  # 等 1s 给页面加载时间

                scroll_height = page.evaluate("document.body.scrollHeight")
                scroll_top = page.evaluate("window.scrollY + window.innerHeight")
                if scroll_top >= scroll_height:
                    print(" 已滑到底，没有更多数据")
                    break

        browser.close()


def login():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()

        page = context.new_page()
        page.goto(login_url)

        time.sleep(60)

        context.storage_state(path="air_series/qunar_login_state.json")
        print(f"登录信息已保存到{login_file}")

        browser.close()


if __name__ == '__main__':
    if os.path.exists(login_file):
        print(f"{login_file}登录文件已存在，开始爬取（若登录过期删除文件重新登录）")
        search_hotel()
    else:
        print(f"{login_file}登录文件不存在，请登录,60s登录时间")
        login()