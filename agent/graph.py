"""智能体状态机：Plan → ReAct(Thought/Action/Observation) → Reflection。

用 LangGraph 的 StateGraph 显式建模；如未安装则回退到等价的纯 Python 调度，保证可运行。
支持交互模式：出题后暂停等待学生作答（state["awaiting_answers"]=True），
调用 resume(state, answers) 后继续批改与反思。
"""
import json
import re
import time
from agent.state import AgentState
from agent.llm import get_llm, parse_json, extract_text


SYSTEM_ROLE = """你是 StudyMate，一名个性化课程学习助教。
约束：优先依据提供的检索资料作答；资料不足时明确说明，不得编造。"""


class StudyMateAgent:
    def __init__(self, llm=None, tools=None, verbose=True):
        self.llm = llm or get_llm("auto")
        from tools.impl import build_tools
        self.tools = tools or build_tools(self.llm)
        self.verbose = verbose
        self.logs = []
        self._pending = None
        # 把 LLM 每次真实调用（model / response id / token / 耗时）写入执行日志
        if hasattr(self.llm, "set_logger"):
            self.llm.set_logger(self._log)

    def _log(self, stage, msg):
        line = f"[{stage}] {msg}"
        self.logs.append(line)
        if self.verbose:
            print(line)

    # ---------- 规划节点 ----------
    def plan(self, goal: str) -> list:
        topic = _topic_from(goal)
        raw = self.llm.invoke(
            f"generate_plan\ntopic={topic}\ngoal={goal}\n"
            "请把该学习目标拆分为有序的子任务列表，只输出 JSON 字符串数组，"
            "子任务需依次涵盖：检索课程资料、讲解知识点、生成练习题、批改作答并反思。"
        )
        fallback = [f"检索资料：{topic}", f"讲解知识点：{topic}", f"生成练习题：{topic}", "批改作答并反思"]
        plan = parse_json(raw, fallback)
        if not isinstance(plan, list) or not plan:
            plan = fallback
        self._log("PLAN", f"目标「{goal}」拆分为 {len(plan)} 个子任务：{plan}")
        return plan

    # ---------- ReAct 执行循环 ----------
    def run(self, goal: str, student_answers=None, mode: str = "normal",
            interactive: bool = False) -> AgentState:
        self.logs = []          # 每次任务独立记录日志
        self._pending = None
        # 意图识别：信息缺失时主动澄清
        intent_prompt = (
            f"classify_intent\ngoal={goal}\n"
            "判断用户意图，仅输出 JSON：{\"intent\": \"...\"}。规则："
            "目标缺少明确主题/章节、过于笼统（如「帮我复习一下」「不清楚」）→ need_clarify；"
            "明确要求只出题、不要讲解 → quiz_only；其余 → normal。"
        )
        intent_obj = parse_json(self.llm.invoke(intent_prompt), {"intent": "normal"})
        intent = intent_obj.get("intent", "normal") if isinstance(intent_obj, dict) else "normal"
        if intent == "need_clarify":
            self._log("THOUGHT", "用户目标缺少明确主题")
            self._log("ACTION", "ask_clarification")
            self._log("OBSERVATION", "已向用户追问：请明确要复习/学习的章节或主题")
            state0: AgentState = {
                "goal": goal, "plan": [], "current": 0, "history": ["澄清"],
                "answers": [], "weak_points": [], "iterations": 0,
                "result": "已请求用户澄清", "degraded": True, "score": None,
            }
            return state0
        state: AgentState = {
            "goal": goal, "plan": self.plan(goal), "current": 0, "history": [],
            "answers": [], "weak_points": [], "iterations": 0, "result": "", "need_reflect": True,
        }
        topic = _topic_from(goal)
        if interactive:
            # 交互模式一次只进行一轮「检索→讲解→出题→批改反思」，避免模型计划里的额外步骤再出一批题
            state["plan"] = _canonical_plan(state["plan"], topic)
        return self._run_steps(state, topic, 0, student_answers, mode, interactive)

    def resume(self, state: AgentState, student_answers, mode: str = None) -> AgentState:
        """学生提交作答后，从暂停处（批改与反思步骤）继续执行同一任务。"""
        pending = self._pending
        if not pending:
            raise RuntimeError("当前没有等待作答的任务，无法恢复执行")
        self._pending = None
        state["awaiting_answers"] = False
        # 在暂停点写一条观察，说明收到的是学生本人的作答
        self._log("OBSERVATION", f"收到学生提交的 {len(student_answers)} 题作答，进入批改")
        return self._run_steps(state, pending["topic"], pending["next_index"],
                               student_answers, mode or pending["mode"], interactive=True)

    def _run_steps(self, state: AgentState, topic: str, start_index: int,
                   student_answers, mode: str, interactive: bool) -> AgentState:
        ans_i = 0
        i = start_index
        while i < len(state["plan"]):
            step = state["plan"][i]

            # 交互暂停：题目已生成且尚未提交作答 → 停在批改步骤之前，等待学生作答
            if ("批改" in step or "反思" in step) and interactive and student_answers is None \
                    and state.get("questions"):
                self._pending = {"next_index": i, "topic": topic, "mode": mode}
                state["awaiting_answers"] = True
                state["result"] = f"已生成 {len(state['questions'])} 道练习题，等待学生作答"
                self._log("WAIT", f"题目已就绪（{len(state['questions'])} 道），暂停流程等待学生提交作答")
                return state

            state["current"] += 1
            i += 1
            if "检索" in step:
                self._log("THOUGHT", "讲解需依据课程资料，先检索知识库")
                self._log("ACTION", f"knowledge_search(query='{topic}', top_k=3)")
                obs, last_err = None, None
                for attempt in range(2):  # 首次调用 + 失败重试 1 次
                    try:
                        obs = self.tools["knowledge_search"](topic, top_k=3)
                        last_err = None
                        break
                    except Exception as e:
                        last_err = e
                if last_err is not None:
                    # 工具真实抛出异常：记录失败、重试后降级，不编造内容
                    self._log("OBSERVATION",
                              f"工具调用失败：knowledge_search 连续 2 次抛出 {type(last_err).__name__}: {last_err}；"
                              "已按异常处理策略降级，不编造资料并提示用户稍后重试")
                    state["degraded"] = True
                    state["degraded_reason"] = "tool_error"
                    state["tool_failures"] = state.get("tool_failures", 0) + 1
                    state["history"].append(f"工具失败:{type(last_err).__name__}")
                    continue
                if not obs:
                    if mode == "normal":
                        # 课程资料模式：严格依据课程资料，未收录则不编造并提示补充资料
                        self._log("OBSERVATION", "检索为空：资料中未找到，按约束不编造，降级为请求澄清")
                        state["degraded"] = True
                        state["degraded_reason"] = "no_material"
                        state["history"].append("检索空:降级澄清")
                        continue
                    # 通用知识模式 / 只出题模式：课程资料未收录 → 联网检索公开资料并学习
                    self._log("THOUGHT", "课程资料未收录该主题，改用联网检索获取公开资料")
                    self._log("ACTION", f"web_search(query='{topic}', top_k=5)")
                    results, web_err = [], None
                    try:
                        results = self.tools["web_search"](topic, top_k=5)
                    except Exception as e:
                        web_err = e
                    if results:
                        state["web_refs"] = results
                        state["source"] = "web"
                        self._log("OBSERVATION",
                                  f"联网检索返回 {len(results)} 条结果（已按主题相关度排序）："
                                  + "；".join(r["title"][:28] for r in results[:3]))
                        state["history"].append(f"联网检索:{len(results)}条")
                        continue
                    if web_err is not None:
                        self._log("OBSERVATION",
                                  f"工具调用失败：web_search 抛出 {type(web_err).__name__}: {str(web_err)[:80]}")
                        state["history"].append(f"联网失败:{type(web_err).__name__}")
                    else:
                        self._log("OBSERVATION", "联网检索未返回相关结果")
                        state["history"].append("联网检索:0条")
                    if mode == "general":
                        # 联网也不可用：回退模型自身通用知识并明确标注
                        self._log("THOUGHT", "联网检索不可用，回退通用知识模式：由模型自身知识回答并标注非课程资料")
                        state["general"] = True
                        state["source"] = "model"
                        state["history"].append("回退:模型自身知识")
                        continue
                    state["degraded"] = True
                    state["degraded_reason"] = "no_material"
                    state["history"].append("检索空:降级澄清")
                    continue
                state["kb_refs"] = obs
                state["source"] = "course"
                self._log("OBSERVATION", f"返回 {len(obs)} 条片段，最高相似度 {obs[0]['score']}")
                state["history"].append(f"检索:{len(obs)}条")
            elif "讲解" in step:
                if state.get("degraded"):
                    self._log("THOUGHT", "检索不可用，无法依据课程资料讲解，按约束不编造，跳过讲解")
                    continue
                if mode == "quiz_only":
                    self._log("THOUGHT", "用户改为只出题，跳过讲解")
                    continue
                if state.get("source") == "web":
                    ctx = _web_context(state.get("web_refs", []))
                    obs = extract_text(self.llm.invoke(
                        f"explain\ntopic={topic}\nrefs={ctx}\n"
                        "说明：知识库未收录该主题，以下 refs 是刚刚联网检索到的公开资料（标题与摘要）。"
                        "请先学习并综合这些资料，用条理清晰的中文讲解该主题的核心概念与要点，"
                        "开头注明「知识库未收录，已联网检索学习」。只依据资料与公认学科知识，不要编造。"
                        "直接输出自然语言讲解正文，不要输出 JSON。\n"
                        f"{SYSTEM_ROLE}"
                    ))
                    self._log("THOUGHT", f"已获取 {len(state.get('web_refs', []))} 条联网检索结果，综合资料生成讲解")
                elif state.get("general"):
                    obs = extract_text(self.llm.invoke(
                        f"explain\ntopic={topic}\nrefs=\n"
                        "说明：知识库未收录且联网检索不可用，请基于通用学科知识讲解，"
                        "并在开头注明「知识库未收录，以下为通用知识讲解」。直接输出自然语言讲解正文，不要输出 JSON。\n"
                        f"{SYSTEM_ROLE}"
                    ))
                    self._log("THOUGHT", "未获取到外部资料，按通用知识模式基于模型自身知识讲解")
                else:
                    ctx = " ｜ ".join(r["text"] for r in state.get("kb_refs", [])[:3]).replace("\n", " ")[:1200]
                    obs = extract_text(self.llm.invoke(
                        f"explain\ntopic={topic}\nrefs={ctx}\n"
                        f"依据以上课程资料讲解该主题的核心知识点。直接输出自然语言讲解正文，不要输出 JSON。\n{SYSTEM_ROLE}"
                    ))
                    self._log("THOUGHT", "已获得资料片段，据此生成讲解")
                state["explanation"] = obs
                self._log("ACTION", "llm.explain")
                self._log("OBSERVATION", f"讲解约 {len(obs)} 字")
                state["history"].append("讲解完成")
            elif "生成" in step or "出题" in step:
                if state.get("degraded"):
                    self._log("THOUGHT", "资料不可用，跳过出题，避免无依据命题")
                    continue
                if state.get("source") == "web":
                    refs_ctx = _web_context(state.get("web_refs", []))
                else:
                    refs_ctx = " ｜ ".join(r["text"] for r in state.get("kb_refs", [])[:3])[:1200]
                quiz = self.tools["quiz_generator"](topic, "简答", 3, refs=refs_ctx)
                self._log("THOUGHT", "讲解完成，生成练习题巩固")
                self._log("ACTION", f"quiz_generator(topic='{topic}', num=3)")
                self._log("OBSERVATION", f"生成 {len(quiz)} 道题")
                state["questions"] = quiz
                state["history"].append("出题完成")
            elif "批改" in step or "反思" in step:
                if state.get("degraded") and not state.get("questions"):
                    self._log("THOUGHT", "前置工具不可用，无题目可批改，提前结束并保留降级结果")
                    continue
                if not state.get("questions"):
                    self._log("THOUGHT", "本轮没有生成题目，跳过批改与反思")
                    if interactive:
                        break
                    continue
                total = len(state.get("questions", []))
                correct = 0
                total_points = 0
                wrong_qs = []
                for q in state.get("questions", []):
                    # 作答来源：策略字符串（perfect/poor）或逐题列表（交互模式=学生本人作答）
                    if isinstance(student_answers, str):
                        if student_answers == "perfect":
                            stud = q["reference_answer"]
                        elif student_answers == "poor":
                            stud = "不确定，我没有相关资料"
                        else:
                            stud = _default_answer(ans_i)
                    elif student_answers:
                        stud = student_answers[ans_i] if ans_i < len(student_answers) else _default_answer(ans_i)
                    else:
                        stud = _default_answer(ans_i)
                    ans_i += 1
                    g = self.tools["answer_grader"](q["question"], q["reference_answer"], stud)
                    try:
                        pts = max(0, min(100, int(round(float(g.get("score", 0))))))
                    except (TypeError, ValueError):
                        pts = 0
                    passed_q = pts >= 60
                    if passed_q:
                        correct += 1
                    else:
                        wrong_qs.append(q)
                    total_points += pts
                    state["answers"].append({**q, "student": stud, **g, "score": pts, "correct": passed_q})
                    self._log("ACTION", f"answer_grader(question='{q['question'][:16]}...')")
                    self._log("OBSERVATION", f"correct={passed_q}, score={pts}/100")
                score = (total_points / (100 * total)) if total else 0
                state["score"] = score
                state["total_points"] = total_points
                self._log("OBSERVATION", f"本轮平均得分 {total_points}/{100 * total} = {score:.0%}"
                                         f"（{correct}/{total} 题达到 60 分及格线）")

                # Reflection 节点：把答错的题目一并交给模型，便于定位具体薄弱知识点
                wrong_brief = "；".join(q["question"][:40] for q in wrong_qs)[:300] or "无"
                raw = self.llm.invoke(
                    f"reflect_check\nscore={score * 100:.0f}\nwrong_questions={wrong_brief}\n"
                    + ('score 是本轮百分制平均分（满分 100）。请判断学生本轮是否达到掌握标准（平均分≥80 视为达标），'
                       '结合 wrong_questions 指出具体薄弱知识点，仅输出 JSON：'
                       '{"pass": true 或 false, "analysis": "简要分析", "weak_points": ["具体薄弱知识点，达标时为空数组"]}\n')
                    + SYSTEM_ROLE
                )
                refl = parse_json(raw, None)
                if not isinstance(refl, dict) or "pass" not in refl:
                    inner = refl.get("action_input") if isinstance(refl, dict) else None
                    if isinstance(inner, dict) and "pass" in inner:
                        refl = inner
                    else:
                        refl = {"pass": score >= 0.8, "analysis": "按正确率判定",
                                "weak_points": [] if score >= 0.8 else ["概念辨析"]}
                self._log("REFLECT", f"判定 pass={refl['pass']}，{refl['analysis']}")
                if not refl["pass"]:
                    wps = [str(x).strip() for x in refl.get("weak_points", []) if str(x).strip()]
                    if not wps and wrong_qs:
                        wps = [q["question"][:24] for q in wrong_qs[:2]]
                    for wp in wps:
                        state["weak_points"].append(wp)
                        from storage.db import save_wrong_point
                        save_wrong_point(wp, state["goal"])
                    if interactive:
                        self._log("REFLECT", f"定位薄弱点：{('、'.join(wps) or '见错题')}；已写入错题表，本轮结束（不自动再出题）")
                    else:
                        self._log("REFLECT", "追加针对性变式题并更新学习计划")
                        state["plan"].append(f"讲解知识点：{topic}（薄弱点补讲）")
                if interactive:
                    # 交互模式：只批改学生刚提交的这一轮题目，不再执行计划中的后续步骤
                    break

        if state.get("degraded") and not state.get("answers"):
            if state.get("degraded_reason") == "no_material":
                state["result"] = ("知识库未收录该主题：按约束不编造内容；请把对应课程资料（.txt/.md）"
                                   "放入 data/course_materials/，或切换到「通用知识模式」自动联网检索公开资料后再提问")
            else:
                state["result"] = "工具异常已降级处理：未编造资料，已提示用户稍后重试"
        else:
            state["result"] = f"完成，平均得分 {state.get('score', 0) * 100:.0f} 分（{state.get('score', 0):.0%}）"
        self._log("FINISH", state["result"])
        return state


