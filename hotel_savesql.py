import os
import json
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from datetime import datetime

# 数据库配置
engine = create_engine(
    'mysql+pymysql://root:mqkjyxgsmm3%40@10.0.4.28:3307/media_crawler?charset=utf8mb4',
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600
)
Session = sessionmaker(bind=engine)
session = Session()


def hotel_exists(hotel_name, hotel_url):
    """检查酒店是否已存在"""
    query = text("""
        SELECT COUNT(*) FROM tbl_hotel_info 
        WHERE hotel_name = :hotel_name OR hotel_url = :hotel_url
    """)
    result = session.execute(query, {
        'hotel_name': hotel_name,
        'hotel_url': hotel_url
    }).scalar()
    return result > 0


def process_json_files(folder_path):
    # 遍历文件夹中的所有JSON文件
    for filename in os.listdir(folder_path):
        if filename.endswith('.json'):
            file_path = os.path.join(folder_path, filename)
            print(f"Processing file: {file_path}")

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                    # 检查酒店是否已存在
                    if hotel_exists(data.get('hotel_name'), data.get('url')):
                        print(f"酒店 {data.get('hotel_name')} 已存在，跳过处理")
                        continue

                    process_hotel_data(data)
                    session.commit()
                    print(f"Successfully processed {filename}")

            except Exception as e:
                print(f"Error processing file {filename}: {str(e)}")
                session.rollback()


def process_hotel_data(data):
    # 处理酒店基本信息
    hotel_values = {
        'hotel_name': data.get('hotel_name'),
        'hotel_url': data.get('url'),
        'hotel_low_price': float(data.get('hotel_low_price', 0)) if data.get('hotel_low_price') else 0,
        'hotel_images': ','.join(data.get('img_list', [])),
        'hotel_grade': data.get('dangci'),
        'hotel_facilities': data.get('decoration'),
        'hotel_score': float(data.get('score', 0)) if data.get('score') else 0,
        'hotel_address': data.get('address'),
        'hotel_location_info': data.get('map_car_info'),
        'create_time': datetime.now(),
        'update_time': datetime.now()
    }

    # 插入酒店信息并获取ID
    insert_hotel = text("""
        INSERT INTO tbl_hotel_info (
            hotel_name, hotel_url, hotel_low_price, hotel_images, hotel_grade, 
            hotel_facilities, hotel_score, hotel_address, hotel_location_info, 
            create_time, update_time
        ) VALUES (
            :hotel_name, :hotel_url, :hotel_low_price, :hotel_images, :hotel_grade, 
            :hotel_facilities, :hotel_score, :hotel_address, :hotel_location_info, 
            :create_time, :update_time
        )
    """)

    result = session.execute(insert_hotel, hotel_values)
    hotel_id = result.lastrowid

    # 处理房型信息
    for room in data.get('room_list', []):
        # 解析房间信息
        room_area = ''
        bed_type = ''
        has_window = ''
        capacity = ''

        for info in room.get('room_info', []):
            if '㎡' in info:
                room_area = info
            elif 'm' in info or '米' in info:
                bed_type = info
            elif '窗' in info:
                has_window = info
            elif '住' in info:
                capacity = info

        room_values = {
            'hotel_id': hotel_id,
            'hotel_name': data.get('hotel_name'),
            'room_image': room.get('room_img', ''),
            'room_name': room.get('room_name', ''),
            'room_area': room_area,
            'bed_type': bed_type,
            'has_window': has_window,
            'capacity': capacity,
            'room_price': float(room.get('room_price', 0)) if room.get('room_price') else 0,
            'room_rule': room.get('room_rule', ''),
            'create_time': datetime.now(),
            'update_time': datetime.now()
        }

        insert_room = text("""
            INSERT INTO tbl_hotel_room_type (
                hotel_id, hotel_name, room_image, room_name, room_area, bed_type, 
                has_window, capacity, room_price, room_rule, create_time, update_time
            ) VALUES (
                :hotel_id, :hotel_name, :room_image, :room_name, :room_area, :bed_type, 
                :has_window, :capacity, :room_price, :room_rule, :create_time, :update_time
            )
        """)

        session.execute(insert_room, room_values)


if __name__ == "__main__":
    folder_path = 'hotel_data'
    if os.path.isdir(folder_path):
        process_json_files(folder_path)
        session.close()
        print("所有文件处理完成!")
    else:
        print("提供的路径不是一个有效的文件夹!")