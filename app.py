"""StudyMate Streamlit 交互界面。运行：streamlit run app.py

两阶段交互：
1) 输入学习目标 → 智能体检索资料、生成讲解与练习题，暂停等待学生作答；
2) 学生在每题输入框填写自己的答案 → 提交 → answer_grader 逐题批改 → Reflection 判定是否补讲。
正确率完全由学生提交的作答决定。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import streamlit as st

from agent.graph import StudyMateAgent
from agent.llm import DeepSeekLLM, has_api_key
from storage.db import init_db, save_run

init_db()
st.set_page_config(page_title="StudyMate 学习助手", page_icon="📚")
st.title("📚 StudyMate —— 个性化课程学习规划与答疑助手")
st.caption("ReAct + Reflection 智能体 · 知识库检索 / 联网检索 / 出题 / 学生作答 / 批改 / 反思")

if "task" not in st.session_state:
    st.session_state.task = None
if "seq" not in st.session_state:
    st.session_state.seq = 0
if "agent" not in st.session_state:
    st.session_state.agent = StudyMateAgent(verbose=False)
elif not isinstance(st.session_state.agent.llm, DeepSeekLLM) and has_api_key():
    # 检测到新配置的 API Key（.env / Windows 环境变量 / 侧栏输入）：自动切换到真实模型；
    # 若正等待学生作答则暂不重建，避免丢失暂停点
    if not (st.session_state.task and st.session_state.task.get("stage") == "awaiting"):
        st.session_state.agent = StudyMateAgent(verbose=False)

with st.sidebar:
    st.markdown("### ⚙️ 模型设置")
    if isinstance(st.session_state.agent.llm, DeepSeekLLM):
        st.success("当前模型：DeepSeek 真实接口")
    else:
        st.warning("当前模型：本地离线模拟器（未检测到可用的 DEEPSEEK_API_KEY）")
        st.caption("已自动检查：进程环境变量 → StudyMate/.env → Windows 用户级/系统级环境变量。"
                   "若刚设置过 Key，重启终端并重新运行 streamlit，或直接在此临时填入。")
        _key = st.text_input("临时填入 DeepSeek API Key（仅本次会话）", type="password", key="api_key_input")
        if st.button("应用 Key 并重建智能体") and _key.strip():
            os.environ["DEEPSEEK_API_KEY"] = _key.strip()
            st.session_state.agent = StudyMateAgent(verbose=False)
            st.rerun()
    st.caption("也可在 StudyMate/.env 写入 DEEPSEEK_API_KEY=sk-... 永久生效（.env 已被 .gitignore 忽略）")

goal = st.text_input("输入学习目标", "学习第3章ReAct范式并出3道题检验我")
mode = st.selectbox(
    "执行模式",
    ["general", "normal", "quiz_only"],
    index=0,
    format_func=lambda m: {
        "general": "通用知识模式（先查课程资料；未收录自动联网检索学习）",
        "normal": "课程资料模式（仅依据课程资料，未收录时提示补充）",
        "quiz_only": "只出题（跳过讲解；未收录同样自动联网检索）",
    }.get(m, m),
)

with st.expander("📚 补充课程资料（可选：上传其他学科的 .txt / .md 文件，自动纳入检索）", expanded=False):
    uploads = st.file_uploader("选择课程资料文件（可多选）", type=["txt", "md"],
                               accept_multiple_files=True, key="materials_upload")
    if uploads:
        sig = [(f.name, len(f.getvalue())) for f in uploads]
        if st.session_state.get("upload_sig") != sig:
            mdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "course_materials")
            os.makedirs(mdir, exist_ok=True)
            for f in uploads:
                with open(os.path.join(mdir, os.path.basename(f.name)), "wb") as out:
                    out.write(f.getvalue())
            st.session_state.upload_sig = sig
            st.session_state.agent = StudyMateAgent(verbose=False)  # 重建 FAISS 索引
            st.success(f"已保存 {len(uploads)} 个资料文件并重建知识库索引，可直接提问该学科内容")

if st.button("开始学习"):
    st.session_state.seq += 1
    agent = st.session_state.agent
    with st.spinner("智能体正在检索资料、生成讲解与练习题..."):
        state = agent.run(goal, student_answers=None, mode=mode, interactive=True)
    stage = "awaiting" if state.get("awaiting_answers") else "done"
    st.session_state.task = {
        "seq": st.session_state.seq,
        "goal": goal,
        "mode": mode,
        "state": state,
        "logs": list(agent.logs),
        "stage": stage,
    }
    if stage == "done":
        save_run(goal, state["current"],
                 sum(1 for a in state["answers"] if a.get("correct")),
                 len(state["answers"]), True)

task = st.session_state.task
if not task:
    st.info("填写学习目标后点击「开始学习」：智能体会先检索资料、生成讲解与练习题，"
            "等你作答后再批改并反思——正确率由你的作答决定。")
else:
    state = task["state"]
    seq = task["seq"]

    source = state.get("source")
    if source == "web":
        web_refs = state.get("web_refs") or []
        st.info(f"🌐 课程知识库未收录该主题，已自动联网检索 {len(web_refs)} 条公开资料，"
                "并基于检索结果生成讲解与练习题。")
        links = "；".join(
            f"[{i}. {r.get('title', '')[:32]}]({r.get('url', '')})" if r.get("url") else f"{i}. {r.get('title', '')[:32]}"
            for i, r in enumerate(web_refs, 1)
        )
        st.markdown(f"**参考来源：** {links}")
        with st.expander("查看联网检索到的资料摘要", expanded=False):
            for i, r in enumerate(web_refs, 1):
                st.markdown(f"**{i}. {r.get('title', '')}** — {r.get('snippet', '')}")
                if r.get("url"):
                    st.caption(r["url"])
    elif source == "model":
        st.warning("未检索到课程资料，且联网检索不可用：以下内容由模型自身通用知识生成，非课程资料，仅供参考。")

    if state.get("explanation"):
        st.subheader("📖 知识点讲解")
        st.write(state["explanation"])

    if task["stage"] == "awaiting":
        questions = state.get("questions") or []
        st.subheader("📝 练习题（请作答）")
        for i, q in enumerate(questions, 1):
            st.markdown(f"**第 {i} 题：** {q.get('question', '')}")
        st.caption("你的答案会交给 answer_grader 逐题批改，每题按 0-100 分打分；本轮平均得分与是否需要补讲由它决定。")
        for i, q in enumerate(questions, 1):
            st.text_area(f"第 {i} 题作答", key=f"ans_{seq}_{i}", height=68,
                         placeholder="在这里写下你的答案…")
        if st.button("提交作答，批改并反思", type="primary"):
            answers = [str(st.session_state.get(f"ans_{seq}_{i}", "")).strip()
                       for i in range(1, len(questions) + 1)]
            agent = st.session_state.agent
            with st.spinner("正在批改你的作答并执行反思..."):
                state2 = agent.resume(state, answers)
            task.update({"state": state2, "logs": list(agent.logs), "stage": "done"})
            st.session_state.task = task
            save_run(task["goal"], state2["current"],
                     sum(1 for a in state2["answers"] if a.get("correct")),
                     len(state2["answers"]), True)
            st.rerun()
        with st.expander(f"执行过程（截至出题，共 {len(task['logs'])} 行）", expanded=False):
            st.code("\n".join(task["logs"]), language="text")
    else:
        questions = state.get("questions") or []
        if questions and state.get("answers"):
            st.subheader("✅ 批改与反馈")
            for i, a in enumerate(state["answers"], 1):
                try:
                    pts = max(0, min(100, int(round(float(a.get("score", 0))))))
                except (TypeError, ValueError):
                    pts = 0
                mark = "✅ 正确" if pts >= 85 else ("⚠️ 部分正确" if pts >= 60 else "❌ 错误")
                with st.expander(f"第 {i} 题 {mark}（得分 {pts}/100）", expanded=True):
                    st.markdown(f"**题目：** {a.get('question', '')}")
                    st.markdown(f"**你的作答：** {a.get('student', '') or '（未填写）'}")
                    st.markdown(f"**参考答案：** {a.get('reference_answer', '')}")
                    if a.get("feedback"):
                        st.markdown(f"**评语：** {a.get('feedback')}")
        st.subheader("📊 最终结果")
        st.success(state.get("result", ""))
        if state.get("weak_points"):
            st.warning("薄弱知识点：" + "、".join(state["weak_points"]) + "（已写入错题表，建议针对薄弱点补讲）")
        elif state.get("score") is not None:
            st.info(f"本轮平均得分 {state['score'] * 100:.0f} 分（{state['score']:.0%}）")

        with st.expander(f"执行过程（思考 / 行动 / 观察，共 {len(task['logs'])} 行）", expanded=False):
            st.code("\n".join(task["logs"]), language="text")
