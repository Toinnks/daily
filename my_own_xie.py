from playwright.async_api import async_playwright
import asyncio
BASE_URL="https://you.ctrip.com"
USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
HEAD=False
BING_FA=2

async def chuli_restaurant():
    pass


#获取当前页面下的所有餐馆href
async def get_all_restaurant():
    async with async_playwright() as p:
        #打开浏览器，设置无头模式
        browser= await p.chromium.launch(headless=HEAD)
        context= await browser.new_context(
            user_agent=USER_AGENT
        )
        page= await context.new_page()
        #page反爬初始化
        await page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });.
        """)

        url = "https://www.bilibili.com/"
        await page.goto(url)
        await page.wait_for_timeout(10000)
        url = "https://passport.meituan.com/account/unitivelogin"
        await page.goto(url)
        await page.wait_for_timeout(10000)
        #不断找href，没有的话就翻页







if __name__ == '__main__':
    asyncio.run(get_all_restaurant())