def _topic_from(goal: str) -> str:
    if "xyzzy" in goal:
        return "xyzzy"  # 不存在的概念，触发工具失败场景
    for k in ["ReAct", "Reflection", "Plan-and-Solve", "智能体", "大语言模型"]:
        if k in goal:
            return k
    # 通用主题抽取：支持其他学科，如「学习微积分中的导数并出3道题」「帮我复习大学物理力学」
    m = re.match(
        r"^(?:请|麻烦|帮我|帮忙|我想|我要)?\s*"
        r"(?:学习|学|复习|预习|讲解|讲讲|教我|了解一下|了解|关于)\s*"
        r"(?:一下|下)?\s*(.+)$",
        goal.strip(),
    )
    if m:
        topic = m.group(1)
        topic = re.split(r"[，,。；;.!！?？]", topic)[0]
        topic = re.sub(
            r"(?:并且|并|然后|再|同时)?\s*(?:帮我|给我)?\s*(?:出|生成)?\s*\d*\s*(?:道)?\s*(?:练习题|题目|题).*$",
            "", topic)
        topic = re.sub(r"(?:并|然后|再|同时)?\s*(?:检验我|考考我|自测).*$", "", topic)
        topic = topic.strip(" 的")
        if topic:
            return topic[:24]
    # 问答式目标：「什么是量子纠缠」「熵增定律是什么意思」「解释一下TCP三次握手」
    m2 = re.match(r"^(?:请|麻烦|帮我|帮忙)?\s*(?:什么是|什么叫|请问什么是|解释一下|介绍一下|讲讲|说说)\s*(.+)$",
                  goal.strip())
    if m2:
        topic = re.split(r"[，,。；;.!！?？]", m2.group(1))[0].strip(" 的")
        if topic:
            return topic[:24]
    m3 = re.match(r"^(.{2,24}?)(?:是什么|是什么意思|的含义是什么|怎么理解)[?？。\s]*$", goal.strip())
    if m3:
        return m3.group(1).strip()[:24]
    return "智能体基础"


def _canonical_plan(plan, topic: str) -> list:
    """交互模式固定执行一轮标准四步（检索→讲解→出题→批改反思），
    避免模型计划里「根据讲解内容生成题目」这类含多个关键词的步骤被误判、或额外步骤再出一批题。"""
    return [f"检索资料：{topic}", f"讲解知识点：{topic}", f"生成练习题：{topic}", "批改作答并反思"]


def _web_context(refs, top: int = 5) -> str:
    """把联网检索结果拼成单行参考资料，供讲解与出题提示词使用。"""
    parts = [f"[{i}] {r.get('title', '')}：{r.get('snippet', '')}" for i, r in enumerate(refs[:top], 1)]
    return " ｜ ".join(parts).replace("\n", " ")[:1600]


def _default_answer(i: int) -> str:
    good = ["Thought Action Observation", "调用工具获取结果", "写入上下文指导决策"]
    return good[i % len(good)]
