import os
import time
import json
import random
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse

# 全局配置变量
GLOBAL_CONFIG = {
    'request_interval': 3,  # 请求间隔时间(秒)
    'swipe_speed': 2,  # 模拟下滑速度(秒)
    'output_dir': 'qunar_hotels',  # 输出目录
    'max_retry': 3,  # 最大重试次数
    'headers': {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0',
        'Referer': 'https://touch.qunar.com/',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'same-origin',
        'Upgrade-Insecure-Requests': '1',
        'DNT': '1',
        'Cache-Control': 'max-age=0'
    },
    'cookies': {
        '_qt': 'v1%7CVTJGc2RHVmtYMStTd29qU2JVSFprbnk3c05hNmVXeG9mckR6elVYOFlwZ1VNMHl3MXFiQnFnY25wRmptT2RScXlWb0p0MS81VG1WRTY2K21jc0RnZzc3ZVJZbUlORkVla3hTNkxBU2dodWl2RHFKdERhcm90QzhPMlV3UUkvSXgydjE2WUw5OUJCazRJNS9mdzl1NTltWVYyKzBEMzBsbWZLYllmZVZFOWNlN29TOHpQd3cxUVlod3dEY0RSWWVsTUh0K0E2L3JNNm5wTGwzaFN3YlA3M1BLb0p4cThscFhzclhlQVNNbUJqUT0%3D%7C1753065516413%7CVTJGc2RHVmtYMTlhbk8zYm40Q3E2bFQxSjBsSXVaU1FicUQzSmIzMitlS0JjMnV1YmFDMk9NdEVkOVNpVDZJV3RrcFpNQnI5UlNpVE42UVVpZXc5emc9PQ%3D%3D%7CVTJGc2RHVmtYMStwUFhHUmxCQ1VWK1lxWTRNem5kRUdVa0FHUkNmMlRUTkNBQlpGc0JCODN1eGtQMmhlNGdPaENFSDlTNmVmV252Qnczbzh3RHRSa3JHcUp0MEZiclVTdGhSUmtUTUM0OHhQRm9QTHMxV2J6d1ZuRW8zV2t0a2lnUTFSZmFuODd6L1hMWDEyYmp0TXZHOHQyTHF2R21UUFZuV1krQTNGQWRlL1NoaTVoOTVDeUtSQlhvbjdqWk1OaXJUOGIxY3g5V3hxRU9oNFRjV1RJZ0FSMytnTURjMCtuR3JiSTU1UCtsUm8yeTd1bnlpcWNuOG54OTIzczBQOVJ4NkhXNm5SYnZ2SFNaRVF0djlWUVQreEJ1VWhic0pSLzJPTEJiVDRPQVNVOHBMNHJXRXFGNnFCSDZsa1dyeU55QlE4emJ6dDZaSFg1WEF3K1ptNkd3bVBZbDBZeUdUUzdkVHJoNitIWGpoeFBQNjkwa1RoU3Z0Sy90aDBLQ1g3YVV5YjBIZkt1Wkg4anZBNVFiY1lFOTFIa0l0TjhtcEFCMzFTWG0vL3lhNEhKenp2SDZmNEVuVWJzelNnYVNoT1MyYzIvbmRTYXhVT3FXSG13TDZFVnRwWkZyKzM0VE1HcDJyc0tyNHNYelJTeTFuc29tT3VCQTRpV1hQbHdOSWpKNGV6Mkd4bkdKMGo5SWVTMjc0clpIRkwzZENiYzJZeno3NVZHREFVSE5Cb210NmxiZ2VyaWRnOUc3N2NyUTNiTXhldlBUM2dZaGZRT1J5dWdmZGpURytFQnRwcTNDb3lVMHRlYlBrSFNnbG0raFZpK0JCanlIRUVCVnRTa1JNWEpvQ3poU3ZRTDcrQUxXWm9XRG5rNkZ5Z2h4L3FCVC9kVkhJMFpiUTFoZmc9',
        '_i': 'RBTje9nMCkmQuebwWTG0kXq0-mEx',
        '_q': 'U.jelrfox7205',
        '_s': 's_SGCLQSECJGCLGQRI4BUST7UO5I',
        '_t': '29456721',
        '_v': '-ExhHr8GiTC-k2mXjw_fVzMbe4z1XZGG8gz_9kl4rYgsg_a0H_UTaZYku0EKMxKC0HCX47zraVl0KRDWJGR9ORUiiKura0RU6U0JTzqrreLn8G0-PScP2AqOlOM9stKRxMGmsKfPCDx79G1wCszQlO0d7pqHtIxShlAIW3xS1HSh',
        '_vi': 'f-cBRIQIPPX-loeGBA1ZwymOf1E_VTKAHZ7EA9gBjFRykLm5RIpzH0iJv9VLJITaqIMBO8WkzwaWycEYj3kN1CsS7sOniSqIYJx9qMc0O9azBv6wSvWPHkGM_y1HiF1y28KNTyRhZIBTKDPtxxeW201sy6M5EwTOBWB7LrMrYcos',
        'activityClose': '1',
        'ariaDefaultTheme': 'null',
        'cs_june': '2529afb1a692bd9fc5eba087d6a16b38b78a560296878cfaa8290cb6e4b0ea3787bf9805035d3e1ed56ffadcc018885c4ec060cdbd491f4db535939be65a4b3eb17c80df7eee7c02a9c1a6a5b97c1179933292a907c6514684b0684619449b285a737ae180251ef5be23400b098dd8ca',
        'csrfToken': 'TYdTTZPhZqIsianDJdbh3p25NNgsPEs7',
        'ctf_june': '1683616182042##iK3wWK2%2BaUPwawPwastNWSDnVK3%3DERX%2BEPiGE2DAES3%2BaRvOERXNX%3DXwXsa%3DiK3siK3saKgAasvOWKP8WK3AahPwaUvt',
        'ctt_june': '1683616182042##iK3wWsX%3DWhPwawPwasvOXKjnVK2nWKa%2BEDDnaSg%3DWRvsXKDAa%3DDmWStAWsfhiK3siK3saKgAasvOaRgNWsvAauPwaUvt',
        'fid': 'a4ed839f-ac69-4bcb-be9f-f629e890c776',
        'HN1': 'v10da5681bed7ff93ecf485fcc87e8e1d8',
        'HN2': 'qkgquzrgcgqrk',
        'QN1': '0000f20005a471839050c9b5',
        'QN205': 's%3Dbing',
        'QN243': '3',
        'QN267': '01477362604b69fb5cb',
        'QN269': '9F3E527265D011F0987572ECFC833EBD',
        'QN271': '7de95936-650d-4857-93c1-fb25dc89fde0',
        'QN271AC': 'register_pc',
        'QN271RC': '73972e4493d653c4ad6ab20f65f67a91',
        'QN271SL': '73972e4493d653c4ad6ab20f65f67a91',
        'QN277': 's%3Dbing',
        'QN300': 's%3Dbing',
        'QN42': '%E5%8E%BB%E5%93%AA%E5%84%BF%E7%94%A8%E6%88%B7',
        'QN48': '000101002f1071a0db5876e8',
        'QN601': '8973535beeaf49c2f00e7bcf10c9d045',
        'QN99': '3014',
        'quinn': 'e85c2e6ade6019d15e63ff61f4679dde1e96ed4ed87d9bcbca462119351d4ad9e4a2a0d24816d404fce30ff41108eba7',
        'qunar-assist': '{%22version%22:%2220211215173359.925%22%2C%22show%22:false%2C%22audio%22:false%2C%22speed%22:%22middle%22%2C%22zomm%22:1%2C%22cursor%22:false%2C%22pointer%22:false%2C%22bigtext%22:false%2C%22overead%22:false%2C%22readscreen%22:false%2C%22theme%22:%22default%22}',
        'QunarGlobal': '10.71.97.255_-6e76fc24_198053db248_-ed4|1753060757909'
    }
}


