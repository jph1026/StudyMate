# -*- coding: utf-8 -*-
"""Generate a silent demo video for StudyMate using REAL runtime artifacts.
All text below comes from runs/execution.log and runs/metrics.json produced by
python tests/run_tests.py under DeepSeek-V3 real API mode. No fabricated data.
"""
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
FPS = 12
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_MONO = r"C:\Windows\Fonts\consola.ttf"

BG = (15, 23, 36)
PANEL = (24, 35, 53)
CYAN = (77, 208, 225)
GREEN = (102, 187, 106)
ORANGE = (255, 167, 89)
YELLOW = (255, 214, 102)
BLUE = (130, 176, 255)
WHITE = (230, 236, 243)
GREY = (150, 165, 185)
RED = (239, 83, 80)

f_title = ImageFont.truetype(FONT_BOLD, 46)
f_h2 = ImageFont.truetype(FONT_BOLD, 30)
f_body = ImageFont.truetype(FONT_PATH, 24)
f_small = ImageFont.truetype(FONT_PATH, 19)
f_mono = ImageFont.truetype(FONT_MONO, 20)
f_mono_s = ImageFont.truetype(FONT_MONO, 17)
f_big = ImageFont.truetype(FONT_BOLD, 60)


def new_slide():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 6], fill=CYAN)
    return img, d


def wrap(text, font, maxw):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        t = cur + ch
        if d0.textlength(t, font=font) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = ch
    if cur:
        lines.append(cur)
    return lines


d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))


def header(img, d, kicker, title):
    d.text((60, 34), kicker, font=f_small, fill=CYAN)
    d.text((60, 62), title, font=f_h2, fill=WHITE)
    d.line([60, 108, W - 60, 108], fill=PANEL, width=2)


def footer(d, idx, total):
    d.text((60, H - 40), "StudyMate  |  ReAct + Reflection  |  四工具 · 两阶段交互 · 百分制批改", font=f_small, fill=GREY)
    d.text((W - 130, H - 40), f"{idx:02d}/{total:02d}", font=f_small, fill=GREY)


frames = []


def add(img, hold=1.0):
    frames.append((img, max(1, int(round(hold * FPS)))))


TOTAL = 10

# ---------- Scene 1: cover ----------
img, d = new_slide()
d.rectangle([0, 0, W, H], fill=BG)
d.rectangle([70, 130, 76, 490], fill=CYAN)
d.text((110, 148), "StudyMate", font=f_big, fill=CYAN)
d.text((112, 228), "个性化课程学习规划与答疑智能体", font=f_h2, fill=WHITE)
d.text((112, 290), "大语言模型与智能体系统课程实践项目", font=f_body, fill=GREY)
tags = [
    ("范式", "ReAct + Reflection（Plan-and-Solve 混合规划）"),
    ("工具", "knowledge_search / web_search / quiz_generator / answer_grader"),
    ("交互", "两阶段作答：出题后暂停等待学生作答 → resume 批改与反思"),
    ("评分", "每题百分制（0—100）· 空白作答判 0 · 平均分与薄弱点反思"),
    ("技术", "Python + DeepSeek-V3 + FAISS + SQLite + Streamlit"),
]
y = 345
for k, v in tags:
    d.text((112, y), k, font=f_small, fill=YELLOW)
    d.text((190, y), v, font=f_small, fill=WHITE)
    y += 38
add(img, 12.0)

# ---------- Scene 2: overview ----------
img, d = new_slide()
header(img, d, "01  项目概述", "面向课程学习的多步骤智能体")
items = [
    ("场景", "大学生学新课时路径不清、答疑不及时、掌握程度缺乏检验"),
    ("规划", "Plan-and-Solve 拆解目标 + ReAct（思考/行动/观察）逐步执行"),
    ("工具1", "knowledge_search：FAISS 检索课程资料片段（11 个文本块）"),
    ("工具2", "web_search：知识库未收录时联网检索公开资料并据此学习"),
    ("工具3", "quiz_generator：按知识点与资料生成 3 道练习题与参考答案"),
    ("工具4", "answer_grader：每题按 0—100 分五档评分，空白作答直接判 0"),
    ("交互", "支持任意学科主题；网页可上传 .txt/.md 课程资料重建索引"),
]
y = 126
for k, v in items:
    d.rounded_rectangle([60, y - 4, 198, y + 38], radius=8, fill=PANEL)
    d.text((78, y + 2), k, font=f_small, fill=YELLOW)
    for j, ln in enumerate(wrap(v, f_small, W - 290)[:2]):
        d.text((220, y + j * 26), ln, font=f_small, fill=WHITE)
    y += 74
