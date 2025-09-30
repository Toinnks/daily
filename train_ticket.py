# services/train_ticket.py

import requests
from utils.station_loader import load_station_codes

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/80.0.3987.116 Safari/537.36"
    )
}

station_name, name_station = load_station_codes()

def query_train(from_station: str, to_station: str, start_date: str):
    """
    查询车票信息，返回字典列表，方便接口调用
    :param from_station: 出发站，如 '杭州'
    :param to_station: 目的站，如 '温州'
    :param start_date: 日期，支持 '2025-7-29' 或 '2025-07-29'
    :return: list of dict，包含车次信息和票价
    """
    # 校验站点代码是否存在
    if from_station not in station_name:
        raise ValueError(f"未知出发站: {from_station}")
    if to_station not in station_name:
        raise ValueError(f"未知目的站: {to_station}")

    # 日期格式处理：补全0，比如 '2025-7-29' -> '2025-07-29'
    y, m, d = start_date.split('-')
    start_date_fmt = f"{y}-{int(m):02d}-{int(d):02d}"

    url = (
        "https://i.meituan.com/uts/train/train/querytripnew?fromPC=1"
        "&train_source=meituanpc@wap&uuid=a2bab8b38b364d7f8d7a.1590661315.1.0.0"
        f"&from_station_telecode={station_name[from_station]}"
        f"&to_station_telecode={station_name[to_station]}"
        f"&yupiaoThreshold=0&start_date={start_date_fmt}&isStudentBuying=false"
    )

    response = requests.get(url, headers=headers)
    data = response.json()

    if 'data' not in data or 'trains' not in data['data']:
        raise ValueError("未能获取有效车次数据，可能请求被限制或参数错误")

    trains = data['data']['trains']

    results = []
    for train in trains:
        train_info = {
            "train_no": train["full_train_code"],
            "start_time": train["start_time"],
            "arrive_time": train["arrive_time"],
            "duration": train["run_time"],
            "from_station": train["from_station_name"],
            "to_station": train["to_station_name"],
            "seats": []
        }

        for seat in train.get("seats", []):
            seat_info = {
                "seat_type": seat.get("seat_type_name"),
                "price": seat.get("seat_min_price"),
                "ticket_num": seat.get("seat_yupiao"),
            }
            train_info["seats"].append(seat_info)

        results.append(train_info)

    return results
