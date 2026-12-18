# StudyMate —— 个性化课程学习规划与答疑智能体

面向《大语言模型与智能体系统》课程期末大作业的 AI Agent 应用系统。

## 功能
- 任务理解与目标澄清
- Plan-and-Solve 规划 + ReAct（思考/行动/观察）执行
- Reflection 反思：依据答题结果定位薄弱点、追加补讲与变式题
- 四个工具：knowledge_search（FAISS 检索课程资料）、web_search（课程资料未收录时联网检索公开资料并据此学习/出题）、quiz_generator（出题）、answer_grader（批改）
- 三种执行模式：通用知识模式（先查课程资料 → 未收录自动联网检索 → 联网不可用才回退模型自身知识并标注）、课程资料模式（仅依据课程资料，不编造）、只出题（跳过讲解）
- SQLite 持久化学习记录与错题；Streamlit 交互界面（两阶段：先出题，学生作答后再批改反思）

## 运行
```bash
pip install -r requirements.txt
python build_index.py           # 检查知识库索引
python tests/run_tests.py       # 跑 5 组测试，产出 runs/execution.log 与 runs/metrics.json
streamlit run app.py            # 启动 Web 界面
```

## 模型模式
- 配置环境变量 `DEEPSEEK_API_KEY`（或在 `StudyMate/.env` 写入 `DEEPSEEK_API_KEY=sk-...`，也可在网页左侧栏临时填入）后，`agent/llm.py` 自动切换为真实 DeepSeek-V3（OpenAI 兼容接口）。
- 未配置密钥时使用本地确定性模拟器（offline）：讲解为检索资料摘录、题目为基于资料要点生成的模板题，无网络也能完整跑通流程并产生真实执行日志。
  模拟器仅替代“模型生成文本”环节；工具调用（含真实联网检索）、状态机、检索、数据库写入均为真实执行的代码。

## 目录
- `agent/`：状态定义、可插拔 LLM、状态机
- `tools/`：三个工具的实现与注册表
- `data/course_materials/`：课程资料（可替换为真实课件）
- `storage/`：SQLite 存储
- `tests/`：测试脚本；`runs/`：真实运行日志与指标
