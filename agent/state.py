"""智能体状态定义：用 TypedDict 显式建模多步骤任务状态。"""
from typing import TypedDict, List, Dict, Any, Optional


class AgentState(TypedDict, total=False):
    goal: str                      # 用户目标
    params: dict                   # 解析出的结构化参数
    plan: list                  # 子任务计划
    current: int               # 当前子任务下标
    thought: str                  # 本轮思考
    action: str                   # 本轮动作
    observation: str              # 工具观察
    history: List[str]            # 执行轨迹(可解释)
    explanation: str                # 知识点讲解内容
    questions: List[Dict[str, Any]] # LLM 生成的练习题（question / reference_answer）
    score: Optional[float]          # 本轮平均得分（0-1，各题百分制得分的均值/100）
    total_points: int              # 本轮各题百分制得分之和（满分 100×题数）
    answers: List[Dict[str, Any]] # 作答与批改结果（每题 score 为 0-100）
    weak_points: List[str]        # 薄弱知识点
    iterations: int               # 迭代次数
    result: str                   # 最终结果
    need_reflect: bool            # 是否需要反思
    degraded: bool                # 是否处于降级路径（工具失败/资料缺失）
    tool_failures: int            # 工具真实抛出异常的累计次数
    awaiting_answers: bool        # 交互模式：题目已生成、暂停等待学生作答
    degraded_reason: str          # 降级原因：tool_error / no_material
    general: bool                 # 通用知识模式：知识库未收录，由模型自身知识回答
    kb_refs: List[Dict[str, Any]] # 课程知识库检索到的片段
    web_refs: List[Dict[str, Any]] # 联网检索到的公开资料（title / snippet / url）
    source: str                   # 知识来源：course（课程资料）/ web（联网检索）/ model（模型自身知识）
