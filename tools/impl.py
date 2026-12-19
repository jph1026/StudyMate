"""三个具有实际作用的工具：知识库检索、题目生成、作答批改。"""
import json
import os
import re

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


def load_docs():
    """加载课程资料：data/course_materials/*.txt|*.md，按段落切块。"""
    docs = []
    mdir = os.path.join(DATA_DIR, "course_materials")
    if not os.path.isdir(mdir):
        return docs
    for fn in sorted(os.listdir(mdir)):
        if not fn.lower().endswith((".txt", ".md")):
            continue
        with open(os.path.join(mdir, fn), encoding="utf-8", errors="ignore") as f:
            text = f.read()
        for i, para in enumerate([p.strip() for p in text.split("\n") if p.strip()]):
            docs.append({"text": para, "source": f"{fn}#p{i}"})
    return docs


_STOP_QUERY = {"什么", "怎么", "如何", "中的", "以及", "一个", "我们", "可以",
               "学习", "复习", "讲解", "一下", "帮我", "请问", "关于"}


def _query_terms(text: str) -> set:
    """抽取主题词：英文/数字按词，中文按二元组。"""
    t = (text or "").lower()
    toks = set(re.findall(r"[a-z0-9]{2,}", t))
    zh = re.sub(r"[^\u4e00-\u9fff]", "", t)
    toks |= {zh[i:i + 2] for i in range(len(zh) - 1)}
    return toks - _STOP_QUERY


def _covered(query: str, text: str) -> bool:
    """主题覆盖判断：向量相似度可能因哈希碰撞误命中，这里要求资料里真的出现主题词。"""
    q = _query_terms(query)
    if not q:
        return True
    return bool(q & _query_terms(text))


class KnowledgeSearch:
    """基于 FAISS 的语义/关键词检索（离线用字符 n-gram TF-IDF 向量，无需下载模型）。"""
    def __init__(self):
        import numpy as np
        self.docs = load_docs()
        self.names = []
        self.vectors = []
        if self.docs:
            self._build()

    def _vec(self, text):
        import numpy as np
        vec = np.zeros(256, dtype="float32")
        for ch in text:
            for n in (1, 2):
                for i in range(len(ch) - n + 1):
                    g = ch[i:i + n]
                    vec[hash(g) % 256] += 1.0
        norm = float(np.linalg.norm(vec)) or 1.0
        return vec / norm

    def _build(self):
        import numpy as np
        import faiss
        self.names = [d["source"] for d in self.docs]
        self.vectors = [self._vec(d["text"]) for d in self.docs]
        mat = np.vstack(self.vectors)
        self.index = faiss.IndexFlatIP(mat.shape[1])
        self.index.add(mat)

    def __call__(self, query: str, top_k: int = 3):
        import numpy as np
        if not self.docs:
            return []
        qv = self._vec(query).reshape(1, -1)
        scores, ids = self.index.search(qv, min(top_k, len(self.docs)))
        out = []
        for s, i in zip(scores[0], ids[0]):
            if i < 0:
                continue
            if float(s) < 0.3:   # 相似度阈值：过低视为资料未找到
                continue
            if not _covered(query, self.docs[i]["text"]):  # 主题词必须真实出现在资料中
                continue
            out.append({
                "text": self.docs[i]["text"],
                "source": self.docs[i]["source"],
                "score": round(float(s), 3),
            })
        return out


class QuizGenerator:
    """依据知识点生成练习题：优先检索资料，再调用 LLM 生成结构化题目。"""
    def __init__(self, llm, search):
        self.llm = llm
        self.search = search

    def __call__(self, topic: str, question_type: str = "简答", num: int = 3, refs=None):
        """refs 可由 Agent 直接传入（课程资料片段或联网检索结果），不再重复检索知识库。"""
        if refs is None:
            refs = self.search(topic, top_k=3)
        if isinstance(refs, str):
            context = refs
        else:
            context = " ｜ ".join(
                (r.get("text") if isinstance(r, dict) else str(r)) for r in refs
            )
        context = context.replace("\n", " ")[:1200]
        prompt = (
            f"quiz topic={topic}\nrefs={context}\ntype={question_type}, num={num}\n"
            "请严格依据 refs 中的资料按 JSON 数组输出题目，每题含 question 与 reference_answer；"
            "若 refs 为空，再依据你的通用学科知识围绕 topic 出题。"
        )
        from agent.llm import parse_json
        raw = self.llm.invoke(prompt)
        fallback = [{"question": f"关于{topic}的简答题", "reference_answer": context or "见课程资料"}]
        items = _as_question_list(parse_json(raw, None))
        if not items:
            items = fallback
        return items[:num]