footer(d, 2, TOTAL)
add(img, 14.0)

# ---------- Scene 3: architecture ----------
img, d = new_slide()
header(img, d, "02  系统架构", "五层架构 · 状态机驱动")
layers = [
    ("用户交互层", "Streamlit 两阶段界面：目标/模式/资料上传 / 作答区 / 批改与日志", CYAN),
    ("Agent 核心层", "状态机（支持暂停与恢复）：任务理解 / 规划 / 工具调度 / 反思", YELLOW),
    ("大语言模型层", "DeepSeek-V3：计划 / 讲解 / 出题 / 百分制批改 / 反思判定", GREEN),
    ("工具层", "knowledge_search / web_search / quiz_generator / answer_grader", BLUE),
    ("数据存储层", "FAISS 向量库（11 文本块）+ SQLite（运行记录 / 错题）", ORANGE),
]
y = 140
for name, desc, col in layers:
    d.rounded_rectangle([60, y, W - 60, y + 74], radius=10, fill=PANEL)
    d.rectangle([60, y, 68, y + 74], fill=col)
    d.text((86, y + 12), name, font=f_h2, fill=col)
    d.text((86, y + 44), desc, font=f_small, fill=WHITE)
    y += 90
footer(d, 3, TOTAL)
add(img, 12.0)

# ---------- Scene 4: workflow ----------
img, d = new_slide()
header(img, d, "03  工作流程", "从用户输入到百分制反馈的完整流程")
steps = [
    "① 用户输入目标并选择模式（通用知识 / 课程资料 / 只出题）",
    "② 任务理解：抽取主题与约束，信息不足时请求澄清",
    "③ 任务规划：拆解为检索→讲解→出题→批改→反思",
    "④ 思考 Thought：依据状态推理下一步动作",
    "⑤ 行动 Action：调用工具并传入结构化参数",
    "⑥ 观察 Observation：结果写入状态，异常重试或降级",
    "⑦ 交互暂停：出题后等待学生逐题作答，提交后 resume",
    "⑧ 反思 Reflection：百分制平均分<80 记薄弱点，否则达标",
]
y = 132
for s in steps:
    d.text((70, y), s, font=f_body, fill=WHITE)
    y += 62
footer(d, 4, TOTAL)
add(img, 13.0)

# ---------- Scene 5: task input ----------
img, d = new_slide()
header(img, d, "04  核心功能演示", "典型任务输入（真实日志）")
d.rounded_rectangle([80, 160, W - 80, 300], radius=14, fill=PANEL, outline=CYAN, width=2)
d.text((110, 182), "用户输入（课程资料模式）", font=f_body, fill=YELLOW)
d.text((110, 226), "帮我学习第 3 章的 ReAct 范式，学完后出 3 道题检验我", font=f_h2, fill=WHITE)
d.text((80, 340), "Agent 生成的执行计划（PLAN，4 步）：", font=f_body, fill=CYAN)
plans = [
    "1. 检索课程资料：定位第3章 ReAct 范式的教材、讲义与示例",
    "2. 讲解知识点：按定义—推理行动交替机制—工具观察反馈讲解",
    "3. 生成练习题：围绕 ReAct 范式设计 3 道简答题并附参考答案",
    "4. 批改作答并反思：逐题批改、总结薄弱点并给出复习建议",
]
y = 390
for p in plans:
    d.text((100, y), p, font=f_small, fill=WHITE)
    y += 46
footer(d, 5, TOTAL)
add(img, 10.0)

