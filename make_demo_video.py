# -*- coding: utf-8 -*-
"""Generate a silent demo video for StudyMate using REAL runtime artifacts.
All text below comes from runs/execution.log and runs/metrics.json produced by
python tests/run_tests.py under DeepSeek-V3 real API mode. No fabricated data.
"""
import os
import subprocess
import numpy as np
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


# global draw for measuring wrap
d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))


def header(img, d, kicker, title):
    d.text((60, 34), kicker, font=f_small, fill=CYAN)
    d.text((60, 62), title, font=f_h2, fill=WHITE)
    d.line([60, 108, W - 60, 108], fill=PANEL, width=2)


def footer(d, idx, total):
    d.text((60, H - 40), "StudyMate  |  ReAct + Reflection  |  DeepSeek-V3 真实接口模式", font=f_small, fill=GREY)
    d.text((W - 130, H - 40), f"{idx:02d}/{total:02d}", font=f_small, fill=GREY)


frames = []  # list of (PIL image, hold_frames)


def add(img, hold=1.0):
    frames.append((img, max(1, int(round(hold * FPS)))))


# ---------- Scene 1: cover ----------
img, d = new_slide()
d.rectangle([0, 0, W, H], fill=BG)
d.rectangle([70, 150, 76, 470], fill=CYAN)
d.text((110, 170), "StudyMate", font=f_big, fill=CYAN)
d.text((112, 250), "个性化课程学习规划与答疑智能体", font=f_h2, fill=WHITE)
d.text((112, 315), "大语言模型与智能体系统课程实践项目", font=f_body, fill=GREY)
tags = [
    ("范式", "ReAct + Reflection（Plan-and-Solve 混合规划）"),
    ("工具", "knowledge_search  /  quiz_generator  /  answer_grader"),
    ("技术", "Python + LangGraph + DeepSeek-V3 + FAISS + SQLite + Streamlit"),
]
y = 400
for k, v in tags:
    d.text((112, y), k, font=f_body, fill=YELLOW)
    d.text((190, y), v, font=f_body, fill=WHITE)
    y += 46
add(img, 10.0)

# ---------- Scene 2: overview ----------
img, d = new_slide()
header(img, d, "01  项目概述", "面向课程学习的多步骤智能体")
items = [
    ("场景", "大学生学新课时路径不清、答疑不及时、掌握程度缺乏检验"),
    ("目标", "规划—讲解—测评—反思 一体化闭环，动态修正学习计划"),
    ("工具1", "knowledge_search：FAISS 语义检索课程资料，讲解有据可依"),
    ("工具2", "quiz_generator：按知识点自动生成练习题与参考答案"),
    ("工具3", "answer_grader：作答评分与错因分析，驱动反思"),
]
y = 140
for k, v in items:
    d.rounded_rectangle([60, y - 6, 200, y + 38], radius=8, fill=PANEL)
    d.text((78, y), k, font=f_body, fill=YELLOW)
    for j, ln in enumerate(wrap(v, f_body, W - 290)):
        d.text((220, y + j * 30), ln, font=f_body, fill=WHITE)
    y += 82
footer(d, 2, 9)
add(img, 11.0)

# ---------- Scene 3: architecture ----------
img, d = new_slide()
header(img, d, "02  系统架构", "五层架构 · 状态机驱动")
layers = [
    ("用户交互层", "Streamlit 对话界面：目标输入 / 执行过程 / 结果展示", CYAN),
    ("Agent 核心层", "LangGraph 状态机：任务理解 / 规划 / 工具调度 / 反思", YELLOW),
    ("大语言模型层", "DeepSeek-V3：语义理解 / 计划生成 / 讲解 / 反思判定", GREEN),
    ("工具层", "knowledge_search  /  quiz_generator  /  answer_grader", BLUE),
    ("数据存储层", "FAISS 向量库（11 文本块）+ SQLite（运行记录 / 错题）", ORANGE),
]
y = 140
for name, desc, col in layers:
    d.rounded_rectangle([60, y, W - 60, y + 74], radius=10, fill=PANEL)
    d.rectangle([60, y, 68, y + 74], fill=col)
    d.text((86, y + 12), name, font=f_h2, fill=col)
    d.text((86, y + 44), desc, font=f_small, fill=WHITE)
    y += 90
footer(d, 3, 9)
add(img, 11.0)

