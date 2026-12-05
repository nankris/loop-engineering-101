"""Loop types head-to-head on MBPP (sanitized, test split). Local Qwen3-1.7B Q4_K_M via llama.cpp.
Visible test = first assert (shown to the model); success = all asserts pass (Self-Debug / MBPP protocol).
Resumable: skips (task, arm, seed) already present in the output jsonl. Pre-registered in ../PREREG.md."""
import os, re, json, time, ast, random, argparse, threading, concurrent.futures as cf, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import requests
from sandbox import run_tests, run_script, all_pass, feedback
URL = os.environ.get("LLM_URL", "http://127.0.0.1:8096/v1/chat/completions")
SYSTEM = "You are an expert Python programmer."
def load_tasks(n, seed=0):
    d = json.load(open(os.path.join(ROOT, "data/mbpp_sanitized.json")))
    test = [t for t in d if 11 <= t["task_id"] <= 510]
    random.Random(seed).shuffle(test)
    return sorted(test[:n], key=lambda t: t["task_id"])
def fname(t):
    m = re.search(r"assert\s+(?:\w+\()*?\s*([A-Za-z_]\w*)\s*\(", t["test_list"][0])
    names = re.findall(r"([A-Za-z_]\w*)\s*\(", t["test_list"][0])
    for n in names:
        if n not in ("set", "abs", "math", "isclose", "sorted", "list", "tuple", "str", "int", "float", "round", "len", "dict", "frozenset"): return n
    return names[0] if names else ""
def user_prompt(t): return (f"{t['prompt']}\nYour code should pass this test:\n{t['test_list'][0]}\n"
                            f"Reply with the complete Python function in one ```python code block.")
class Ctx:
    def __init__(s, seed): s.seed, s.k, s.calls, s.p, s.c = seed, 0, 0, 0, 0; s.roles = {}; s.log = []
    def call(s, messages, role="main", tools=None, max_tokens=768):
        s.k += 1
        payload = dict(model="local", temperature=0.7, top_p=0.8, top_k=20, seed=s.seed * 1000 + s.k, max_tokens=max_tokens,
                       messages=messages, chat_template_kwargs={"enable_thinking": False})
        if tools: payload["tools"] = tools
        err = ""
        for a in range(4):
            payload["seed"] = s.seed * 1000 + s.k + 100000 * a   # Malformed tool-call handling: a malformed tool-call JSON makes llama.cpp return 500; resample with a new seed
            if a: s.resamples = getattr(s, "resamples", 0) + 1
            try:
                r = requests.post(URL, json=payload, timeout=900); r.raise_for_status(); d = r.json(); u = d.get("usage", {})
                s.calls += 1; s.p += u.get("prompt_tokens", 0); s.c += u.get("completion_tokens", 0); s.roles[role] = s.roles.get(role, 0) + 1
                msg = d["choices"][0]["message"]
                s.log.append(dict(role=role, last_input=messages[-1].get("content", "")[-1500:] if isinstance(messages[-1].get("content"), str) else "", reply=(msg.get("content") or "")[-2500:], tool_calls=msg.get("tool_calls")))
                return msg
            except Exception as e: err = str(e)[:200]; time.sleep(2 ** a)
        raise RuntimeError("model call failed: " + err)
def extract(text):
    if not text: return None
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    defs = [b for b in blocks if re.search(r"^\s*def\s", b, re.M)]
    if defs: return defs[-1].strip()   # Extraction: the last block is often a usage example / assert, not the function
    if blocks: return blocks[-1].strip()
    if "def " in text: return text[text.index("def "):].strip()
    return None
def well_formed(code, name):
    if not code: return False
    try: tree = ast.parse(code)
    except SyntaxError: return False
    return any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name for n in ast.walk(tree))
def asst(m):
    o = {"role": "assistant", "content": m.get("content") or ""}
    if m.get("tool_calls"): o["tool_calls"] = m["tool_calls"]
    return o
