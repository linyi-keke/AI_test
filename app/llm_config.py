"""模型调用的运行期配置。

每次运行从数据库读一份，喂给 llm.py，避免再依赖进程启动时的环境变量。
"""

from dataclasses import dataclass

from app import config


@dataclass(frozen=True)
class LLMSettings:
    base_url: str
    api_key: str
    model: str
    supports_vision: bool
    temperature: float = 0.0
    timeout: int = 120

    def ready(self):
        """三个必填项齐了才允许跑；缺哪项由调用方给出具体提示。"""
        return bool(self.base_url and self.model)

    def missing(self):
        missing = []
        if not self.base_url:
            missing.append("接口地址")
        if not self.model:
            missing.append("模型名称")
        return missing


def from_env():
    """没登录、没建库（比如命令行调试）时的兜底配置。"""
    return LLMSettings(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        model=config.LLM_MODEL,
        supports_vision=config.LLM_SUPPORTS_VISION,
        temperature=config.LLM_TEMPERATURE,
        timeout=config.LLM_TIMEOUT,
    )
