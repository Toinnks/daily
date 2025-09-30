import random
from playwright.async_api import async_playwright
import asyncio

HEADLESS_MODE = False  # 是否不显示浏览器，登录时默认显示
COUNT = "17518895890"
PW = "Shi.20030524"

login_url = "https://user.qunar.com/mobile/login.jsp?goback=1&loginType=normal&ret="
login_file = "air_series/qunar_login_state.json"  # 保存登录数据的文件


async def anti_detect(page):
    await page.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh'] });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
    """)


async def button_drag(button, offset_x=500):
    box = await button.bounding_box()
    if not box:
        raise ValueError("按钮元素未找到或不可见")

    start_x = box["x"] + box["width"] / 2
    start_y = box["y"] + box["height"] / 2
    page = button.page

    await page.mouse.move(start_x, start_y)
    await page.mouse.down()

    current_x = start_x
    steps = 30
    for _ in range(steps):
        move_x = current_x + offset_x / steps + random.uniform(-1, 1)
        await page.mouse.move(move_x, start_y + random.uniform(-0.5, 0.5))
        current_x = move_x

    await page.mouse.up()


async def login():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS_MODE)
        context = await browser.new_context()
        page = await context.new_page()

        try:
            await anti_detect(page)  # 添加反检测脚本

            await page.goto(login_url, wait_until="domcontentloaded")

            # 使用更可靠的选择器
            username_input = page.locator("input#username.form-control")
            password_input = page.locator("input#password.form-control")

            await username_input.type(COUNT,delay=100)
            await password_input.type(PW, delay=100)

            await page.locator("input#checkbox").click()
            await page.wait_for_timeout(1000)
            await page.locator("div.jumpButton").click()

            # 等待滑块元素出现
            move_button = page.locator('xpath=//*[@id="app"]/div/div[2]/div/div[7]/div/div/div[3]/div[3]')
            await move_button.wait_for(state="visible")

            await button_drag(move_button)

            # 等待可能的页面跳转
            await page.wait_for_url(lambda url: url != login_url, timeout=5000)

            # 保存登录状态
            await context.storage_state(path=login_file)
            print(f"登录信息已保存到{login_file}")

        except Exception as e:
            print(f"登录过程中出现错误: {str(e)}")
            # 可以在这里添加截图功能以便调试
            await page.screenshot(path="login_error.png")

        finally:
            # 确保浏览器总是会被关闭
            await browser.close()


async def main():
    try:
        await login()
    except asyncio.CancelledError:
        print("任务被取消")
    except Exception as e:
        print(f"程序运行出错: {str(e)}")


if __name__ == '__main__':
    asyncio.run(main())