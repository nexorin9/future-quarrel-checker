"""future-quarrel-checker - 质控预演器。

将病历质控从'事后检查'转为'实时辅助'，在医生书写病历时预测未来会被质控科挑出的问题并实时提示。
"""

from src.config.settings import settings

__version__ = "0.1.0"
__all__ = ["settings"]
