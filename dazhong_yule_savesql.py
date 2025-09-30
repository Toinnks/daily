import os
import json
import re
from sqlalchemy import create_engine, text

# 数据库配置
engine = create_engine(
    'mysql+pymysql://root:mqkjyxgsmm3%40@10.0.4.28:3307/media_crawler?charset=utf8mb4',
    pool_size=1,
    max_overflow=2,
    pool_recycle=3600
)

# JSON文件夹路径
json_folder = 'dazhong-wangba-data'  # 替换为你的目录路径


def extract_price(price_str):
    """从价格字符串中提取数字"""
    if not price_str or price_str == "暂无":
        return "暂无"

    # 使用正则表达式提取数字
    match = re.search(r'(\d+)', price_str)
    if not match:
        return "暂无"

    price_num = int(match.group(1))
    return "暂无" if price_num > 100 else str(price_num)


def count_none_values(data):
    """统计字段中'暂无'出现的次数"""
    none_count = 0
    fields_to_check = [
        'avg_price', 'else_score', 'avg_score','open_hours',
        'comment_count', 'rank', 'around'
    ]

    for field in fields_to_check:
        if data.get(field, "") == "暂无":
            none_count += 1

    return none_count


# 获取数据库中已存在的名称集合
def get_existing_names(conn):
    result = conn.execute(text("SELECT name FROM tbl_yule_centers_info"))
    return {row[0] for row in result}


# 主处理函数
def process_files():
    with engine.begin() as conn:
        existing_names = get_existing_names(conn)

        for filename in os.listdir(json_folder):
            if not filename.endswith('.json'):
                continue

            filepath = os.path.join(json_folder, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except Exception as e:
                print(f'解析失败: {filename}, 错误: {e}')
                continue

            # 检查名称是否有效
            name = data.get("name", "").strip()
            if not name:
                print(f"跳过无效名称：{filename}")
                continue

            # 检查是否已存在
            if name in existing_names:
                print(f"跳过已存在记录：{name}")
                continue

            # 处理数据
            processed_data = {
                "name": name,
                "address": data.get("address", ""),
                "series": data.get("series", ""),
                "open_hours": data.get("open_hours", ""),
                "img_list": json.dumps(data.get("img_url", [])),
                "around": data.get("around", ""),
                "rank": data.get("rank", ""),
                "avg_score": data.get("avg_score", ""),
                "else_score": data.get("else_score", ""),
                "avg_price": extract_price(data.get("avg_price", "")),
                "comment_count": data.get("comment_count", ""),
                "url": data.get("url", ""),
                "activity_list": json.dumps(data.get("activity_list", []))
            }

            # 检查"暂无"字段数量
            none_count = count_none_values(processed_data)
            if none_count > 4:
                print(f"跳过 {name}，包含 {none_count} 个'暂无'字段")
                continue

            # 插入新记录
            try:
                conn.execute(text("""
                    INSERT INTO tbl_yule_centers_info (
                        name, address, series, open_hours,
                        img_list, around, rank, avg_score,
                        else_score, avg_price, comment_count,
                        url, activity_list
                    ) VALUES (
                        :name, :address, :series, :open_hours,
                        :img_list, :around, :rank, :avg_score,
                        :else_score, :avg_price, :comment_count,
                        :url, :activity_list
                    )
                """), processed_data)
                print(f"插入成功: {name}")
                existing_names.add(name)  # 更新已存在名称集合
            except Exception as e:
                print(f"插入失败: {name}, 错误: {e}")

if __name__ == "__main__":
    process_files()