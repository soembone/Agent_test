import os
from dotenv import load_dotenv
import pypandoc
pypandoc.get_pandoc_version()
# 加载 .env 文件
load_dotenv()

# 打印关键的环境变量进行验证
print("环境变量加载测试:")
print(f"POSTGRES_USER = {os.getenv('POSTGRES_USER')}")
print(f"POSTGRES_DB = {os.getenv('POSTGRES_DB')}")
print(f"MCP_SERVER_URLS = {os.getenv('MCP_SERVER_URLS')}")
print(f"DATA_STORAGE_PATH = {os.getenv('DATA_STORAGE_PATH')}")
print(f"LLM_MODEL_NAME = {os.getenv('LLM_MODEL_NAME')}")