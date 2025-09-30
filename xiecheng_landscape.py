import requests
import os
from bs4 import BeautifulSoup as BS
import time
import json
import re

# 基本配置
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
}
base_url = "https://you.ctrip.com/sight/"
domain = "https://you.ctrip.com"
# https://you.ctrip.com/sight/hangzhou14/s0-p2.html
# 目标城市（修改这里即可）
place_id = "hangzhou14"
place_name = "杭州"

# 创建保存目录（自动处理路径）
save_dir = os.path.join(os.getcwd(), "jingdian_data_完整版", place_name)
os.makedirs(save_dir, exist_ok=True)


# def get_first_page_jingdian_items():
#     """仅获取第一页的景点项目"""
#     url = f"{base_url}{place_id}.html"
#     print(f"正在抓取第一页: {url}")
#
#     try:
#         response = requests.get(url, headers=headers, timeout=10)
#         response.raise_for_status()
#         soup = BS(response.text, 'html.parser')
#
#         # 获取当前页的景点项目
#         items = soup.find_all("div", class_="sightItemCard_box__2FUEj")
#         if not items:
#             print(f"第一页没有找到景点项目")
#             return []
#
#         print(f"第一页找到 {len(items)} 个景点项目")
#         return items
#
#     except requests.exceptions.RequestException as e:
#         print(f"请求第一页失败: {e}")
#         return []
#     except Exception as e:
#         print(f"解析第一页时出错: {e}")
#         return []

#爬取全部内容
def get_all_jingdian_items():
    """获取所有分页的景点项目（自动检测最后一页）"""
    page = 1
    all_items = []
    while True:
        # 构建分页URL（第一页特殊处理）
        if page == 1:
            url = f"{base_url}{place_id}.html"
        else:
            url = f"{base_url}{place_id}/s0-p{page}.html"
        print(f"正在抓取第 {page} 页: {url}")

        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            soup = BS(response.text, 'html.parser')

            # 获取当前页的景点项目
            items = soup.find_all("div", class_="sightItemCard_box__2FUEj")
            if not items:
                print(f"第 {page} 页没有找到景点项目")
                break

            all_items.extend(items)
            print(f"第 {page} 页找到 {len(items)} 个景点项目")

            # 关键改进：检查下一页按钮是否被禁用（适用于ant-pagination分页控件）
            next_page_btn = soup.find("li", class_="ant-pagination-next")
            if next_page_btn and "ant-pagination-disabled" in next_page_btn.get("class", []):
                print("已到达最后一页（下一页按钮被禁用）")
                break

            page += 1
            time.sleep(1)  # 礼貌性延迟

        except requests.exceptions.RequestException as e:
            print(f"请求第 {page} 页失败: {e}")
            break
        except Exception as e:
            print(f"解析第 {page} 页时出错: {e}")
            break

    return all_items

