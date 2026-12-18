"""StudyMate Streamlit 交互界面。运行：streamlit run app.py"""
import sys
import os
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

goal = st.text_input("输入学习目标", "学习第3章ReAct范式并出3道题检验我")
mode = st.selectbox("执行模式", ["normal", "quiz_only"], index=0)
answers_text = st.text_area("作答（每行一题，留空则使用示例答案）", "")
if st.button("开始学习"):
    answers = [a.strip() for a in answers_text.splitlines() if a.strip()] or None
    with st.spinner("智能体正在规划与执行..."):
        state = st.session_state.agent.run(goal, student_answers=answers, mode=mode)
    st.subheader("执行过程（思考 / 行动 / 观察）")
    st.code("\n".join(st.session_state.agent.logs), language="text")
    st.subheader("最终结果")
    st.write(state["result"])
    if state.get("weak_points"):
        st.warning("薄弱知识点：" + "、".join(state["weak_points"]))
    save_run(goal, state["current"], sum(int(a.get("score", 0)) for a in state["answers"]),
             len(state["answers"]), True)
