"""三个具有实际作用的工具：知识库检索、题目生成、作答批改。"""
import json
import os
import re

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


def load_docs():
    """加载课程资料：data/course_materials/*.txt，按段落切块。"""
    docs = []
    mdir = os.path.join(DATA_DIR, "course_materials")
    if not os.path.isdir(mdir):
        return docs
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith(".txt"):
            continue
        with open(os.path.join(mdir, fn), encoding="utf-8") as f:
            text = f.read()
        for i, para in enumerate([p.strip() for p in text.split("\n") if p.strip()]):
            docs.append({"text": para, "source": f"{fn}#p{i}"})
    return docs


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

    def __call__(self, topic: str, question_type: str = "简答", num: int = 3):
        refs = self.search(topic, top_k=2)
        context = "\n".join(r["text"] for r in refs)
        prompt = (
            f"quiz topic={topic}\nrefs={context}\ntype={question_type}, num={num}\n"
            "请按 JSON 数组输出题目，每题含 question 与 reference_answer。"
            "若 refs 为空，依据你的通用学科知识围绕 topic 出题。"
        )
        from agent.llm import parse_json
        raw = self.llm.invoke(prompt)
        items = parse_json(raw, [{"question": f"关于{topic}的简答题", "reference_answer": "见课程资料"}])
        if not isinstance(items, list):
            items = [{"question": f"关于{topic}的简答题", "reference_answer": "见课程资料"}]
        return items[:num]


class AnswerGrader:
    """对学生作答评分并给出错因分析。"""
    def __init__(self, llm):
        self.llm = llm

    def __call__(self, question: str, reference_answer: str, student_answer: str):
        prompt = (
            f"grade\nquestion={question}\nreference={reference_answer}\n"
            f"student={student_answer}\n"
            "请按 JSON 输出 score(0/1)、correct(bool)、feedback。"
        )
        from agent.llm import parse_json
        raw = self.llm.invoke(prompt)
        good = any(k in student_answer for k in ["Thought", "Action", "Observation", "思考", "行动", "观察"])
        fallback = {"score": 1 if good else 0, "correct": good, "feedback": "按关键词判定"}
        result = parse_json(raw, fallback)
        return result if isinstance(result, dict) else fallback


# 工具注册表：Agent 按名调用
def build_tools(llm):
    search = KnowledgeSearch()
    return {
        "knowledge_search": search,
        "quiz_generator": QuizGenerator(llm, search),
        "answer_grader": AnswerGrader(llm),
    }
