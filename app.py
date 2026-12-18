"""StudyMate Streamlit 交互界面。运行：streamlit run app.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import streamlit as st

from agent.graph import StudyMateAgent
from storage.db import init_db, save_run

init_db()
st.set_page_config(page_title="StudyMate 学习助手", page_icon="📚")
st.title("📚 StudyMate —— 个性化课程学习规划与答疑助手")
st.caption("ReAct + Reflection 智能体 · 知识库检索 / 出题 / 批改")

if "agent" not in st.session_state:
    st.session_state.agent = StudyMateAgent(verbose=False)
if "last" not in st.session_state:
    st.session_state.last = None

goal = st.text_input("输入学习目标", "学习第3章ReAct范式并出3道题检验我")
mode = st.selectbox(
    "执行模式",
    ["normal", "quiz_only"],
    index=0,
    format_func=lambda m: "正常（讲解 + 出题 + 批改 + 反思）" if m == "normal" else "只出题（跳过讲解）",
)
answers_text = st.text_area(
    "作答（每行一题，留空则使用内置示例答案）",
    "",
    placeholder="可先运行一次拿到题目，再按题号顺序每行填写一题答案重新运行；留空则由内置示例答案自动作答。",
)
if st.button("开始学习"):
    answers = [a.strip() for a in answers_text.splitlines() if a.strip()] or None
    agent = st.session_state.agent
    with st.spinner("智能体正在规划与执行..."):
        state = agent.run(goal, student_answers=answers, mode=mode)
    # 结果保存在会话中，页面重绘时不丢失
    st.session_state.last = {"goal": goal, "mode": mode, "state": state, "logs": list(agent.logs)}
    save_run(goal, state["current"], sum(int(a.get("score", 0)) for a in state["answers"]),
             len(state["answers"]), True)

last = st.session_state.last
if last:
    state, logs = last["state"], last["logs"]

    st.subheader("执行过程（思考 / 行动 / 观察）")
    with st.expander(f"展开查看完整执行日志（共 {len(logs)} 行）", expanded=False):
        st.code("\n".join(logs), language="text")

    st.subheader("📝 生成的练习题")
    questions = state.get("questions") or []
    if questions:
        for i, q in enumerate(questions, 1):
            st.markdown(f"**第 {i} 题：** {q.get('question', '')}")
    else:
        st.info("本次未生成题目（目标被判定为需要澄清，或工具异常已降级）。")

    if state.get("explanation"):
        st.subheader("📖 知识点讲解")
        st.write(state["explanation"])

    st.subheader("✅ 批改与反馈")
    answers = state.get("answers") or []
    if answers:
        for i, a in enumerate(answers, 1):
            mark = "✅ 正确" if a.get("correct") else "❌ 错误"
            with st.expander(f"第 {i} 题 {mark}（得分 {a.get('score', 0)}）", expanded=True):
                st.markdown(f"**题目：** {a.get('question', '')}")
                st.markdown(f"**你的作答：** {a.get('student', '')}")
                st.markdown(f"**参考答案：** {a.get('reference_answer', '')}")
                if a.get("feedback"):
                    st.markdown(f"**评语：** {a.get('feedback')}")
    else:
        st.write("本次没有进入批改环节。")

    st.subheader("📊 最终结果")
    st.success(state.get("result", ""))
    if state.get("weak_points"):
        st.warning("薄弱知识点：" + "、".join(state["weak_points"]) + "（已写入错题表，可针对薄弱点补讲）")
    elif state.get("score") is not None:
        st.info(f"本轮正确率 {state['score']:.0%}")
