import os
import json
from sqlalchemy import create_engine, text

# 数据库配置
engine = create_engine(
    'mysql+pymysql://root:mqkjyxgsmm3%40@10.0.4.28:3307/media_crawler?charset=utf8mb4',
    pool_size=1,
    max_overflow=2,
    pool_recycle=3600
)

# 你的 JSON 文件夹路径
json_folder = 'xiecheng-restaurant-data'  # <<< 替换为你的目录路径

# 遍历所有 JSON 文件
for filename in os.listdir(json_folder):
    if filename.endswith('.json'):
        filepath = os.path.join(json_folder, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
            except Exception as e:
                print(f'解析失败: {filename}, 错误: {e}')
                continue

        # 提取字段
        restaurant_name = data.get("restaurant_name", "").strip()
        if not restaurant_name:
            print(f"跳过无效 restaurant_name：{filename}")
            continue

        # 准备数据
        food = data.get("food", "")
        avg_price = data.get("avg_price", "")
        food_series = ','.join(data.get("food_series", [])),
        open_hours = data.get("open_hours", "")
        phone = data.get("phone", "")
        address = data.get("address", "")
        desc = data.get("desc", "")
        avg_score = data.get("avg_score", "")
        kouwei_score = data.get("kouwei_score", "")
        environment_score = data.get("environment_score", "")
        server_score = data.get("server_score", "")
        url = data.get("url", "")
        img_list = ','.join(data.get("img_list", []))

        with engine.begin() as conn:
            # 判断是否存在
            result = conn.execute(
                text("SELECT COUNT(*) FROM tbl_restaurant_info WHERE restaurant_name = :name"),
                {"name": restaurant_name}
            ).scalar()

            if result > 0:
                # 更新
                conn.execute(text("""
                    UPDATE tbl_restaurant_info
                    SET
                        food = :food,
                        avg_price = :avg_price,
                        food_series = :food_series,
                        open_hours = :open_hours,
                        phone = :phone,
                        address = :address,
                        `desc` = :desc,
                        avg_score = :avg_score,
                        kouwei_score = :kouwei_score,
                        environment_score = :environment_score,
                        server_score = :server_score,
                        url = :url,
                        img_list = :img_list
                    WHERE restaurant_name = :restaurant_name
                """), {
                    "food": food,
                    "avg_price": avg_price,
                    "food_series": food_series,
                    "open_hours": open_hours,
                    "phone": phone,
                    "address": address,
                    "desc": desc,
                    "avg_score": avg_score,
                    "kouwei_score": kouwei_score,
                    "environment_score": environment_score,
                    "server_score": server_score,
                    "url": url,
                    "img_list": img_list,
                    "restaurant_name": restaurant_name
                })
                print(f"更新成功: {restaurant_name}")
            else:
                # 插入
                conn.execute(text("""
                    INSERT INTO tbl_restaurant_info (
                        restaurant_name, food, avg_price, food_series,
                        open_hours, phone, address, `desc`,
                        avg_score, kouwei_score, environment_score,
                        server_score, url, img_list
                    ) VALUES (
                        :restaurant_name, :food, :avg_price, :food_series,
                        :open_hours, :phone, :address, :desc,
                        :avg_score, :kouwei_score, :environment_score,
                        :server_score, :url, :img_list
                    )
                """), {
                    "restaurant_name": restaurant_name,
                    "food": food,
                    "avg_price": avg_price,
                    "food_series": food_series,
                    "open_hours": open_hours,
                    "phone": phone,
                    "address": address,
                    "desc": desc,
                    "avg_score": avg_score,
                    "kouwei_score": kouwei_score,
                    "environment_score": environment_score,
                    "server_score": server_score,
                    "url": url,
                    "img_list": img_list
                })
                print(f"插入成功: {restaurant_name}")


