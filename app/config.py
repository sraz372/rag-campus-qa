"""全局配置：必须在任何 huggingface / sentence_transformers 导入之前被导入。

    from app import config  # noqa: F401  ← 放在文件最前面

作用：
1. 读 .env（DEEPSEEK_API_KEY 等）；
2. 没设 HF_ENDPOINT 时默认走 hf-mirror —— 否则 huggingface_hub 会去连
   huggingface.co，国内网络下表现为「启动/首次问答卡住几十秒到超时」。
"""
import os

from dotenv import load_dotenv

load_dotenv()

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")   # 少打一堆 fork 警告
