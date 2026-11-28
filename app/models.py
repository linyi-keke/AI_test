"""接口的请求数据结构。

只定义前端提交上来的那一个结构，运行结果直接用字典存，不再套一层类。
"""

from pydantic import BaseModel


class StepIn(BaseModel):
    """一个测试步骤。"""

    desc: str  # 这一步要做什么
    expect: str  # 这一步做完应该看到什么


class RunIn(BaseModel):
    """一次完整的测试任务。"""

    url: str  # 被测页面地址
    steps: list[StepIn]  # 按顺序执行的步骤列表
