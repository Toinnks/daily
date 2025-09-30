import requests
import pymysql
import time
import logging
import traceback

#表名
tab_name="tbl_yule_centers_info"
#该表id字段
tab_id="id"
#该表位置字段(api参数）
tab_geo="address"
#结果填入字段
point="geo_point"
#从id多少开始(>=)
id_start=3


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('geocoding.log'),
        logging.StreamHandler()
    ]
)


def gd_map(addr):
    """获取地址的经纬度坐标"""
    if not addr:
        return None

    para = {
        'key': 'd4faeb1bb5562f2d517d29cb9336e197',  # 高德Key
        'address': addr,  # 地址参数
        'batch': 'false'  # 单条处理模式
    }
    url = 'https://restapi.amap.com/v3/geocode/geo?'  # 高德API

    try:
        result = requests.get(url, para, timeout=20)
        result.raise_for_status()  # 检查HTTP错误
        data = result.json()

        if data.get('status') == '1' and int(data.get('count', 0)) > 0:
            return data['geocodes'][0]['location']  # 返回"经度,纬度"字符串
        else:
            logging.warning(f"地址解析失败: {addr} - {data.get('info', '未知错误')}")
            return None
    except Exception as e:
        logging.error(f"API请求异常: {addr} - {str(e)}")
        logging.debug(traceback.format_exc())
        return None


def update_geo_points():
    """从数据库读取地址并更新坐标点"""
    # 数据库连接配置
    db_config = {
        "host": "10.0.4.28",
        "database": "media_crawler",
        "user": "root",
        "password": "mqkjyxgsmm3@",
        "port": 3307,  # MySQL端口
        "charset": "utf8mb4"
    }

    conn = None
    try:
        conn = pymysql.connect(**db_config)
        with conn.cursor() as cursor:
            #
            sql = f"""
                  SELECT {tab_id}, {tab_geo}
                  FROM {tab_name}
                  WHERE {tab_geo} != '' 
                  AND ({point} IS NULL OR ST_Equals({point}, ST_GeomFromText('POINT(0 0)')))
                  AND {tab_id} >= {id_start}
                  """
            cursor.execute(sql)
            rows = cursor.fetchall()

            logging.info(f"发现 {len(rows)} 条待处理地址")

            if not rows:
                logging.info("没有需要处理的记录")
                return

            success_count = 0
            failure_count = 0

            for i, row in enumerate(rows):
                result_id, result_address = row
                logging.info(f"处理记录 {i + 1}/{len(rows)}: ID {result_id} - {result_address}")

                # 获取地理坐标
                location = gd_map(result_address)

                if location:
                    try:
                        # 解析经纬度（注意高德返回格式：经度,纬度）
                        lon, lat = location.split(',')
                        lon = float(lon)
                        lat = float(lat)

                        # 使用参数化查询防止SQL注入
                        update_sql = f"""
                                     UPDATE {tab_name}
                                     SET {point} = ST_GeomFromText(%s)
                                     WHERE {tab_id} = %s \
                                     """
                        wkt_point = f"POINT({lon} {lat})"

                        cursor.execute(update_sql, (wkt_point, result_id))

                        if cursor.rowcount > 0:
                            logging.info(f"  成功更新坐标: POINT({lon} {lat})")
                            success_count += 1
                        else:
                            logging.warning(f"  未更新任何记录，可能ID不存在: {result_id}")
                            failure_count += 1

                    except ValueError:
                        logging.error(f"  无效坐标格式: {location}")
                        failure_count += 1
                    except pymysql.Error as db_err:
                        logging.error(f"  数据库更新失败: {db_err}")
                        failure_count += 1
                else:
                    logging.warning("  未获取到坐标")
                    failure_count += 1

                # 遵守API调用频率限制
                time.sleep(0.2)

            # 提交事务
            conn.commit()
            logging.info(f"处理完成! 成功: {success_count}, 失败: {failure_count}")

    except pymysql.Error as e:
        logging.error(f"数据库错误: {str(e)}")
        if conn:
            conn.rollback()
    except Exception as e:
        logging.error(f"处理异常: {str(e)}")
        logging.debug(traceback.format_exc())
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    update_geo_points()