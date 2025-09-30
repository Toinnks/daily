import pymysql
from sqlalchemy import create_engine, text

# 114-[http://10.0.4.28:9009/linping-attraction-images/114_1.jpg]
# 126-[http://10.0.4.28:9009/linping-attraction-images/126_1.jpg,http://10.0.4.28:9009/linping-attraction-images/126_2.jpg,http://10.0.4.28:9009/linping-attraction-images/126_3.jpg]
# 128-[http://10.0.4.28:9009/linping-attraction-images/128_1.jpg,http://10.0.4.28:9009/linping-attraction-images/128_2.jpg,http://10.0.4.28:9009/linping-attraction-images/128_3.jpg,http://10.0.4.28:9009/linping-attraction-images/128_4.jpg]
# 137-[http://10.0.4.28:9009/linping-attraction-images/137_1.jpg]
#将text文件中的一行url，先通过-前的数字（景点id）查询数据库中景点名字，然后将url拼接成markdown形式上传数据库。

# 数据库配置
target_table="tbl_attraction_linpin_youxiao"
engine = create_engine(
    'mysql+pymysql://root:mqkjyxgsmm3%40@10.0.4.28:3307/media_crawler?charset=utf8mb4',
    pool_size=1,
    max_overflow=2,
    pool_recycle=3600
)

# 要读取的文件
LINKS_FILE = "linping-attraction_links.text"

def parse_links_file(file_path):
    """
    解析 linping-attraction_links.text
    返回 dict: { attract_id: [url1, url2, ...] }
    """
    result = {}
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if "-" in line:
                attract_id, urls_part = line.split("-", 1)
                attract_id = attract_id.strip()
                urls = urls_part.strip().strip("[]").split(",")
                urls = [u.strip() for u in urls if u.strip()]
                result[attract_id] = urls
    return result

def build_markdown(attract_name, urls):
    """
    拼接 Markdown 图片列表
    """
    md_parts = []
    for url in urls:
        md = f"![{attract_name}]({url})"
        md_parts.append(md)
    return ",".join(md_parts)

def main():
    # 解析文件
    data = parse_links_file(LINKS_FILE)
    print(f"共解析到 {len(data)} 个景点")

    # 开始执行更新
    with engine.begin() as conn:
        for attract_id, urls in data.items():
            # 先查景点名
            sql_select = text(f"SELECT attract_name FROM {target_table} WHERE attract_id = :attract_id")
            result = conn.execute(sql_select, {"attract_id": attract_id}).fetchone()
            if result:
                attract_name = result[0]
                markdown_str = build_markdown(attract_name, urls)
                print(markdown_str)
                # 更新回 image_url 字段
                sql_update = text(f"UPDATE {target_table} SET image_url = :image_url WHERE attract_id = :attract_id")
                conn.execute(sql_update, {"image_url": markdown_str, "attract_id": attract_id})
                print(f"更新景点 {attract_id} ({attract_name}) 成功")
            else:
                print(f"未找到景点 attract_id={attract_id}，跳过")

    print("全部处理完成")

if __name__ == "__main__":
    main()
