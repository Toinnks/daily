import requests
import json


def simulate_flight_search():
    # API 端点
    url = "https://api.airkx.com/flight/getGNFlights"

    # 请求头 (根据观察到的请求头进行设置)
    headers = {
        "authority": "api.airkx.com",
        "accept": "application/json, text/plain, */*",
        "accept-language": "zh-CN,zh;q=0.9,ja;q=0.8",
        "channel": "100001",
        "content-type": "application/json",
        "origin": "https://www.airkx.com",
        "referer": "https://www.airkx.com/searchDomesticAirTickets",
        "sec-ch-ua": '"Not)A;Brand";v="8", "Chromium";v="138", "Microsoft Edge";v="138"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0"
    }

    # 请求负载 (根据观察到的负载进行设置)
    payload = {
        "triptype": 1,  # 1 表示单程
        "scity": "BJS",  # 出发城市代码 (北京)
        "ecity": "CAN",  # 到达城市代码 (广州)
        "sdate": "2025-08-21"  # 出发日期
    }

    try:
        # 发送 POST 请求
        response = requests.post(
            url,
            headers=headers,
            data=json.dumps(payload),
            timeout=10  # 设置超时时间
        )

        # 检查响应状态码
        if response.status_code == 200:
            # 解析 JSON 响应
            data = response.json()
            print("API 请求成功!")
            print(f"响应大小: {len(response.content) / 1024:.2f} KB")

            # 这里可以处理返回的航班数据
            # 例如: 提取航班信息、过滤、排序等

            return data
        else:
            print(f"API 请求失败，状态码: {response.status_code}")
            print(f"响应内容: {response.text}")
            return None

    except requests.exceptions.RequestException as e:
        print(f"请求发生异常: {str(e)}")
        return None


if __name__ == "__main__":
    # 模拟航班查询
    flight_data = simulate_flight_search()

    # 如果需要保存结果到文件
    if flight_data:
        print(flight_data)
        # with open("flight_data.json", "w", encoding="utf-8") as f:
        #     json.dump(flight_data, f, ensure_ascii=False, indent=2)
        # print("航班数据已保存到 flight_data.json")