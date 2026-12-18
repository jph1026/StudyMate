"""可插拔大语言模型接口。

- 检测到 DEEPSEEK_API_KEY / OPENAI_API_KEY 环境变量时，走真实 OpenAI 兼容接口(DeepSeek-V3)。
- 未配置密钥时走本地确定性模拟器(offline)，用于无网络/无密钥环境下完整跑通流程、生成真实执行日志。
"""
import json
import os
import re
import time
from typing import Dict


class BaseLLM:
    def invoke(self, prompt: str) -> str:
        raise NotImplementedError


class DeepSeekLLM(BaseLLM):
    """真实 DeepSeek-V3（OpenAI 兼容接口）。

    每次调用都会记录可核验的调用凭证：model / response id / usage token / 耗时，
    若调用失败回退本地模拟器，会显式写入一条 fallback 记录（不再静默）。
    """
    def __init__(self, model: str = "deepseek-chat", logger=None):
        from openai import OpenAI
        self.model = model
        self.client = OpenAI(
            api_key=os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        )
        self.calls = []          # 每次 LLM 调用的记录（真实调用或回退）
        self._logger = logger    # 可选日志回调 fn(stage, msg)

    def set_logger(self, fn):
        self._logger = fn

    def _emit(self, stage, msg):
        if self._logger:
            self._logger(stage, msg)

    def invoke(self, prompt: str) -> str:
        t0 = time.time()
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个结构化输出助手。严格只输出合法的 JSON，不要输出 Markdown 代码块、解释文字或多余标点；若无法完成则输出 {} 或 []。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=2048,
            )
            latency = round(time.time() - t0, 3)
            usage = getattr(resp, "usage", None)
            rec = {
                "fallback": False,
                "model": getattr(resp, "model", self.model),
                "response_id": getattr(resp, "id", None),
                "prompt_tokens": getattr(usage, "prompt_tokens", None) if usage else None,
                "completion_tokens": getattr(usage, "completion_tokens", None) if usage else None,
                "total_tokens": getattr(usage, "total_tokens", None) if usage else None,
                "latency": latency,
            }
            self.calls.append(rec)
            self._emit("LLM", f"model={rec['model']} id={rec['response_id']} "
                              f"tokens={rec['total_tokens']} (prompt {rec['prompt_tokens']}+completion {rec['completion_tokens']}) "
                              f"latency={latency}s")
            return resp.choices[0].message.content or ""
        except Exception as e:
            latency = round(time.time() - t0, 3)
            rec = {"fallback": True, "error": f"{type(e).__name__}: {str(e)[:160]}", "latency": latency}
            self.calls.append(rec)
            self._emit("LLM_FALLBACK", f"真实接口调用失败，回退本地模拟器：{rec['error']}")
            # 真实调用失败（网络/额度/密钥）时回退到离线模拟器，保证系统仍可运行
            return LocalSimLLM().invoke(prompt)


def parse_json(text, default=None):
    """健壮解析模型输出：兼容纯 JSON、```json 代码块、前后解释文字。失败返回 default。"""
    if isinstance(text, (dict, list)):
        return text
    s = str(text or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", s, re.I)
    if m:
        s = m.group(1).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    for op, cl in (("{", "}"), ("[", "]")):
        i, j = s.find(op), s.rfind(cl)
        if i >= 0 and j > i:
            try:
                return json.loads(s[i:j + 1])
            except Exception:
                continue
    return default


class LocalSimLLM(BaseLLM):
    """离线确定性模拟器：让系统在没有 API Key 时也能真实运行并产生日志。"""

    def __init__(self, logger=None):
        self.calls = []
        self._logger = logger

    def set_logger(self, fn):
        self._logger = fn

    def invoke(self, prompt: str) -> str:
        self.calls.append({"fallback": False, "model": "local-sim", "local": True})
        p = prompt
        if "generate_plan" in p:
            topic = _extract(p, "topic=", default="课程知识点")
            plan = [
                f"检索资料：{topic}",
                f"讲解知识点：{topic}",
                f"生成练习题：{topic}",
                "批改作答并反思",
            ]
            return json.dumps(plan, ensure_ascii=False)
        if "classify_intent" in p:
            # 只看用户的 goal 行，避免把提示词里的规则示例误判成意图
            g = _extract(p, "goal=", default="")
            if "只出题" in g or "不要讲解" in g:
                return json.dumps({"intent": "quiz_only"}, ensure_ascii=False)
            if "不清楚" in g or "帮我复习" in g:
                return json.dumps({"intent": "need_clarify"}, ensure_ascii=False)
            return json.dumps({"intent": "normal"}, ensure_ascii=False)
        if "reflect_check" in p:
            m = re.search(r"score=([0-9.]+)", p)
            score = float(m.group(1)) if m else 0.8
            ok = score >= 0.8
            return json.dumps({
                "pass": ok,
                "analysis": "达到掌握标准" if ok else "存在薄弱知识点，需补充讲解与变式题",
                "weak_points": [] if ok else ["概念辨析"],
            }, ensure_ascii=False)
        if "grade" in p:
            ref = re.search(r"reference=(.*?)\n", p, re.S)
            ref = ref.group(1).strip() if ref else ""
            m = re.search(r"student=(.*?)\n", p, re.S)
            ans = m.group(1).strip() if m else ""
            ref_t, ans_t = _tokens(ref), _tokens(ans)
            overlap = len(ref_t & ans_t) / max(1, len(ref_t))
            good = overlap >= 0.5
            return json.dumps({
                "score": 1 if good else 0,
                "correct": good,
                "feedback": f"与参考答案要点重合度 {overlap:.0%}" + ("，判定正确" if good else "，判定未掌握"),
            }, ensure_ascii=False)
        if "explain" in p:
            return ("依据课程资料：ReAct 范式通过 Thought（思考）、Action（行动）、"
                    "Observation（观察）三个步骤交替进行，将推理与工具调用结合起来。")
        if "quiz" in p:
            return json.dumps([
                {"question": "ReAct 范式的三个核心步骤是什么？",
                 "reference_answer": "Thought、Action、Observation"},
                {"question": "Action 阶段的主要作用是什么？",
                 "reference_answer": "调用外部工具并获取返回结果"},
                {"question": "Observation 如何帮助下一步推理？",
                 "reference_answer": "将工具返回结果写入上下文，指导下一步决策"},
            ], ensure_ascii=False)
        return "已完成处理。"


def _extract(p: str, key: str, default: str = "") -> str:
    m = re.search(re.escape(key) + r"(.*?)\n", p)
    return m.group(1).strip() if m else default


def _tokens(text: str) -> set:
    """中文按 2-gram、英文按单词切分，用于要点重合度计算。"""
    import re
    toks = set()
    for w in re.findall(r"[A-Za-z]+", text):
        toks.add(w.lower())
    zh = re.sub(r"[^一-鿿]", "", text)
    for i in range(len(zh) - 1):
        toks.add(zh[i:i + 2])
    return toks


def get_llm(mode: str = "auto"):
    """mode: auto | deepseek | local"""
    has_key = bool(os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"))
    if mode == "deepseek" or (mode == "auto" and has_key):
        return DeepSeekLLM()
    return LocalSimLLM()
