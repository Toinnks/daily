from minio import Minio
from minio.error import S3Error
import re
from sqlalchemy import create_engine, text
import os

#连对象存储需要的参数
MINIO_ENDPOINT = "10.0.4.28:9009"
ACCESS_KEY = "HTl0Oz2S9aEFNwt3ti4d"
SECRET_KEY = "VHxLKbPXgMJ3i1Lx56f7pY3Un5B3ozTnNlewY7jn"
BUCKET_NAME = "attraction-images"
USE_HTTPS = False


client = Minio(
    MINIO_ENDPOINT,
    access_key=ACCESS_KEY,
    secret_key=SECRET_KEY,
    secure=USE_HTTPS
)

#存储图片的文件夹
image_folder = "临平url图片片"
#保存链接的文件名
output_file = "attraction_links.text"

#根据文件路径上传文件，上传后的文件访问地址是：服务器地址:端口号/存储池/文件名
def upload_file_to_minio(local_file):
    object_name = os.path.basename(local_file)  # 这是存到 bucket 中的名字，使用原文件名

    try:
        # 1. 如果 Bucket 不存在就创建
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
        print(
            f"上传成功: {local_file} -> {BUCKET_NAME}/{object_name}"
        )

        # 3. 拼接 URL（直接访问）
        url = f"http://{MINIO_ENDPOINT}/{BUCKET_NAME}/{object_name}"
        return url

    except S3Error as err:
        print("发生错误:", err)



if __name__ == "__main__":
