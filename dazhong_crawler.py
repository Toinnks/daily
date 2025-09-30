import random
import re
from playwright.async_api import async_playwright
import json
import asyncio
from pathlib import Path

LOGIN_URL="https://account.dianping.com/pclogin?redir=https://m.dianping.com/dphome"
LOGIN_FILE="dazhong_login_state.json"
USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/604.1"
HEAD_MODE = False
BASE_URL="https://m.dianping.com/shoplist/3/search?from=m_search&keyword=%E7%BD%91%E5%90%A7"
OUTPUT_DIR = Path("dazhong-wangba-data")
OUTPUT_DIR.mkdir(exist_ok=True)
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
USER_DATA_DIR = r"C:\Users\26601\AppData\Local\Microsoft\Edge\User Data"

#页面初始化反爬
async def anti_detect(page):
    await page.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
    """)

async def login_dazhong():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEAD_MODE)
        context = await browser.new_context(
            user_agent=USER_AGENT
        )
        page=await context.new_page()
        await anti_detect(page)
        await page.goto(LOGIN_URL)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(30*1000)
        print("30秒登录时间：")
        try:
            await context.storage_state(path="dazhong_login_state.json")
        except Exception as e:
            print(f"登录过程中出现错误: {str(e)}")
            # 添加截图功能以便调试
            await page.screenshot(path="dazhong_login_error.png")
        finally:
            await page.wait_for_timeout(2000)
            await page.close()

        await browser.close()


async def crawl_detail(page, url,index):
    async def extract_text_with_default(selector, default="暂无"):
        try:
            element = await page.query_selector(selector)
            if element:
                return await element.text_content()
        except Exception as e:
            print(f"提取文本错误: {e} (选择器: {selector})")
        return default

    async def extract_attr_with_default(selector, attr, default="暂无"):
        try:
            element = await page.query_selector(selector)
            if element:
                return await element.get_attribute(attr)
        except Exception as e:
            print(f"提取属性错误: {e} (选择器: {selector}, 属性: {attr})")
        return default


    try:
        # 创建数据字典
        data = {}

        # 提取基本信息
        temp=await extract_text_with_default('span.shopName.wx-text')
        data["name"] = re.sub(r'[\\/*?:"<>|]', "", temp)
        data["address"] = await extract_text_with_default('span.addressText.wx-text')
        data["series"] = await extract_text_with_default('span.category.wx-text')
        data["open_hours"] = await extract_text_with_default(
            'span.biz-time.wx-text')
        data["img_url"] = await extract_attr_with_default('img.shopPic.fetchImgStart.fecthImgEnd', 'src')
        data["around"] = await extract_text_with_default('span.desc-addr-txt.wx-text')
        data["rank"] = await extract_text_with_default('div.rank-text.wx-view')
        data["avg_score"] = await extract_text_with_default('div.star-score.wx-view')
        data["else_score"] = await extract_text_with_default('span.scoreText.wx-text')
        data["avg_price"] = await extract_text_with_default('span.price.wx-text')
        data["comment_count"] = await extract_text_with_default(
            'span.reviews.wx-text')
        data["url"]=url

        # 提取活动列表
        data["activity_list"] = []
        activity_elements = await page.query_selector_all('div[data-launch-name="tuan"]')

        for activity in activity_elements:
            try:
                # 活动描述
                desc_element = await activity.query_selector('.item-title')
                activity_desc = await desc_element.text_content() if desc_element else "暂无"

                # 活动图片URL
                img_element = await activity.query_selector('.item-pic')
                activity_img_url = await img_element.get_attribute('src') if img_element else "暂无"

                # 活动价格
                price_element = await activity.query_selector('.sale-price')
                if price_element:
                    price_text = await price_element.text_content()
                    # 提取数字部分
                    activity_price = re.search(r'\d+', price_text).group() if price_text else "暂无"
                else:
                    activity_price = "暂无"

                # 活动销量
                sales_element = await activity.query_selector('.sale')
                activity_sales = await sales_element.text_content() if sales_element else "暂无"

                data["activity_list"].append({
                    "activity_desc": activity_desc.strip() if activity_desc != "暂无" else "暂无",
                    "activity_img_url": activity_img_url,
                    "activity_price": activity_price,
                    "activity_sales": activity_sales
                })

            except Exception as e:
                print(f"提取活动信息出错: {e}")
                data["activity_list"].append({
                    "activity_desc": "暂无",
                    "activity_img_url": "暂无",
                    "activity_price": "暂无",
                    "activity_sales": "暂无"
                })

        file_name = OUTPUT_DIR / f"{index}_{data['name']}.json"
        file_name.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"数据已保存: {file_name}")

    except Exception as e:
        print(f"爬取过程中出错: {e}")
    finally:
        await page.close()




async def crawl_all():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEAD_MODE)
        context = await browser.new_context(
            user_agent=USER_AGENT,
            storage_state=LOGIN_FILE
        )

        page=await context.new_page()
        await anti_detect(page)
        await page.goto(BASE_URL)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(1000*30)
        page_num=1
        index=1
        while True:
            try:
                ele_list = await page.locator("div.pic a").all()
                print(f"第{page_num}页共 {len(ele_list)} 个元素...")
                hrefs = []
                for link in ele_list:
                    href = await link.get_attribute("href")
                    if href:
                        hrefs.append(href)

                print(f"第{page_num}页共 {len(hrefs)} 条数据...")
                # await page.wait_for_timeout(100000)
                for href in hrefs:
                    await page.evaluate(f"window.scrollBy(0, {random.randint(100, 300)})")
                    await page.wait_for_timeout(10000)
                    await crawl_detail(context, href, index)
                    index += 1
                if len(hrefs)<15:
                    print("该页数据小于15条，已退出")
                    await page.screenshot(path="dazhong_page_error.png")
                    break
                page_num+=1
                next_url =f"{BASE_URL}/p{page_num}"
                print(f"翻页到: {next_url}")
                await page.goto(next_url)
                await page.wait_for_timeout(10000)
            except Exception as e:
                print(e)

        await context.close()

if __name__ == '__main__':
    asyncio.run(crawl_all())
    # asyncio.run(login_dazhong())
