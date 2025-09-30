import random
import re
import time

from playwright.async_api import async_playwright
import json
import asyncio

import shutil
import tempfile
from pathlib import Path

LOGIN_URL="https://account.dianping.com/pclogin?redir=https://m.dianping.com/dphome"
LOGIN_FILE="dazhong_login_state.json"
USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/604.1"
HEAD_MODE = False
BASE_URL="https://www.dianping.com/"
OUTPUT_DIR = Path("dazhong-qipai-data")
OUTPUT_DIR.mkdir(exist_ok=True)
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
USER_DATA_DIR = r"C:\Users\26601\AppData\Local\Microsoft\Edge\User Data"

ORIGINAL_PROFILE = Path(r"C:\Users\26601\AppData\Local\Microsoft\Edge\User Data\Default")
TEMP_PROFILE = Path(tempfile.gettempdir()) / "edge_playwright_profile"
COUNT=1

# 启动前复制
if TEMP_PROFILE.exists():
    shutil.rmtree(TEMP_PROFILE)
shutil.copytree(ORIGINAL_PROFILE, TEMP_PROFILE)
#页面初始化反爬
async def anti_detect(page):
    await page.add_init_script("""
               Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
               Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
               Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
               Object.defineProperty(navigator, 'permissions', {
                   get: () => ({
                       query: (parameters) => (
                           parameters.name === 'notifications' ?
                               Promise.resolve({ state: Notification.permission }) :
                               Promise.resolve({ state: 'denied' })
                       )
                   })
               });
               // 伪造 WebGL
               const getParameter = WebGLRenderingContext.prototype.getParameter;
               WebGLRenderingContext.prototype.getParameter = function(parameter) {
                   if (parameter === 37445) return 'Intel Open Source Technology Center';
                   if (parameter === 37446) return 'Mesa DRI Intel(R) HD Graphics 620';
                   return getParameter(parameter);
               };
           """)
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
        ran_num=random.randint(1,20)
        print(f"{index}.进入{url}页面，{ran_num}秒等待后开始准备爬取：")
        await page.wait_for_timeout(1000)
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
        if data["img_url"]=="暂无":
            img_list=[]
            img_ele_list=await page.query_selector_all("div.img-wrap.wx-view img")
            for item in img_ele_list:
                temp=await item.get_attribute("src")
                if temp:
                    img_list.append(temp)
            data["img_url"]=img_list

        data["around"] = await extract_text_with_default('span.desc-addr-txt.wx-text')
        data["rank"] = await extract_text_with_default('div.rank-text.wx-view')
        data["avg_score"] = await extract_text_with_default('div.star-score.wx-view')
        data["else_score"] = await extract_text_with_default('span.scoreText.wx-text')
        if data["else_score"] == "暂无":
            data["else_score"] = await extract_text_with_default('div.scoreText.wx-text span')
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
        print(f"{index}.爬取成功，数据已保存至: {file_name}")

    except Exception as e:
        print(f"{index}.爬取过程中出错: {e}")

async def crawl_all():
    async with async_playwright() as p:

        context = await p.chromium.launch_persistent_context(
            USER_DATA_DIR,
            headless=False,
            executable_path=EDGE_PATH,
            viewport={"width": 390, "height": 844},
            user_agent=USER_AGENT,
            is_mobile=True,
            has_touch=True,
            args=[
                "--disable-blink-features=AutomationControlled",  # 去掉 webdriver 标识
                "--disable-infobars",  # 去掉“被自动化控制”的提示
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage"
            ]
        )

        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(BASE_URL)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(1000*120)
        index=1
        crawled_hrefs = set()
        hua_count = 1
        while True:

            href_queue = []
            href_items =await page.query_selector_all("div.card-container")
            print(f"当前检测到数据总数: {len(href_items)}")
            if len(href_items)<COUNT:
                index=len(href_items)
                print(f'未满足从第{COUNT}个数据开始的要求')
            else:
                if index<COUNT:
                    index=COUNT
                for i in range(COUNT,len(href_items)):
                    try:
                        temp = await href_items[i].get_attribute("data-launch-h5-url")
                        href=("https:"+temp).split('?')[0]
                        if not temp or href in crawled_hrefs:
                            continue
                        href_queue.append(href)
                        crawled_hrefs.add(href)
                    except Exception as e:
                        print(f" 解析单个商铺元素{i}失败，原因：{e}")

            if href_queue:
                hua_count=0
                print(f"新增 {len(href_queue)} 条数据，开始爬取...")
                for href in href_queue:
                    retry = 0
                    while retry < 3:
                        detail = None
                        try:
                            if index % 50 == 0:
                                print(f"50周期等待， 当前{index} 条数据，等待三分钟.")
                                await page.wait_for_timeout(1000*180)

                            ran_num=random.randint(10,30)
                            print(f"正常等待， 当前{index} 条数据，等待{ran_num}秒.")
                            await page.wait_for_timeout(1000 * ran_num)
                            detail = await context.new_page()
                            await anti_detect(detail)
                            await detail.goto(href)
                            await detail.wait_for_load_state("networkidle")
                            header_img = await detail.query_selector("img.header-img")
                            vertical_panel = await detail.query_selector("div.app-vertical-panel")

                            if header_img:
                                await detail.wait_for_timeout(3000)
                                await detail.close()
                                raise Exception("检测到正常遮挡，重新加载页面...")
                            if vertical_panel:
                                vertical_panel_flag = await vertical_panel.get_attribute("aria-hidden")
                                if vertical_panel_flag=="true":
                                    await detail.wait_for_timeout(3000)
                                    await detail.close()
                                    raise Exception("检测到下载app遮挡，重新加载页面...")

                            await crawl_detail(detail, href, index)
                            await detail.close()
                            index += 1
                            time.sleep(random.randint(2, 5))
                            break
                        except Exception as e:
                            print(f" 抓取{href}信息失败，重试次数：({retry + 1}/{3})，失败原因：{e}")
                            if detail:
                                await detail.close()
                            time.sleep(5)
                            retry += 1

                    if retry == 3:
                        print(f" 失败次数超过三次，放弃抓取：{index} - {href}")

            else:
                hua_count+=1
                print(f" 第{hua_count}次继续滑动加载......")
                await page.evaluate(f"window.scrollBy(0, {random.randint(100, 300)})")
                await page.wait_for_timeout(3000*random.randint(2,6))

                scroll_height = page.evaluate("document.body.scrollHeight")
                scroll_top = page.evaluate("window.scrollY + window.innerHeight")
                print(f"scroll_height:{scroll_height},scroll_top:{scroll_top}")
                if hua_count>100:
                    print(" 已滑动100次，没有更多数据")
                    break
        await context.close()

if __name__ == '__main__':
    asyncio.run(crawl_all())
    # asyncio.run(login_dazhong())