TOOLS = [
 {"type": "function", "function": {"name": "run_python", "description": "Run a Python script and return its stdout, stderr and exit code. Use it to test your function, e.g. define the function and then run the given assert.",
   "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "Complete Python script to run."}}, "required": ["code"]}}},
 {"type": "function", "function": {"name": "submit", "description": "Submit your final solution. Call this once you are confident the function is correct.",
   "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "The complete final Python function."}}, "required": ["code"]}}}]

def arm_single(t, cx, st):
    m = cx.call([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_prompt(t)}]); return extract(m.get("content"))
def arm_retry(t, cx, st, max_attempts=3):
    name = fname(t); msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_prompt(t)}]; code = None
    for i in range(max_attempts):
        m = cx.call(msgs); msgs.append(asst(m)); code = extract(m.get("content"))
        if well_formed(code, name): st["stop"] = "well_formed"; return code
        st["repairs"] = st.get("repairs", 0) + 1
        msgs.append({"role": "user", "content": f"Your reply did not contain valid Python code defining a function named `{name}`. Reply again with the complete function in one ```python code block."})
    st["stop"] = "budget"; return code
def arm_tdd(t, cx, st, max_fix=4, detail="full"):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_prompt(t)}]; vis = t["test_list"][:1]
    m = cx.call(msgs); msgs.append(asst(m)); code = extract(m.get("content"))
    for i in range(max_fix + 1):
        r = run_tests(code, vis, t.get("test_imports", [])); st["test_runs"] = st.get("test_runs", 0) + 1
        if all_pass(r): st["stop"] = "visible_pass"; return code
        if i == max_fix: break
        msgs.append({"role": "user", "content": f"Your function failed the test.\n{feedback(r, detail)}\nFix the function. Reply with the complete corrected function in one ```python code block."})
        m = cx.call(msgs); msgs.append(asst(m)); code = extract(m.get("content")) or code
    st["stop"] = "budget"; return code
def judge(t, code, cx):
    q = (f"Task: {t['prompt']}\nIt must pass this test: {t['test_list'][0]}\n\nCandidate solution:\n```python\n{code}\n```\n\n"
         "You cannot run code. Check carefully whether this solution is correct for the task and the test. "
         "Reply with a one-sentence reason, then a last line that is exactly 'VERDICT: PASS' or 'VERDICT: FAIL'.")
    m = cx.call([{"role": "system", "content": "You are a strict code reviewer."}, {"role": "user", "content": q}], role="judge", max_tokens=400)
    txt = m.get("content") or ""; v = re.findall(r"VERDICT:\s*(PASS|FAIL)", txt, re.I)
    return (v[-1].upper() == "PASS") if v else False, txt[-500:]
def arm_critic(t, cx, st, rounds=3):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_prompt(t)}]
    m = cx.call(msgs); msgs.append(asst(m)); code = extract(m.get("content")); st["verdicts"] = []
    for i in range(rounds):
        ok, why = judge(t, code, cx); st["verdicts"].append(ok)
        if ok: st["stop"] = "judge_pass"; st["judge_final"] = True; return code
        if i == rounds - 1: break
        msgs.append({"role": "user", "content": f"A reviewer says your solution is wrong:\n{why}\nFix the function. Reply with the complete corrected function in one ```python code block."})
        m = cx.call(msgs); msgs.append(asst(m)); code = extract(m.get("content")) or code
    st["stop"] = "budget"; st["judge_final"] = False; return code
