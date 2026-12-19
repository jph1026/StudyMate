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
        # 单次请求最长等待 40 秒、失败最多重试 1 次：避免接口偶发卡住时页面长时间无响应；
        # 仍然失败会走 except 分支显式记录 [LLM_FALLBACK] 并回退本地模拟器。
        self.client = OpenAI(
            api_key=os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            timeout=40.0,
            max_retries=1,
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
                    {"role": "system", "content": "你是一个严谨的学习助教。若用户要求输出 JSON，则严格只输出合法 JSON（不要 Markdown 代码块或解释文字）；若要求自然语言讲解，则直接输出通顺自然的正文，不要套 JSON 外壳。"},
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


def extract_text(raw) -> str:
    """把讲解类输出规整为正文：若模型仍套了 JSON（如 action_input.content）则取出正文。"""
    s = str(raw or "").strip()
    obj = parse_json(s, None)
    if isinstance(obj, dict):
        for key in ("content", "explanation", "explain", "answer", "text"):
            if isinstance(obj.get(key), str) and len(obj[key].strip()) > 20:
                return obj[key].strip()
        ai = obj.get("action_input")
        if isinstance(ai, dict):
            for key in ("content", "explanation", "explain", "answer", "text", "message"):
                if isinstance(ai.get(key), str) and len(ai[key].strip()) > 20:
                    return ai[key].strip()
        if isinstance(obj.get("message"), str) and len(obj["message"].strip()) > 20:
            return obj["message"].strip()
    return s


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
            score = float(m.group(1)) if m else 80
            if score > 1:          # 百分制平均分 → 0-1 比例
                score /= 100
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
            # 学生作答要点被参考答案覆盖的比例（按较短一方归一，避免长参考答案误杀简短正确作答）
            overlap = len(ref_t & ans_t) / max(1, min(len(ref_t), len(ans_t)))
            pts = max(0, min(100, int(round(overlap * 100))))
            good = pts >= 60
            return json.dumps({
                "score": pts,
                "correct": good,
                "feedback": f"作答要点与参考答案重合度 {overlap:.0%}，本题得分 {pts}/100" + ("，判定达标" if good else "，判定未掌握"),
            }, ensure_ascii=False)
        if "explain" in p:
            topic = _extract(p, "topic=", default="该主题")
            refs = _refs_from(p)
            web = "联网检索" in p
            if refs:
                if web:
                    lines = []
                    for x in refs.split("｜"):
                        x = x.strip()
                        if not x:
                            continue
                        m = re.match(r"\[(\d+)\]\s*(.+?)：(.+)$", x)
                        title, snip = (m.group(2), m.group(3)) if m else ("", x)
                        body = [t for t in re.split(r"[。；;！!？?]", snip) if len(t) >= 10][:2]
                        text = "。".join(body) if body else snip[:80]
                        lines.append(f"{len(lines) + 1}. 《{title[:28]}》：{text}" if title else f"{len(lines) + 1}. {text}")
                        if len(lines) >= 5:
                            break
                    return "知识库未收录，已联网检索学习（以下要点整理自刚刚检索到的公开资料）：\n" + "\n".join(lines)
                return "依据课程资料：" + " ".join(_sentences(refs)[:5])
            if "通用知识" in p:
                return (f"知识库未收录，以下为通用知识讲解：\n「{topic}」是一个需要结合学科背景理解的主题。"
                        "（当前是离线模拟器且未获取到联网资料，无法展开具体内容；"
                        "可配置 DEEPSEEK_API_KEY 启用大模型讲解，或检查网络后重试联网检索。）")
            return f"依据课程资料：已找到与「{topic}」相关的课程资料要点。"
        if "quiz" in p:
            topic = _extract(p, "topic=", default="该主题")
            refs = _refs_from(p)
            items = [x.strip() for x in refs.split("｜") if x.strip()]
            answers = []
            for it in items:
                it = re.sub(r"^\[\d+\]\s*", "", it)
                if "：" in it[:40]:          # 联网结果形如「标题：摘要」，去掉标题保留摘要
                    it = it.split("：", 1)[1]
                sents = _sentences(it)
                if sents:
                    best = max(sents[:3], key=len)
                    if best[:30] not in [a[:30] for a in answers]:
                        answers.append(best[:120])
            stems = [
                f"什么是{topic}？请结合所学简要说明。",
                f"请简述{topic}的核心内容或主要研究对象。",
                f"请举出一个与{topic}相关的重要概念或方法，并说明其含义。",
            ]
            out = []
            for i, stem in enumerate(stems):
                ref_ans = answers[i] if i < len(answers) else (answers[0] if answers else f"围绕{topic}的核心概念作答（当前未检索到参考资料）")
                out.append({"question": stem, "reference_answer": ref_ans})
            return json.dumps(out, ensure_ascii=False)
        return "已完成处理。"


def _extract(p: str, key: str, default: str = "") -> str:
    m = re.search(re.escape(key) + r"(.*?)\n", p)
    return m.group(1).strip() if m else default


def _refs_from(p: str) -> str:
    """提取提示词中 refs= 一行的参考资料（单行字符串，多个片段用 ｜ 分隔）。"""
    m = re.search(r"^refs=(.*)$", p, re.M)
    return m.group(1).strip() if m else ""


def _sentences(text: str) -> list:
    """把参考资料切成较完整的句子，过滤过短碎片。"""
    out = []
    for s in re.split(r"[。；;！!？?\n｜|]", text or ""):
        s = s.replace("[", " ").replace("]", " ")
        s = re.sub(r"^\s*\d+\s+", "", s)  # 去掉 "[n] " 序号残片
        s = re.sub(r"\.{2,}|…+", "", s).strip(" ，,、|")
        if len(s) >= 10 and s not in out:
            out.append(s)
    return out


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


def _load_dotenv():
    """若项目根目录存在 .env（已被 .gitignore 忽略），自动加载其中的 KEY=VALUE。"""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.isfile(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and v and not os.getenv(k):
                    os.environ[k] = v
    except OSError:
        pass


def _read_windows_env(name: str) -> str:
    """读取 Windows 用户级/系统级环境变量（解决进程早于环境变量设置而继承不到的问题）。"""
    try:
        import winreg
    except Exception:
        return ""
    targets = (
        (winreg.HKEY_CURRENT_USER, "Environment"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    )
    for root, sub in targets:
        try:
            with winreg.OpenKey(root, sub) as k:
                val, _ = winreg.QueryValueEx(k, name)
            val = str(val or "").strip().strip('"').strip("'")
            if val:
                return val
        except OSError:
            continue
    return ""


def has_api_key() -> bool:
    """是否具备可用的模型 API Key：当前进程环境变量 → .env → Windows 用户级/系统级环境变量。"""
    if os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"):
        return True
    _load_dotenv()
    if os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"):
        return True
    for name in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY"):
        val = _read_windows_env(name)
        if val:
            os.environ[name] = val
            return True
    return False


def get_llm(mode: str = "auto"):
    """mode: auto | deepseek | local"""
    has_key = has_api_key()
    if mode == "deepseek" or (mode == "auto" and has_key):
        return DeepSeekLLM()
    return LocalSimLLM()
