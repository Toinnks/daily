from minio import Minio
from minio.error import S3Error
import os
from collections import defaultdict

# MinIO 配置
MINIO_ENDPOINT = "10.0.4.28:9009"
ACCESS_KEY = "HTl0Oz2S9aEFNwt3ti4d"
SECRET_KEY = "VHxLKbPXgMJ3i1Lx56f7pY3Un5B3ozTnNlewY7jn"
BUCKET_NAME = "linping-attraction-images"
USE_HTTPS = False
#将文件夹中的图片批量上传到对象存储中，图像命名为1_1.jpg,然后将访问的url存到本地text文件中,eg:
# 114-[http://10.0.4.28:9009/linping-attraction-images/114_1.jpg]
# 126-[http://10.0.4.28:9009/linping-attraction-images/126_1.jpg,http://10.0.4.28:9009/linping-attraction-images/126_2.jpg,http://10.0.4.28:9009/linping-attraction-images/126_3.jpg]
# 128-[http://10.0.4.28:9009/linping-attraction-images/128_1.jpg,http://10.0.4.28:9009/linping-attraction-images/128_2.jpg,http://10.0.4.28:9009/linping-attraction-images/128_3.jpg,http://10.0.4.28:9009/linping-attraction-images/128_4.jpg]
# 137-[http://10.0.4.28:9009/linping-attraction-images/137_1.jpg]
# 本地图片文件夹
IMAGE_FOLDER = "临平url图片"
# 输出链接文件
OUTPUT_FILE = "linping-attraction_links.text"

client = Minio(
    MINIO_ENDPOINT,
    access_key=ACCESS_KEY,
    secret_key=SECRET_KEY,
    secure=USE_HTTPS
)

def upload_file_to_minio(local_file):
    object_name = os.path.basename(local_file)

    try:
        found = client.bucket_exists(BUCKET_NAME)
        if not found:
            client.make_bucket(BUCKET_NAME)
            print(f"Bucket '{BUCKET_NAME}' 创建成功")
        else:
            print(f"Bucket '{BUCKET_NAME}' 已存在")

        result = client.fput_object(
            BUCKET_NAME,
            object_name,
            local_file,
            content_type="image/jpeg"
        )
        print(f"上传成功: {local_file} -> {BUCKET_NAME}/{object_name}")

        url = f"http://{MINIO_ENDPOINT}/{BUCKET_NAME}/{object_name}"
        return url

    except S3Error as err:
        print("发生错误:", err)
        return None

if __name__ == "__main__":
    # 用来分组的字典，key=景点编号，value=[url1, url2, ...]
    attraction_urls = defaultdict(list)

    for filename in os.listdir(IMAGE_FOLDER):
        # 只处理 jpg 文件
        if filename.endswith(".jpg") or filename.endswith(".jpeg") or filename.endswith(".png"):
            # 解析编号，比如 1_1.jpg
            parts = filename.split("_")
            if len(parts) >= 2:
                attraction_id = parts[0]  # 景点编号
                local_path = os.path.join(IMAGE_FOLDER, filename)
                url = upload_file_to_minio(local_path)
                if url:
                    attraction_urls[attraction_id].append(url)

    # 写入 text 文件
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for attraction_id in sorted(attraction_urls, key=lambda x: int(x)):
            urls = attraction_urls[attraction_id]
            line = f"{attraction_id}-[{','.join(urls)}]\n"
            f.write(line)

    print(f"已写入文件: {OUTPUT_FILE}")