# ---------- Scene 6: ReAct execution (progressive) ----------
log_lines = [
    ("[THOUGHT]", "讲解需依据课程资料，先检索知识库", YELLOW),
    ("[ACTION]", "knowledge_search(query='ReAct', top_k=3)", CYAN),
    ("[OBSERVATION]", "返回 1 条片段，最高相似度 0.837", GREEN),
    ("[THOUGHT]", "已获得资料片段，据此生成讲解", YELLOW),
    ("[ACTION]", "llm.explain", CYAN),
    ("[OBSERVATION]", "讲解约 746 字", GREEN),
    ("[THOUGHT]", "讲解完成，生成练习题巩固", YELLOW),
    ("[ACTION]", "quiz_generator(topic='ReAct', num=3)", CYAN),
    ("[OBSERVATION]", "生成 3 道题", GREEN),
    ("[ACTION]", "answer_grader(question='ReAct 框架的核心思想是什么...')", CYAN),
    ("[OBSERVATION]", "correct=True, score=100/100", GREEN),
    ("[ACTION]", "answer_grader(question='在 ReAct 的典型执行流程中...')", CYAN),
    ("[OBSERVATION]", "correct=True, score=100/100", GREEN),
    ("[ACTION]", "answer_grader(question='与仅依赖模型内部知识的推理方式相...')", CYAN),
    ("[OBSERVATION]", "correct=True, score=100/100", GREEN),
    ("[OBSERVATION]", "本轮平均得分 300/300 = 100%（3/3 题达到 60 分及格线）", GREEN),
    ("[REFLECT]", "判定 pass=True，本轮百分制平均分为 100，达到平均分≥80 的掌握标准", ORANGE),
    ("[FINISH]", "完成，平均得分 100 分（100%）", BLUE),
]
for n in range(1, len(log_lines) + 1):
    img, d = new_slide()
    header(img, d, "05  ReAct 执行过程", "真实运行日志 · 思考—行动—观察循环（逐行动画）")
    y = 122
    for tag, txt, col in log_lines[:n]:
        d.text((60, y), tag, font=f_mono_s, fill=col)
        d.text((205, y), txt, font=f_small, fill=WHITE)
        y += 29
    footer(d, 6, TOTAL)
    add(img, 4.6 if n < len(log_lines) else 7.5)

# ---------- Scene 7: two-stage interaction ----------
img, d = new_slide()
header(img, d, "06  两阶段交互与百分制批改", "题目生成后暂停 · 学生作答 · resume 批改与反思")
panels = [
    (CYAN, "阶段一：开始学习（暂停等待）", [
        "智能体完成检索、讲解与出题（3 道简答题）",
        "状态 awaiting_answers=True，流程暂停，界面展示每题作答框",
        "正确率完全由学生本人提交的答案决定",
    ]),
    (YELLOW, "阶段二：提交作答（resume）", [
        "学生逐题填写后点击“提交作答，批改并反思”",
        "Agent 从断点恢复，逐题调用 answer_grader",
        "每题按 0—100 分评分：≥85 正确 / 60—84 部分正确 / <60 错误",
    ]),
    (GREEN, "真实结果（典型任务日志）", [
        "3 题均 correct=True, score=100/100",
        "本轮平均得分 300/300 = 100%（3/3 题达到 60 分及格线）",
        "[REFLECT] pass=True → [FINISH] 完成，平均得分 100 分（100%）",
    ]),
]
y = 128
for col, t1, lines in panels:
    d.rounded_rectangle([60, y, W - 60, y + 152], radius=10, fill=PANEL)
    d.rectangle([60, y, 68, y + 152], fill=col)
    d.text((88, y + 12), t1, font=f_body, fill=col)
    for j, ln in enumerate(lines):
        d.text((88, y + 50 + j * 30), ln, font=f_small, fill=WHITE)
    y += 168
footer(d, 7, TOTAL)
add(img, 15.0)

# ---------- Scene 8: reflection & exception ----------
img, d = new_slide()
header(img, d, "07  反思与异常处理", "Reflection 与降级机制（真实日志）")
blocks = [
    (GREEN, "高正确率场景（T01 / T02）",
     "4 步完成，3/3 题每题 100 分；[REFLECT] pass=True，不追加子任务"),
    (ORANGE, "低正确率场景（T05，只出题）",
     "3/3 题得 0 分（0/300）；[REFLECT] pass=False → 追加补讲并写入 SQLite 错题表，共 5 步"),
    (BLUE, "信息缺失场景（T03）",
     "意图识别为 need_clarify，发起 ask_clarification 主动追问"),
    (RED, "工具失败场景（T04，注入 ConnectionError）",
     "knowledge_search 连续 2 次抛错，捕获并降级：跳过讲解/出题/批改，不编造内容"),
]
y = 130
for col, t1, t2 in blocks:
    d.rounded_rectangle([60, y, W - 60, y + 110], radius=10, fill=PANEL)
    d.rectangle([60, y, 68, y + 110], fill=col)
    d.text((88, y + 12), t1, font=f_body, fill=col)
    for j, ln in enumerate(wrap(t2, f_small, W - 190)[:2]):
        d.text((88, y + 50 + j * 26), ln, font=f_small, fill=WHITE)
    y += 126