def arm_plan(t, cx, st, max_replan=2):
    base = [{"role": "system", "content": SYSTEM}]; vis = t["test_list"][:1]
    plan = cx.call(base + [{"role": "user", "content": f"{t['prompt']}\nThe function must pass this test:\n{t['test_list'][0]}\nWrite a short numbered plan (3 to 6 steps) for how to implement it. No code yet."}], role="plan", max_tokens=400).get("content") or ""
    code = None
    for i in range(max_replan + 1):
        m = cx.call(base + [{"role": "user", "content": user_prompt(t) + f"\nFollow this plan:\n{plan}"}]); code = extract(m.get("content")) or code
        r = run_tests(code, vis, t.get("test_imports", [])); st["test_runs"] = st.get("test_runs", 0) + 1
        if all_pass(r): st["stop"] = "visible_pass"; return code
        if i == max_replan: break
        plan = cx.call(base + [{"role": "user", "content": f"{t['prompt']}\nTest: {t['test_list'][0]}\nPrevious plan:\n{plan}\n\nCode written from that plan:\n```python\n{code}\n```\nIt failed:\n{feedback(r)}\nWrite a revised short numbered plan (3 to 6 steps). No code."}], role="plan", max_tokens=400).get("content") or plan
        st["replans"] = st.get("replans", 0) + 1
    st["stop"] = "budget"; return code
