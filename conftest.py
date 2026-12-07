"""确保 src/ 在 sys.path 上（裸 pytest 入口不加 CWD；conftest 目录自动入 sys.path）"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