class AnswerGrader:
    """对学生作答评分并给出错因分析。"""
    def __init__(self, llm):
        self.llm = llm

    def __call__(self, question: str, reference_answer: str, student_answer: str):
        # 空白/明显未作答直接判错，不调用模型：避免模型把“空”误当成“默认正确”，同时不浪费 token
        stud = str(student_answer or "").strip()
        _no_answer = re.fullmatch(
            r"[（(\[【]?\s*(?:未填写|未作答|空白|无|没有|不知道|不会|不清楚|没学过|暂无|略)\s*[）)\]】]?[。.!！~～…\s]*",
            stud,
        )
        if not stud or not re.search(r"[0-9A-Za-z\u4e00-\u9fff]", stud) or _no_answer:
            return {
                "score": 0,
                "correct": False,
                "feedback": "未作答或明确表示不会，本题得 0 分。请根据参考答案补充你的回答后再提交。",
            }
        prompt = (
            f"grade\nquestion={question}\nreference={reference_answer}\n"
            f"student={stud}\n"
            "评分规则：按百分制打分（0-100 的整数），依据 student 实际内容对 reference 核心要点的覆盖程度与表述准确性分档：\n"
            "- 90-100：核心要点完整准确，表述清晰；\n"
            "- 75-89：要点基本完整，仅有少量细节偏差或表述不清；\n"
            "- 60-74：覆盖部分核心要点，但存在明显错误或关键遗漏；\n"
            "- 30-59：仅答对少量要点，大部分内容缺失或错误；\n"
            "- 0-29：答非所问、基本错误或没有有效内容。\n"
            "只依据 student 的实际内容评判，不得臆造学生没有写出的要点，也不要因为参考答案本身正确就给高分。"
            "仅输出 JSON：{\"score\": 0到100的整数, \"correct\": score是否不低于60, \"feedback\": \"指出答对的要点、错误或遗漏的简短评语\"}。"
        )
        from agent.llm import parse_json, _tokens
        raw = self.llm.invoke(prompt)
        ref_t, ans_t = _tokens(reference_answer), _tokens(stud)
        cov = len(ref_t & ans_t) / max(1, min(len(ref_t), len(ans_t)))
        pts = max(0, min(100, int(round(cov * 100))))
        fallback = {"score": pts, "correct": pts >= 60,
                    "feedback": f"作答要点与参考答案重合度约 {cov:.0%}，本题得分 {pts}/100"}
        result = parse_json(raw, fallback)
        if isinstance(result, dict) and "score" not in result and isinstance(result.get("action_input"), dict):
            result = result["action_input"]
        if not isinstance(result, dict):
            return fallback
        if "score" not in result:
            if "correct" in result:   # 模型只给了 correct 布尔值：按满分/零分折算
                result["score"] = 100 if result.get("correct") is True else 0
            else:
                return fallback
        # 统一 score 为 0-100 整数，并强制 correct 与 score 一致（防止模型返回高分却 correct=false 之类的矛盾）
        raw_score = result.get("score")
        try:
            val = float(raw_score)
            if 0 < val < 1:       # 兼容模型按 0-1 比例给分（如 0.82 → 82）
                val = val * 100
            elif val == 1 and result.get("correct") is True and not isinstance(raw_score, str):
                val = 100         # 兼容仍按旧 0/1 给分的满分
            score = max(0, min(100, int(round(val))))
        except (TypeError, ValueError):
            score = 100 if result.get("correct") is True else 0
        result["score"] = score
        result["correct"] = score >= 60
        return result


def _as_question_list(obj):
    """从模型输出里取出题目数组（兼容被包了一层对象的情况）。"""
    if isinstance(obj, list):
        qs = [q for q in obj if isinstance(q, dict) and q.get("question")]
        return qs or None
    if isinstance(obj, dict):
        for k in ("questions", "items", "quiz", "action_input", "data"):
            if k in obj:
                got = _as_question_list(obj[k])
                if got:
                    return got
    return None


# 工具注册表：Agent 按名调用
def build_tools(llm):
    from tools.web import WebSearch
    search = KnowledgeSearch()
    return {
        "knowledge_search": search,
        "web_search": WebSearch(),
        "quiz_generator": QuizGenerator(llm, search),
        "answer_grader": AnswerGrader(llm),
    }
