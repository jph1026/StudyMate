# StudyMate —— 个性化课程学习规划与答疑智能体

面向《大语言模型与智能体系统》课程期末大作业的 AI Agent 应用系统。

## 功能
- 任务理解与目标澄清
- Plan-and-Solve 规划 + ReAct（思考/行动/观察）执行
- Reflection 反思：依据百分制平均分定位薄弱点、追加补讲并写入错题表
- 四个工具：knowledge_search（FAISS 检索课程资料）、web_search（课程资料未收录时联网检索公开资料并据此学习/出题，必应中文 + 360 搜索）、quiz_generator（出题）、answer_grader（百分制批改，0–100 分，空白作答直接判 0）
- 三种执行模式：通用知识模式（先查课程资料 → 未收录自动联网检索 → 联网不可用才回退模型自身知识并标注）、课程资料模式（仅依据课程资料，不编造）、只出题（跳过讲解）
- 支持任意学科主题；网页可上传 .txt/.md 课程资料并自动重建 FAISS 索引
- 两阶段交互界面（Streamlit）：先展示讲解与题目并暂停，学生逐题作答提交后由 answer_grader 批改、计算平均分并反思；每题显示 0–100 分、分档标记（≥85 正确 / 60–84 部分正确 / <60 错误）与评语
- SQLite 持久化学习记录与错题

## 运行
```bash
pip install -r requirements.txt
python build_index.py           # 检查知识库索引
python tests/run_tests.py       # 跑 5 组测试，产出 runs/execution.log 与 runs/metrics.json
streamlit run app.py            # 启动 Web 界面
```

## 模型模式
- 配置环境变量 `DEEPSEEK_API_KEY`（或在 `StudyMate/.env` 写入 `DEEPSEEK_API_KEY=sk-...`，也可在网页左侧栏临时填入；程序会自动读取 Windows 用户级/系统级环境变量）后，`agent/llm.py` 自动切换为真实 DeepSeek-V3（OpenAI 兼容接口），每次调用在日志中记录 model / response id / usage tokens / 耗时。
- 未配置密钥时使用本地确定性模拟器（offline）：讲解为检索资料摘录、题目为基于资料要点生成的模板题，无网络也能完整跑通流程并产生真实执行日志。
  模拟器仅替代“模型生成文本”环节；工具调用（含真实联网检索）、状态机、检索、数据库写入均为真实执行的代码。

## 目录
- `agent/`：状态定义、可插拔 LLM、状态机（两阶段暂停/恢复）
- `tools/`：四个工具的实现与注册表（`impl.py` 检索/出题/批改，`web.py` 联网检索）
- `data/course_materials/`：课程资料（可替换为真实课件，或在网页上传）
- `storage/`：SQLite 存储
- `tests/`：测试脚本；`runs/`：真实运行日志、指标与演示视频
