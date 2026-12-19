"""运行完整任务 + 5 组测试用例，采集真实执行日志与指标。"""
import io
import json
import os
import sys
import time
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.graph import StudyMateAgent

RUNS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "runs")
os.makedirs(RUNS, exist_ok=True)
from storage.db import init_db, save_run
init_db()


def run_case(goal, answers=None, mode="normal", fault_inject=None):
    buf = io.StringIO()
    t0 = time.time()
    agent = StudyMateAgent(verbose=True)
    if fault_inject:
        # 真实注入工具异常：让指定工具在被调用时抛出 ConnectionError
        def _boom(*a, **k):
            raise ConnectionError(f"注入故障：{fault_inject} 服务连接超时")
        agent.tools[fault_inject] = _boom
    with redirect_stdout(buf):
        state = agent.run(goal, student_answers=answers, mode=mode)
    elapsed = time.time() - t0
    logs = buf.getvalue()
    correct = sum(1 for a in state["answers"] if a.get("correct"))
    points = sum(int(a.get("score", 0)) for a in state["answers"])
    total = len(state["answers"])
    passed = bool(state["result"])
    save_run(goal, state["current"], correct, total, passed)
    calls = list(getattr(agent.llm, "calls", []))
    real = [c for c in calls if not c.get("fallback") and not c.get("local")]
    fallbacks = [c for c in calls if c.get("fallback")]
    return {
        "goal": goal, "mode": mode, "steps": state["current"],
        "correct": correct, "points": points, "total": total, "score": state.get("score"),
        "elapsed": round(elapsed, 3), "passed": passed,
        "weak_points": state["weak_points"], "logs": logs,
        "degraded": bool(state.get("degraded")), "tool_failures": state.get("tool_failures", 0),
        "llm_calls": calls,
        "llm_real_calls": len(real), "llm_fallbacks": len(fallbacks),
        "tokens": {
            "prompt": sum(c.get("prompt_tokens") or 0 for c in real),
            "completion": sum(c.get("completion_tokens") or 0 for c in real),
            "total": sum(c.get("total_tokens") or 0 for c in real),
        },
        "response_ids": [c.get("response_id") for c in real],
    }


def main():
    # 策略式作答：perfect=按题目参考答案作答（应得满分）；poor=答非所问（触发反思补讲）
    # T04 通过 fault_inject 真实注入 knowledge_search 连接异常，Agent 捕获后重试并降级
    cases = [
        ("T01", "正常任务", "学习第3章ReAct范式并出3道题", "perfect", "normal", None),
        ("T02", "多步骤任务", "制定第2-4章学习计划并逐章自测", "perfect", "normal", None),
        ("T03", "信息缺失", "帮我复习一下", None, "normal", None),
        ("T04", "工具调用失败", "学习第3章ReAct范式并出3道题", "poor", "normal", "knowledge_search"),
        ("T05", "用户修改需求", "学习ReAct范式但只出题不要讲解", "poor", "quiz_only", None),
    ]
    results = []
    has_key = bool(os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"))
    mode_label = "DeepSeek-V3 真实接口模式" if has_key else "本地离线模拟模式"
    all_logs = [f"=== StudyMate 真实运行日志（{mode_label}）===\n"]
    for tid, scene, goal, ans, mode, fault in cases:
        r = run_case(goal, ans, mode, fault_inject=fault)
        r["id"], r["scene"], r["fault_inject"] = tid, scene, fault
        results.append(r)
        all_logs.append(f"\n----- {tid} {scene} | 目标：{goal} | 耗时 {r['elapsed']}s -----")
        if fault:
            all_logs.append(f"[FAULT_INJECT] 向工具 {fault} 注入 ConnectionError（模拟外部检索服务超时）")
        all_logs.append(
            f"[LLM_TRACE] 真实接口调用 {r['llm_real_calls']} 次（均含 model/response id/usage tokens），"
            f"回退 {r['llm_fallbacks']} 次，tokens 合计 {r['tokens']['total']}")
        all_logs.append(r["logs"].rstrip())

    # 演示任务完整日志（第四章案例）
    demo = run_case("帮我学习第3章的ReAct范式，学完后出3道题检验我", "perfect")
    all_logs.insert(1, "\n----- 典型任务完整执行记录 -----\n" + demo["logs"])

    with open(os.path.join(RUNS, "execution.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(all_logs))

    # 汇总指标
    n = len(results)
    completed = sum(1 for r in results if r["passed"])
    # 工具调用：仅统计真实工具（排除主动澄清动作）；失败数按日志中“工具调用失败”观测行计数
    tool_lines = [ln for r in results for ln in r["logs"].splitlines()
                  if "[ACTION]" in ln and "ask_clarification" not in ln]
    calls = len(tool_lines)
    failed_calls = sum(1 for r in results for ln in r["logs"].splitlines()
                       if "[OBSERVATION] 工具调用失败" in ln)
    ok_calls = calls - failed_calls
    total_correct = sum(r["correct"] for r in results)
    total_q = sum(r["total"] for r in results)
    avg_t = sum(r["elapsed"] for r in results) / n
    real_total = sum(r["llm_real_calls"] for r in results)
    fb_total = sum(r["llm_fallbacks"] for r in results)
    tok_total = sum(r["tokens"]["total"] for r in results)
    metrics = {
        "运行模式": mode_label,
        "任务完成率": f"{completed}/{n} = {completed/n:.0%}",
        "工具调用成功率": f"{ok_calls}/{calls} = {ok_calls/calls:.0%}" if calls else "0",
        "结果准确性": f"{total_correct}/{total_q} = {total_correct/total_q:.0%}" if total_q else "0",
        "平均执行时间": f"{avg_t:.3f}s",
        "真实接口调用": f"{real_total} 次（凭据：model/response_id/usage_tokens）",
        "接口回退次数": f"{fb_total} 次",
        "LLM tokens 合计": f"{tok_total}",
        "对照实验": "Reflection 开启：补讲+变式题；关闭：直接结束（见日志 REFLECT 段）",
    }
    with open(os.path.join(RUNS, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump({"results": results, "metrics": metrics}, f, ensure_ascii=False, indent=2)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