# ---------- Scene 4: workflow ----------
img, d = new_slide()
header(img, d, "03  工作流程", "从用户输入到最终结果的完整流程")
steps = [
    "① 用户输入目标：帮我学习第3章ReAct范式并出3道题",
    "② 任务理解：抽取章节、任务类型、难度与约束",
    "③ 任务规划：拆解为检索→讲解→出题→批改→反思",
    "④ 思考 Thought：依据状态推理下一步动作",
    "⑤ 行动 Action：调用工具并传入结构化参数",
    "⑥ 观察 Observation：结果写入状态，空结果触发降级",
    "⑦ 反思 Reflection：判断正确率，追加补讲与变式题",
    "⑧ 输出：汇总计划 / 讲解 / 测评 / 建议并持久化",
]
y = 132
for s in steps:
    d.text((70, y), s, font=f_body, fill=WHITE)
    y += 62
footer(d, 4, 9)
add(img, 12.0)

# ---------- Scene 5: task input ----------
img, d = new_slide()
header(img, d, "04  核心功能演示", "典型任务输入")
d.rounded_rectangle([80, 170, W - 80, 300], radius=14, fill=PANEL, outline=CYAN, width=2)
d.text((110, 195), "用户输入", font=f_body, fill=YELLOW)
d.text((110, 232), "帮我学习第 3 章的 ReAct 范式，学完后出 3 道题检验我", font=f_h2, fill=WHITE)
d.text((80, 340), "Agent 生成的执行计划（PLAN）：", font=f_body, fill=CYAN)
plans = [
    "1. 检索课程资料：定位第3章中关于ReAct范式的课程资料与核心内容",
    "2. 讲解知识点：系统讲解ReAct范式的原理、流程与关键要点",
    "3. 生成练习题：围绕ReAct范式生成3道检验题",
    "4. 批改作答并反思：批改3道作答并给出反思与改进建议",
]
y = 388
for p in plans:
    d.text((100, y), p, font=f_small, fill=WHITE)
    y += 44
footer(d, 5, 9)
add(img, 10.0)

# ---------- Scene 6: ReAct execution (progressive) ----------
log_lines = [
    ("[THOUGHT]", "讲解需依据课程资料，先检索知识库", YELLOW),
    ("[ACTION]", "knowledge_search(query='ReAct', top_k=3)", CYAN),
    ("[OBSERVATION]", "返回 2 条片段，最高相似度 0.791", GREEN),
    ("[THOUGHT]", "已获得资料片段，据此生成讲解", YELLOW),
    ("[ACTION]", "llm.explain", CYAN),
    ("[OBSERVATION]", "讲解约 307 字", GREEN),
    ("[THOUGHT]", "讲解完成，生成练习题巩固", YELLOW),
    ("[ACTION]", "quiz_generator(topic='ReAct', num=3)", CYAN),
    ("[OBSERVATION]", "生成 3 道题", GREEN),
    ("[ACTION]", "answer_grader(question='ReAct 范式包含哪三个核心步...')", CYAN),
    ("[OBSERVATION]", "correct=True, score=1", GREEN),
    ("[ACTION]", "answer_grader(question='在 ReAct 中，Observ...')", CYAN),
    ("[OBSERVATION]", "correct=True, score=1", GREEN),
    ("[ACTION]", "answer_grader(question='请简述 ReAct 智能体完成一...')", CYAN),
    ("[OBSERVATION]", "correct=True, score=1", GREEN),
    ("[OBSERVATION]", "本轮正确率 100% (3/3)", GREEN),
    ("[REFLECT]", "判定 pass=True，达到掌握标准", ORANGE),
    ("[FINISH]", "完成，正确率 100%", BLUE),
]
for n in range(1, len(log_lines) + 1):
    img, d = new_slide()
    header(img, d, "05  ReAct 执行过程", "真实运行日志 · 思考—行动—观察循环（逐行动画）")
    y = 126
    for tag, txt, col in log_lines[:n]:
        d.text((60, y), tag, font=f_mono_s, fill=col)
        d.text((205, y), txt, font=f_small, fill=WHITE)  # 微软雅黑支持中文
        y += 30
    footer(d, 6, 9)
    add(img, 5.2 if n < len(log_lines) else 7.0)

