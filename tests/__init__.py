# 测试导入脚本时不写 __pycache__，避免 health_check clean_tree 误报。
import os
import sys

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True