class QunarHotelSpider:
    def __init__(self, base_url):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update(GLOBAL_CONFIG['headers'])
        self.session.cookies.update(GLOBAL_CONFIG['cookies'])
        self.hotel_count = 100
        self.current_page = 1
        self.price_map = {}  # 存储酒店URL和价格的映射

        # 创建输出目录
        if not os.path.exists(GLOBAL_CONFIG['output_dir']):
            os.makedirs(GLOBAL_CONFIG['output_dir'])


    def get_page(self, url):

        try:
            # 修正URL格式问题
            if url.startswith('https:/') and not url.startswith('https://'):
                url = url.replace('https:/', 'https://')

            # 添加随机延迟，避免请求过于频繁
            time.sleep(random.uniform(0.5, 1.5))

            headers = GLOBAL_CONFIG['headers'].copy()
            response = self.session.get(url, headers=headers, timeout=15)
            response.raise_for_status()

            # 检查是否被重定向到验证页面
            if "verify" in response.url or "security" in response.url:
                print(f"被重定向到验证页面: {response.url}")
                return None

            return response.text
        except requests.RequestException as e:
            print(f"请求页面失败: {e}")
            return None

    def parse_hotel_list(self, html):
        """解析酒店列表页面"""
        soup = BeautifulSoup(html, 'html.parser')
        hotel_links = soup.find_all('a', class_='mh-list-seo-a')

        # 提取价格信息
        price_items = soup.find_all('span', class_='price')
        prices = [price.get_text(strip=True) for price in price_items]

        # 构建酒店URL和价格的映射
        hotel_data = []
        for idx, link in enumerate(hotel_links):
            if 'href' in link.attrs:
                hotel_url = urljoin(self.base_url, link['href'])
                price = prices[idx] if idx < len(prices) else "N/A"
                hotel_data.append({
                    'url': hotel_url,
                    'price': price
                })
                # 存储价格映射
                self.price_map[hotel_url] = price

        return hotel_data

    def parse_hotel_detail(self, html, hotel_url):
        """解析酒店详情页面"""
        soup = BeautifulSoup(html, 'html.parser')
        hotel_data = {
            'url': hotel_url,
            'hotel_price': self.price_map.get(hotel_url, "N/A")  # 添加价格信息
        }

        # 1. 解析酒店名称和等级
        name_tag = soup.find('div', class_='hotel-name-left')
        if name_tag:
            # 提取等级信息
            dangci = name_tag.find('span', class_='dangci')
            if dangci:
                hotel_data['dangci'] = dangci.get_text(strip=True)
                dangci.decompose()  # 移除等级标签，保留纯名称

            # 获取纯酒店名称
            hotel_name = name_tag.get_text(strip=True)
            hotel_data['hotel_name'] = hotel_name
        else:
            print(f"未找到酒店名称标签: {hotel_url}")
            return None

        # 2. 解析图片列表
        img_wrap = soup.find('div', class_='multiImageWrap')
        if img_wrap:
            hotel_data['img_list'] = []
            for img in img_wrap.find_all('img'):
                if 'src' in img.attrs:
                    hotel_data['img_list'].append(img['src'])
        else:
            hotel_data['img_list'] = []
            print(f"未找到图片列表: {hotel_url}")

        # 3. 解析装修和服务设施
        decoration = soup.find('p', class_='decoration')
        if decoration:
            # 装修年份
            year_span = decoration.find('span')
            decoration_text = year_span.get_text(strip=True) if year_span else ""

            # 服务设施
            services = []
            for service in decoration.find_all('span', class_='service-display'):
                if service.i:  # 如果有图标，移除图标文本
                    service.i.decompose()
                services.append(service.get_text(strip=True))

            if services:
                decoration_text += "," + ",".join(services)

            hotel_data['decoration'] = decoration_text
        else:
            hotel_data['decoration'] = ""
            print(f"未找到装修信息: {hotel_url}")

        # 4. 解析评分
        score = soup.find('span', class_='num')
        hotel_data['score'] = score.get_text(strip=True) if score else ""

        # 5. 解析地址
        address = soup.find('p', class_='sub-desc')
        hotel_data['address'] = address.get_text(strip=True) if address else ""

        # # 6. 解析交通信息
        # map_car = soup.find('div', class_='map-car-right')
        # print(map_car)
        # hotel_data['map_car_info'] = map_car.get_text(strip=True) if map_car else ""
        #
        # # 7. 解析房间列表
        # hotel_data['room_list'] = []
        # room_items = soup.find_all('li', class_='prod-item')
        #
        # for i, room in enumerate(room_items, 1):
        #     room_data = {}
        #     room_key = f"room{i}"
        #
        #     # 房间图片
        #     img_box = room.find('div', class_='img-box')
        #     room_data['room_img'] = img_box.find('img')['src'] if img_box and img_box.find('img') else ""
        #
        #     # 房间名称
        #     room_title = room.find('p', class_='vendor-romm-title')
        #     room_data['room_name'] = room_title.find('span').get_text(strip=True) if room_title and room_title.find(
        #         'span') else ""
        #
        #     # 房间信息（面积、床型等）
        #     room_info = room.find('p', class_='room-price-info')
        #     if room_info:
        #         info_spans = room_info.find_all('span', class_='room-rt-info')
        #         room_data['room_info'] = [span.get_text(strip=True) for span in info_spans]
        #     else:
        #         room_data['room_info'] = []
        #
        #     # 房间价格
        #     price_tag = room.find('p', class_='price')
        #     if price_tag:
        #         # 移除¥符号并清理空白
        #         price_text = price_tag.get_text(strip=True).replace('¥', '').strip()
        #         room_data['room_price'] = price_text
        #     else:
        #         room_data['room_price'] = ""
        #
        #     # 房间规则
        #     rule_tag = room.find('p', class_='basic-list')
        #     if rule_tag and rule_tag.find('span'):
        #         room_data['room_rule'] = rule_tag.find('span').get_text(strip=True)
        #     else:
        #         room_data['room_rule'] = ""
        #
        #     # 将房间数据添加到列表中
        #     hotel_data['room_list'].append(room_data)

        return hotel_data

    def save_hotel_data(self, hotel_data):
        """保存酒店数据到JSON文件"""
        if not hotel_data or 'hotel_name' not in hotel_data:
            print("酒店数据不完整，跳过保存")
            return

        self.hotel_count += 1
        filename = f"{self.hotel_count}_{hotel_data['hotel_name']}.json"

        # 清理文件名中的非法字符
        filename = "".join(c for c in filename if c.isalnum() or c in (' ', '_', '-', '.')).rstrip()
        filepath = os.path.join(GLOBAL_CONFIG['output_dir'], filename)

        # 如果文件已存在，则先加载原有数据再更新
        existing_data = {}
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
            except Exception as e:
                print(f"加载现有文件失败: {e}")

        # 合并新旧数据
        merged_data = {**existing_data, **hotel_data}

        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(merged_data, f, ensure_ascii=False, indent=2)
            print(f"已保存: {filepath}")
        except IOError as e:
            print(f"保存文件失败: {e}")

    def simulate_scroll(self):
        """模拟页面下滑"""
        print(f"模拟下滑页面，等待 {GLOBAL_CONFIG['swipe_speed']} 秒...")
        time.sleep(GLOBAL_CONFIG['swipe_speed'])

    def _update_page_url(self, url, page_num):
        """更新URL中的页码参数"""
        parsed = urlparse(url)
        query_dict = parse_qs(parsed.query)
        query_dict['page'] = [str(page_num)]
        new_query = urlencode(query_dict, doseq=True)
        return urlunparse(parsed._replace(query=new_query))

    def crawl(self):
        """主爬取方法"""

        current_url = self.base_url
        while True:
            # 获取酒店列表页
            print(f"\n正在处理第 {self.current_page} 页: {current_url}")
            html = self.get_page(current_url)
            if not html:
                print("获取列表页失败，可能已到达最后一页或遇到反爬")
                break

            # 解析酒店链接和价格
            hotel_data_list = self.parse_hotel_list(html)
            if not hotel_data_list:
                print("未找到酒店链接，可能已到达最后一页")
                break

            # 逐个处理酒店详情页
            for hotel_data in hotel_data_list:
                hotel_url = hotel_data['url']
                print(f"\n正在处理酒店 {self.hotel_count + 1}: {hotel_url}")

                retry = 0
                while retry < GLOBAL_CONFIG['max_retry']:
                    # 获取酒店详情页
                    hotel_html = self.get_page(hotel_url)
                    if not hotel_html:
                        retry += 1
                        print(f"获取详情页失败，重试 {retry}/{GLOBAL_CONFIG['max_retry']}")
                        time.sleep(5)
                        continue

                    # 解析酒店详情
                    hotel_detail_data = self.parse_hotel_detail(hotel_html, hotel_url)
                    if not hotel_detail_data or 'hotel_name' not in hotel_detail_data:
                        retry += 1
                        print(f"解析酒店详情失败，重试 {retry}/{GLOBAL_CONFIG['max_retry']}")
                        time.sleep(5)
                        continue

                    # 保存数据
                    self.save_hotel_data(hotel_detail_data)
                    break

                if retry >= GLOBAL_CONFIG['max_retry']:
                    print(f"达到最大重试次数，跳过当前酒店: {hotel_url}")
                    # 记录失败信息
                    fail_info = {
                        'hotel_url': hotel_url,
                        'error': 'max retry reached',
                        'timestamp': time.strftime("%Y-%m-%d %H:%M:%S")
                    }
                    with open(os.path.join(GLOBAL_CONFIG['output_dir'], 'failed_hotels.json'), 'a',
                              encoding='utf-8') as f:
                        f.write(json.dumps(fail_info, ensure_ascii=False) + '\n')

                # 间隔等待
                time.sleep(GLOBAL_CONFIG['request_interval'])

            # 模拟下滑加载下一页
            self.simulate_scroll()
            self.current_page += 1

            # 更新URL以获取下一页
            current_url = self._update_page_url(current_url, self.current_page)



if __name__ == '__main__':
    # 目标URL
    target_url = "https://touch.qunar.com/hotelcn/hangzhou/?city=%E6%9D%AD%E5%B7%9E&cityUrl=hangzhou&checkInDate=2025-07-21&checkOutDate=2025-07-22&sort=12"

    # 创建爬虫并运行
    spider = QunarHotelSpider(target_url)
    try:
        spider.crawl()
    except KeyboardInterrupt:
        print("\n用户中断，停止爬取")
    except Exception as e:
        print(f"爬取过程中发生错误: {e}")
    finally:
        print(f"爬取完成，共爬取 {spider.hotel_count} 个酒店")