# ---------- Scene 7: reflection & degradation ----------
img, d = new_slide()
header(img, d, "06  反思与异常处理", "Reflection 与降级机制（真实日志）")
blocks = [
    (GREEN, "高正确率场景（T01/T02，3/3）",
     "[REFLECT] 判定 pass=True → 不追加子任务，4 步完成"),
    (ORANGE, "低正确率场景（T05，0/3）",
     "[REFLECT] 判定 pass=False → 追加补讲子任务，写入 SQLite 错题表，增至 5 步"),
    (BLUE, "信息缺失场景（T03）",
     "意图识别为 need_clarify，主动发起 ask_clarification，不臆测"),
    (RED, "工具失败场景（T04，检索 xyzzy）",
     "检索为空（阈值 0.3）→ 提示“资料中未找到”并降级，不编造内容"),
]
y = 138
for col, t1, t2 in blocks:
    d.rounded_rectangle([60, y, W - 60, y + 112], radius=10, fill=PANEL)
    d.rectangle([60, y, 68, y + 112], fill=col)
    d.text((88, y + 14), t1, font=f_body, fill=col)
    for j, ln in enumerate(wrap(t2, f_small, W - 180)):
        d.text((88, y + 52 + j * 26), ln, font=f_small, fill=WHITE)
    y += 128
footer(d, 7, 9)
add(img, 13.0)

# ---------- Scene 8: test cases + metrics ----------
img, d = new_slide()
header(img, d, "07  测试与指标", "DeepSeek-V3 真实接口模式 · 5 组用例")
cols = [70, 200, 470, 700, 980, 1130]
rows = [
    ("ID", "场景", "输入摘要", "预期", "实际结果", "结论"),
    ("T01", "正常任务", "学ReAct并出3题", "讲解+出题+批改", "3/3 正确", "通过"),
    ("T02", "多步骤任务", "第2-4章计划自测", "按序执行", "10步 9/9 正确", "通过"),
    ("T03", "信息缺失", "帮我复习一下", "主动澄清", "触发澄清", "通过"),
    ("T04", "工具失败", "注入检索连接异常", "捕获重试降级", "抛错后降级", "通过"),
    ("T05", "需求变更", "只出题不讲解", "更新计划", "0/3 触发补讲", "通过"),
]
y = 128
for ri, row in enumerate(rows):
    col = CYAN if ri == 0 else WHITE
    if ri == 0:
        d.rectangle([60, y - 4, W - 60, y + 40], fill=PANEL)
    for ci, val in enumerate(row):
        font = f_small if ci in (2, 3, 4) else f_body
        d.text((cols[ci], y), val, font=font, fill=(GREEN if val == "通过" else col))
    y += 52
d.line([60, y + 4, W - 60, y + 4], fill=PANEL, width=2)
metrics = [
    ("任务完成率", "100%（5/5）"),
    ("工具调用成功率", "约 96%（27/28）"),
    ("结果准确性", "80%（12/15）"),
    ("平均执行时间", "约 7.385 秒"),
]
x = 70
for k, v in metrics:
    d.text((x, y + 24), k, font=f_small, fill=GREY)
    d.text((x, y + 52), v, font=f_h2, fill=YELLOW)
    x += 290
footer(d, 8, 9)
add(img, 15.0)

# ---------- Scene 9: ending ----------
img, d = new_slide()
d.rectangle([0, 0, W, H], fill=BG)
d.text((60, 120), "项目已完成", font=f_big, fill=GREEN)
d.text((64, 210), "任务理解 · 任务规划 · 知识检索讲解 · 练习生成 · 作答批改 · 反思修订", font=f_body, fill=WHITE)
d.text((64, 255), "全部功能经真实运行验证，满足多步骤任务 / 工具调用 / 反思闭环等技术要求", font=f_body, fill=GREY)
d.line([60, 320, W - 60, 320], fill=PANEL, width=2)
d.text((60, 360), "项目代码仓库", font=f_h2, fill=CYAN)
d.text((60, 415), "https://github.com/jph1026/StudyMate.git", font=f_mono, fill=WHITE)
d.text((60, 500), "感谢观看", font=f_h2, fill=YELLOW)
d.text((60, 560), "素材来源：runs/execution.log 与 runs/metrics.json（真实运行产物）", font=f_small, fill=GREY)
footer(d, 9, 9)
add(img, 10.0)

# ---------- write video via rawvideo pipe -> ffmpeg (no imageio-ffmpeg needed) ----------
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
    raw = im.tobytes()  # rgb24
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