def tool_loop(t, cx, st, max_calls=8, done_check=None):
    """ReAct-style loop with run_python + submit. done_check: None (model decides), 'tests' (harness runs visible test), 'llm' (model evaluator reads transcript)."""
    sysm = SYSTEM + " You have tools: run_python to test code, and submit to hand in the final function."
    if done_check: sysm += f" GOAL: the function passes the given test. You are done only when that goal is met."
    msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": user_prompt(t).replace("Reply with the complete Python function in one ```python code block.", "Test your function with run_python, then call submit with the final function.")}]
    code = None; st["tool_calls"] = 0; st["goal_checks"] = 0; vis = t["test_list"][:1]
    while cx.calls < max_calls:
        m = cx.call(msgs, tools=TOOLS); msgs.append(asst(m)); tcs = m.get("tool_calls") or []
        submitted = None
        if not tcs:
            c = extract(m.get("content")); code = c or code; submitted = code if c else None
            if submitted is None and not done_check: st["stop"] = "no_tool_no_code"; return code
        for tc in tcs:
            st["tool_calls"] += 1
            try: args = json.loads(tc["function"]["arguments"] or "{}")
            except Exception: args = {}
            c = str(args.get("code", "")) if isinstance(args, dict) else ""
            if "\n" not in c and "\\n" in c:   # Tool argument handling: model double-escapes newlines in tool arguments -> doom loop
                c = c.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"'); st["args_unescaped"] = st.get("args_unescaped", 0) + 1
            if tc["function"]["name"] == "submit":
                code = extract(c) or c or code; submitted = code; res = "Submitted."
            else:
                if well_formed(extract(c) or c, fname(t)): code = extract(c) or c
                res = run_script(c)
            msgs.append({"role": "tool", "tool_call_id": tc.get("id") or f"c{st['tool_calls']}", "content": res})
        if submitted is None and tcs: continue
        if not done_check: st["stop"] = "model_done"; return code
        st["goal_checks"] += 1
        if done_check == "tests":
            r = run_tests(code, vis, t.get("test_imports", []))
            if all_pass(r): st["stop"] = "goal_met"; return code
            msg = f"Goal not met yet: your submitted function fails the test.\n{feedback(r)}\nKeep working."
        else:
            if cx.calls >= max_calls: break
            tr = "\n".join(f"{x['role']}: {(x.get('content') or '')[:600]}" + (f" [tool call: {json.dumps(x['tool_calls'])[:600]}]" if x.get('tool_calls') else "") for x in msgs[1:])[-5000:]
            ev = cx.call([{"role": "system", "content": "You judge whether an agent has met its goal. You cannot run code; judge only from the transcript."},
                          {"role": "user", "content": f"Goal: the submitted function passes this test: {vis[0]}\n\nTranscript:\n{tr}\n\nReply with one short reason, then a last line exactly 'VERDICT: MET' or 'VERDICT: NOT MET'."}], role="evaluator", max_tokens=300)
            txt = ev.get("content") or ""; v = re.findall(r"VERDICT:\s*(MET|NOT MET)", txt, re.I)
            if v and v[-1].upper() == "MET": st["stop"] = "goal_met"; return code
            msg = f"Goal not met yet. Evaluator: {txt[-400:]}\nKeep working."
        if cx.calls >= max_calls: break
        msgs.append({"role": "user", "content": msg})
    st["stop"] = "budget"; return code
ARMS = {"single": arm_single, "retry": arm_retry, "tdd": arm_tdd, "critic": arm_critic, "plan": arm_plan,
        "react": lambda t, cx, st: tool_loop(t, cx, st, 8, None),
        "goal": lambda t, cx, st: tool_loop(t, cx, st, 8, "tests"),
        "goal_llm": lambda t, cx, st: tool_loop(t, cx, st, 8, "llm"),
        "tdd_min": lambda t, cx, st: arm_tdd(t, cx, st, 4, "min")}
def run_one(t, arm, seed):
    cx = Ctx(seed); st = {}; t0 = time.time(); err = None; code = None
    try: code = ARMS[arm](t, cx, st)
    except Exception as e: err = str(e)[:300]
    full = run_tests(code, t["test_list"], t.get("test_imports", [])) if code else {"tests": []}
    vis_ok = bool(full.get("tests")) and not full.get("compile_error") and full["tests"][0]["ok"]
    hid = full.get("tests", [])[1:]
    return dict(task=t["task_id"], arm=arm, seed=seed, success=all_pass(full), visible_pass=vis_ok,
                hidden_pass=bool(hid) and vis_ok is not None and not full.get("compile_error") and all(x["ok"] for x in hid),
                has_code=bool(code), resamples=getattr(cx, 'resamples', 0), model_calls=cx.calls, prompt_tokens=cx.p, completion_tokens=cx.c, roles=cx.roles,
                wall_seconds=round(time.time() - t0, 2), error=err, code=code, _log=cx.log, **st)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=80); ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--arms", default=",".join(ARMS)); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--tasks", default="")
    ap.add_argument("--out", default=os.path.join(ROOT, "results/runs.jsonl")); a = ap.parse_args()
    tasks = load_tasks(a.n)
    if a.tasks:
        requested = {int(x) for x in a.tasks.split(",")}
        tasks = [t for t in load_tasks(500) if t["task_id"] in requested]
        missing = requested - {t["task_id"] for t in tasks}
        if missing: ap.error(f"unknown task IDs: {sorted(missing)}")
    unknown_arms = set(a.arms.split(",")) - set(ARMS)
    if unknown_arms: ap.error(f"unknown arms: {sorted(unknown_arms)}")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    done = set()
    if os.path.exists(a.out):
        for l in open(a.out): r = json.loads(l); done.add((r["task"], r["arm"], r["seed"]))
    jobs = [(t, arm, s) for s in map(int, a.seeds.split(",")) for t in tasks for arm in a.arms.split(",") if (t["task_id"], arm, s) not in done]
    lock = threading.Lock(); n = [0]; t0 = time.time()
    def work(j):
        t, arm, s = j; row = run_one(t, arm, s)
        with lock:
            if row["error"]: print("INFRA ERROR", row["error"], flush=True); return
            log = row.pop("_log", [])
            open(a.out, "a").write(json.dumps(row) + "\n"); n[0] += 1
            os.makedirs(os.path.join(ROOT, "traces"), exist_ok=True)
            json.dump(log, open(os.path.join(ROOT, f"traces/{os.path.basename(a.out).split('.')[0]}_{t['task_id']}_{arm}_{s}.json"), "w"))
            print(n[0], "/", len(jobs), t["task_id"], arm, s, "OK" if row["success"] else "FAIL", row["model_calls"], "calls", row["wall_seconds"], "s", row.get("stop"), f"elapsed {time.time()-t0:.0f}s", flush=True)
    with cf.ThreadPoolExecutor(a.workers) as ex: list(ex.map(work, jobs))
    print("DONE", flush=True)