footer(d, 8, TOTAL)
add(img, 14.0)

# ---------- Scene 9: test cases + metrics ----------
img, d = new_slide()
header(img, d, "08  测试与指标", "DeepSeek-V3 真实接口模式 · 5 组用例（runs/metrics.json）")
cols = [66, 180, 430, 630, 860, 1130]
rows = [
    ("ID", "场景", "输入摘要", "预期", "实际结果", "结论"),
    ("T01", "正常任务", "学ReAct并出3题", "讲解+出题+批改", "4步 3/3 每题100分", "通过"),
    ("T02", "多步骤任务", "第2-4章计划自测", "按序执行", "4步 3/3 每题100分", "通过"),
    ("T03", "信息缺失", "帮我复习一下", "主动澄清", "触发澄清", "通过"),
    ("T04", "工具失败", "注入检索连接异常", "捕获重试降级", "抛错后降级不编造", "通过"),
    ("T05", "需求变更", "只出题不讲解", "跳过讲解", "0/3（0分）触发补讲", "通过"),
]
y = 126
for ri, row in enumerate(rows):
    col = CYAN if ri == 0 else WHITE
    if ri == 0:
        d.rectangle([60, y - 4, W - 60, y + 40], fill=PANEL)
    for ci, val in enumerate(row):
        font = f_small if ci in (2, 3, 4) else f_body
        d.text((cols[ci], y), val, font=font, fill=(GREEN if val == "通过" else col))
    y += 50
d.line([60, y + 4, W - 60, y + 4], fill=PANEL, width=2)
metrics = [
    ("任务完成率", "100%（5/5）"),
    ("工具调用成功率", "94%（17/18）"),
    ("结果准确性", "67%（6/9）"),
    ("平均执行时间", "约 5.092 秒"),
]
x = 66
for k, v in metrics:
    d.text((x, y + 26), k, font=f_small, fill=GREY)
    d.text((x, y + 56), v, font=f_h2, fill=YELLOW)
    x += 300
d.text((66, y + 118), "真实接口 26 次调用 · 回退 0 次 · tokens 合计 8695（model=deepseek-flash）", font=f_small, fill=GREY)
footer(d, 9, TOTAL)
add(img, 16.0)

# ---------- Scene 10: ending ----------
img, d = new_slide()
d.rectangle([0, 0, W, H], fill=BG)
d.text((60, 108), "项目已完成", font=f_big, fill=GREEN)
d.text((64, 196), "任务理解 · 规划 · 知识库/联网检索 · 出题 · 两阶段作答 · 百分制批改 · 反思", font=f_body, fill=WHITE)
d.text((64, 242), "全部功能经 DeepSeek-V3 真实接口运行验证，素材均取自 runs/execution.log 与 metrics.json", font=f_small, fill=GREY)
d.line([60, 310, W - 60, 310], fill=PANEL, width=2)
d.text((60, 350), "项目代码仓库", font=f_h2, fill=CYAN)
d.text((60, 405), "https://github.com/jph1026/StudyMate.git", font=f_mono, fill=WHITE)
d.text((60, 485), "感谢观看", font=f_h2, fill=YELLOW)
d.text((60, 545), "设计报告 · 测试报告 · 演示视频 · 项目源代码（四份提交物已同步当前版本）", font=f_small, fill=GREY)
footer(d, 10, TOTAL)
add(img, 10.0)

# ---------- write video via rawvideo pipe -> ffmpeg ----------
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "StudyMate_demo.mp4")
FFMPEG = r"C:\Users\jph\AppData\Roaming\bilibili\ffmpeg\ffmpeg.exe"
cmd = [
    FFMPEG, "-y",
    "-f", "rawvideo", "-vcodec", "rawvideo",
    "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
    "-i", "-",
    "-an",
    "-c:v", "libx264", "-preset", "fast", "-crf", "20",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    OUT,
]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE)
total_frames = sum(h for _, h in frames)
done = 0
for im, hold in frames:
    raw = im.tobytes()
    for _ in range(hold):
        proc.stdin.write(raw)
        done += 1
proc.stdin.close()
stderr = proc.stderr.read().decode("utf-8", "ignore")
rc = proc.wait()
if rc != 0:
    print("FFMPEG_ERROR:")
    print(stderr[-2000:])
    raise SystemExit(1)
print("VIDEO_WRITTEN:", OUT)
print("frames:", done, "fps:", FPS, "duration_sec:", round(done / FPS, 1))
