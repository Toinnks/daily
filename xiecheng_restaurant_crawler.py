import asyncio
import json
import re
from pathlib import Path
from playwright.async_api import async_playwright
#杭州市餐馆上次运行到1420，p95
#临平区餐馆上次运行到883，p60
# 配置
INDEX=883
page_num=60
NUM_IMAGES = 5      #保存图片数量
HEADLESS_MODE = False
BASE_URL = "https://you.ctrip.com"
OUTPUT_DIR = Path("xiecheng-restaurant-data")
OUTPUT_DIR.mkdir(exist_ok=True)

MAX_CONCURRENCY = 2
MAX_PAGE_LIFETIME = 120  # seconds

async def safe_text(locator, default="暂无", timeout=3000):
    try:
        return (await locator.text_content(timeout=timeout)) or default
    except:
        return default

async def scrape_detail(context, href, index, semaphore):
    async with semaphore:
        page = await context.new_page()
        url = BASE_URL + href

        page_closed = asyncio.Event()  # ⬅ 用于通知 watchdog 页面已关闭

        async def watchdog():
            try:
                await asyncio.wait_for(page_closed.wait(), timeout=MAX_PAGE_LIFETIME)
            except asyncio.TimeoutError:
                if not page.is_closed():
                    print(f"页面超时未关闭 > {MAX_PAGE_LIFETIME}s，强制关闭: {url}")
                    await page.close()

        wd_task = asyncio.create_task(watchdog())  # 启动 watchdog

        try:
            for attempt in range(3):
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    await page.wait_for_timeout(500)
                    break
                except Exception as e:
                    print(f" 第 {attempt+1} 次尝试失败: {url}，原因: {e}")
                    if attempt == 2:
                        raise
                    await asyncio.sleep(2)

            await page.wait_for_timeout(2000)

            name_element = await safe_text(page.locator('xpath=//*[@id="content"]/div[2]/div[2]/div/div/h1'))
            name = re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', name_element).strip()
            avg_score = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[1]/div[1]/ul/li[1]/span/b'))
            food = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[1]/div[3]/div[1]/div[2]/p'))
            food_safe = food.replace(" ", "").replace("\n", "")
            avg_price = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[2]/div[1]/ul/li[1]/span[2]/em'))
            series_elements = await page.locator('xpath=//*[@id="content"]/div[3]/div/div[2]/div[1]/ul/li[2]/span[2]/dd/a').all_text_contents()
            series = [s.strip() for s in series_elements] if series_elements else []

            phone = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[2]/div[1]/ul/li[3]/span[2]'))
            address = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[2]/div[1]/ul/li[4]/span[2]'))
            open_hours = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[2]/div[1]/ul/li[5]/span[2]'))

            kouwei_score = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[1]/div[3]/div[2]/div[2]/dl/dd[1]/span[3]'), default="0")
            environment_score = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[1]/div[3]/div[2]/div[2]/dl/dd[2]/span[3]'), default="0")
            server_score = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[1]/div[3]/div[2]/div[2]/dl/dd[3]/span[3]'), default="0")

            desc = await safe_text(page.locator('xpath=//*[@id="content"]/div[3]/div/div[1]/div[3]/div[1]/div[1]'))
            desc_safe = desc.replace(" ", "").replace("\n", "").replace("support@ctrip.com", "")

            img_links = []

            herf = await page.locator('xpath=//*[@id="detailCarousel"]/div/div[1]/a').get_attribute("href")
            if herf:
                img_page = await context.new_page()
                await img_page.goto(f"{BASE_URL}{herf}", wait_until="domcontentloaded", timeout=20000)
                await img_page.wait_for_load_state("networkidle")
                await page.wait_for_timeout(1000)
                li_list = img_page.locator('xpath=/html/body/div[1]/div[1]/div[3]/div[3]/ul/li')
                li_count = await li_list.count()
                max_count = min(NUM_IMAGES, li_count)
                for i in range(max_count):
                    img = li_list.nth(i).locator('img')
                    src = await img.get_attribute('src')
                    if src:
                        img_links.append(src)
                await img_page.close()

            result = {
                "restaurant_name": name or "暂无",
                "food": food_safe,
                "avg_price": avg_price,
                "food_series": series,
                "open_hours": open_hours,
                "phone": phone,
                "address": address,
                "desc": desc_safe,
                "avg_score": avg_score,
                "kouwei_score": kouwei_score or "0",
                "environment_score": environment_score or "0",
                "server_score": server_score or "0",
                "url": url,
                "img_list": img_links
            }

            safe_name = re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', name)[:50]
            file_name = OUTPUT_DIR / f"{index}_{safe_name}.json"
            file_name.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f" 已保存: {file_name}")

        except Exception as e:
            print(f" 最终抓取失败: {url}，原因：{e}")
        finally:
            if not page.is_closed():
                await page.close()
            page_closed.set()  # ⬅ 通知 watchdog 页面已关闭
            await wd_task  # ⬅ 等待 watchdog 结束，确保释放


async def crawl_all():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS_MODE)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

        url = f"{BASE_URL}/restaurantlist/hangzhou14/s0-r697211-p{page_num}.html"
        await page.goto(url)

        index = INDEX
        while True:
            await page.wait_for_selector('div.list_wide_mod2')

            links = await page.locator('div.list_wide_mod2 div.list_mod2 div.leftimg a[target="_blank"]').all()
            hrefs = []
            for link in links:
                href = await link.get_attribute("href")
                if href:
                    hrefs.append(href)

            print(f"本页共 {len(hrefs)} 条...")

            tasks = []
            for href in hrefs:
                tasks.append(scrape_detail(context, href, index, semaphore))
                index += 1

            await asyncio.gather(*tasks)

            next_button = page.locator('a.nextpage')
            if await next_button.count() == 0:
                print("  没有找到下一页按钮")
                break

            disabled = await next_button.get_attribute('class')
            if 'disabled' in disabled:
                print("  下一页已禁用，结束")
                break

            next_href = await next_button.get_attribute('href')
            if not next_href:
                print("  没有下一页链接")
                break

            next_url = BASE_URL + next_href
            print(f"➡ 翻页到: {next_url}")
            await page.goto(next_url)

        await browser.close()

if __name__ == '__main__':
    asyncio.run(crawl_all())