# 处理并保存数据
count = 1
for item in get_all_jingdian_items():

    try:
        # 1. 定位价格区域（模糊匹配class）
        price_div = item.find("div", class_=lambda x: x and "priceView_real-price-view" in x)

        # 2. 提取价格文本
        price = "无价格信息"  # 默认值
        if price_div:
            price_text = price_div.get_text(strip=True)  # 例如: "Y 300" 或 "免费"

            # 3. 正则提取数字（处理"Y 300"或"300"等格式）
            price_match = re.search(r"(?:Y\s*)?(\d+)", price_text)
            if price_match:
                price = price_match.group(1)  # 提取数字部分
            elif "免费" in price_text:
                price = "免费"
    except Exception as e:
        print(f"提取价格出错: {e}")
        jingdian_data["price"] = "价格解析失败"  # 异常时设置默认值

    try:
        # 获取基本信息
        link = item.find("a")
        if not link or 'href' not in link.attrs:
            continue

        name = link.get_text().strip().replace(" ", "").replace("\n", "")
        href = link['href']

        # 检查 href 是否已包含域名，如果不包含则加上域名
        if not href.startswith("http"):
            detail_url = domain + href  # 拼接域名和链接
        else:
            detail_url = href  # 如果 href 已经是完整的 URL，就直接使用

        # 获取详情页
        res = requests.get(detail_url, headers=headers)
        soupi = BS(res.text, "html.parser")

        # 提取介绍文本
        introduce = [p.get_text().strip() for p in soupi.select("div.LimitHeightText p") if p.get_text().strip()]

        # 提取图片（改进版）
        img_links = []
        for img in soupi.find_all("img", src=re.compile(r'\.(jpg|png|jpeg)')):
            if img.get('src') and img['src'].startswith('http'):
                img_links.append(img['src'])

        # 提取地址
        address = soupi.find("p", class_="baseInfoText").get_text().strip() if soupi.find("p",
                                                                                 class_="baseInfoText") else "无"

        #获取评分
        score = soupi.find("p", class_="commentScoreNum").get_text().strip()
        # 提取联系方式
        telephone = soupi.find("span", class_="phoneItemNum").get_text().strip() if soupi.find("span",
                                                                                 class_="phoneItemNum") else "无"
        # 开放时间提取（精准版）
        opening_time = "无"  # 默认值

        # 1. 先定位"开放时间"标题
        time_title = soupi.find(lambda tag: tag.name == "div" and
                                            "moduleTitle" in tag.get("class", []) and
                                            "开放时间" in tag.get_text())

        if time_title:
            # 2. 找到相邻的moduleContent
            time_div = time_title.find_next_sibling("div", class_="moduleContent")

            if time_div:
                # 3. 高级文本清理
                raw_text = time_div.get_text().strip()

                # 清理步骤：
                # (1) 移除所有特殊符号（保留中文、数字、时间相关符号）
                cleaned = re.sub(r"[^\d\u4e00-\u9fa5:;/\-～～～]", "", raw_text)
                # (2) 合并连续空格
                cleaned = re.sub(r"\s+", " ", cleaned)
                # (3) 规范化分隔符
                cleaned = re.sub(r"[:;]\s*", lambda m: m.group(0).strip() + " ", cleaned)
                # (4) 处理日期格式（如将4/@1转为4/1）
                cleaned = re.sub(r"(\d+)/@(\d+)", r"\1/\2", cleaned)

                opening_time = cleaned.strip()

        # 优待政策
        policy = "无"  # 默认值

        # 1. 定位"政策"部分的moduleContent
        policy_title = soupi.find(lambda tag: tag.name == "div" and
                                              "moduleTitle" in tag.get("class", []) and
                                              "政策" in tag.get_text())

        if policy_title:
            # 2. 找到相邻的moduleContent
            policy_div = policy_title.find_next_sibling("div", class_="moduleContent")

            if policy_div:
                # 3. 提取所有的moduleContentRow（假设每个moduleContentRow包含一项政策）
                policy_rows = policy_div.find_all("div", class_="moduleContentRow")

                policies = []
                for row in policy_rows:
                    # 提取每行的文本
                    row_text = row.get_text().strip()
                    # 高级文本清理（如果有需要的话，可以添加额外的清理）
                    cleaned_row_text = re.sub(r"[^\d\u4e00-\u9fa5:;/\-～～～]", "", row_text)
                    policies.append(cleaned_row_text)

                # 如果有政策信息，合并所有政策，每条政策后换行
                if policies:
                    policy = "\n".join(policies)

        # 打印结果或返回
        print(policy)

        # 服务措施
        # 服务措施信息提取
        service_measures = []

        # 1. 找到所有包含<b>标签的moduleContentRow
        service_rows = [row for row in soupi.find_all("div", class_="moduleContentRow") if row.find("b")]

        for row in service_rows:
            # 2. 提取<b>标签内容作为标题
            title = row.find("b")
            title_text = title.get_text().strip()

            # 3. 提取剩余文本内容
            content = []
            for item in row.contents:
                if item == title:
                    continue  # 跳过标题标签本身
                if isinstance(item, str):
                    text = item.strip()
                    if text:  # 只添加非空文本
                        content.append(text)

            # 4. 组合内容文本
            content_text = " ".join(content)
            content_text = re.sub(r"\s+", " ", content_text).strip()  # 清理空格

            # 5. 组合结果
            if content_text:
                service_measures.append(f"{title_text}: {content_text}")

        # 结果处理
        final_result = "\n".join(service_measures) if service_measures else "无服务信息"
        print(final_result)

        # 构建数据
        jingdian_data = {
            "id": count,
            "name": name,
            "price": price,
            "score": score,
            "introduce": introduce,
            "img": img_links,
            "city": place_name,
            "source_url": detail_url,
            "address": address,
            "opentime": opening_time,
            "telephone": telephone,
            "policy": policy,
            "service_measures": service_measures,

        }

        # 保存为单独文件
        safe_name = re.sub(r'[\\/*?:"<>|]', '', name)  # 清理文件名特殊字符
        file_path = os.path.join(save_dir, f"{count}_{safe_name}.json")
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(jingdian_data, f, ensure_ascii=False, indent=2)

        print(f"已保存: {name} (ID: {count})")
        count += 1
        time.sleep(1)

    except Exception as e:
        print(f"处理出错: {e}")
        continue

print(f"全部完成！共爬取 {count - 1} 条数据，保存在: {save_dir}")
