import random
import traceback
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from playwright.async_api import async_playwright,Playwright

# MCP 服务
mcp = FastMCP("HotelQueryService")

HEADLESS_MODE = False
login_file = "air_series/qunar_login_state.json"
Path("hotel_data").mkdir(parents=True, exist_ok=True)


class HotelRoom(BaseModel):
    room_img: Optional[str] = ""
    room_name: Optional[str] = ""
    room_info: Optional[List[str]] = []
    room_price: Optional[str] = ""
    room_rule: Optional[str] = ""


class HotelResponse(BaseModel):
    hotel_name: Optional[str] = ""
    img_list: Optional[List[str]] = []
    dangci: Optional[str] = ""
    decoration: Optional[str] = ""
    score: Optional[str] = ""
    address: Optional[str] = ""
    map_car_info: Optional[str] = ""
    room_list: List[HotelRoom] = []


@mcp.tool()
async def search_hotel(
    hotel_url: str = Field(..., description="酒店URL")
) -> HotelResponse:
    """
    滑动增强版：Linux 下稳定触发房型信息加载
    """
    async with async_playwright() as p:

        browser = await p.chromium.launch(
            headless=HEADLESS_MODE,
            args=['--disable-blink-features=AutomationControlled']
        )
        context = await browser.new_context(
            storage_state=login_file,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/125.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # 反检测脚本增强
        await page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        window.chrome = { runtime: {} };
        Object.defineProperty(navigator, 'permissions', {
            get: () => ({
                query: (parameters) => ({
                    then: (resolve) => resolve({ state: parameters.name === 'notifications' ? 'denied' : 'granted' })
                })
            }),
        });
        """)

        await page.goto(hotel_url)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(2000)

        # 👉 1️⃣ 自动点击「查看更多房型」按钮
        more_button = await page.query_selector("p.more-price") or await page.query_selector("p.physic-show-more")
        if more_button:
            await more_button.click()
            await page.wait_for_timeout(2000)

        # 👉 2️⃣ 循环滑动：模拟懒加载
        scroll_height = await page.evaluate("document.body.scrollHeight")
        viewport_height = await page.evaluate("window.innerHeight")
        offset = 0

        while offset < scroll_height:
            await page.evaluate(f"window.scrollTo(0, {offset});")
            await page.wait_for_timeout(500)
            offset += viewport_height // 2
            scroll_height = await page.evaluate("document.body.scrollHeight")  # 动态高度可能变

        # 最后再滑到最底
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
        await page.wait_for_timeout(2000)

        # 👉 3️⃣ 等房型信息必出现
        await page.wait_for_selector("li.prod-item, div.phy-item", timeout=15000)

        hotel_data = HotelResponse()

        try:
            hotel_name_ele = await page.query_selector("div.hotel-name-left")
            hotel_data.hotel_name = (await hotel_name_ele.inner_text()).strip() if hotel_name_ele else "unknown"

            img_wrap = await page.query_selector("div.multiImageWrap")
            if img_wrap:
                imgs = await img_wrap.query_selector_all("img")
                hotel_data.img_list = [
                    await img.get_attribute("src")
                    for img in imgs if await img.get_attribute("src")
                ]

            dangci_ele = await page.query_selector("span.dangci")
            hotel_data.dangci = (await dangci_ele.inner_text()).strip() if dangci_ele else ""

            deco_ele = await page.query_selector("p.decoration")
            if deco_ele:
                deco_list = [
                    (await span.inner_text()).strip()
                    for span in await deco_ele.query_selector_all("span")
                ]
                hotel_data.decoration = ",".join(deco_list)
            else:
                hotel_data.decoration = ""

            score_ele = await page.query_selector("span.num")
            hotel_data.score = (await score_ele.inner_text()).strip() if score_ele else ""

            address_ele = await page.query_selector("p.sub-desc")
            hotel_data.address = (await address_ele.inner_text()).strip() if address_ele else ""

            map_ele = await page.query_selector("div.map-car-right")
            hotel_data.map_car_info = (await map_ele.inner_text()).strip() if map_ele else ""

            prod_items = await page.query_selector_all("li.prod-item") or await page.query_selector_all("div.phy-item")

            hotel_data.room_list = []
            for room in prod_items:
                room_dict = HotelRoom()

                img = await room.query_selector("div.img-box img")
                room_dict.room_img = await img.get_attribute("src") if img else ""

                name = await room.query_selector("p.vendor-romm-title span") or await room.query_selector(
                    "p.room-title")
                room_dict.room_name = (await name.inner_text()).strip() if name else ""

                info_spans = await room.query_selector_all("p.room-price-info span") or await room.query_selector_all(
                    "div.room-info-list span")
                if info_spans:
                    room_dict.room_info = [
                        (await span.inner_text()).strip()
                        for span in info_spans
                    ]

                price_ele = await room.query_selector("p.price") or await room.query_selector("p span.price")
                if price_ele:
                    text = await price_ele.inner_text()
                    room_dict.room_price = ''.join([p for p in text if p.isdigit()])

                rule = await room.query_selector("p.basic-list span")
                room_dict.room_rule = (await rule.inner_text()).strip() if rule else ""

                hotel_data.room_list.append(room_dict)

        except Exception as e:
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=f"解析失败: {e}")
        finally:
            await browser.close()

        return hotel_data


if __name__ == '__main__':
    import asyncio

    async def local_test():
        print("开始本地测试 search_hotel ...")
        result = await search_hotel(
            hotel_url="https://touch.qunar.com/hotelcn/hangzhou/dt-64670?seq=hangzhou_64670&cityUrl=hangzhou&extra=%7B%22highQuality%22%3Afalse%7D&checkInDate=2025-08-04&checkOutDate=2025-08-05"
        )
        print(result)

    asyncio.run(local_test())

    # mcp.settings.host = os.getenv("MCP_HOST", "0.0.0.0")
    # mcp.settings.port = int(os.getenv("MCP_PORT", "9633"))
    # mcp.run(transport="sse")
