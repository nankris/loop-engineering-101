"""Numbers for the post, re-derived from results/runs.jsonl restricted to the 30-task / seed-0 subset (PREREG Deviation 1).
Rates: bootstrap 95% CI over tasks (B=5000). Paired diffs vs single + pre-specified pairs: task bootstrap B=5000, exact McNemar.
Latency: rows with wall_seconds/model_calls > 60 s are suspend-tainted and excluded from latency (should be 0 after re-runs)."""
import json, os, random, math, statistics as S, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); B = 5000
sub = set(map(int, open(os.path.join(ROOT, "results/subset30_task_ids.txt")).read().strip().split(",")))
rows = [json.loads(l) for l in open(os.path.join(ROOT, "results/runs.jsonl"))]
rows = [r for r in rows if r["task"] in sub and r["seed"] == 0]
by = collections.defaultdict(dict)
for r in rows: by[r["arm"]][r["task"]] = r
ARMS = ["single", "retry", "react", "tdd", "critic", "plan", "goal", "goal_llm", "tdd_min"]
tainted = lambda r: r["wall_seconds"] / max(r["completion_tokens"], 1) > 2.0   # s per generated token; clean rows <= 0.71, suspended rows >= 2.17
def mcnemar(a, b):
    n = a + b
    return 1.0 if n == 0 else min(1.0, sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n * 2)
def boot(vals, seed):
    rng = random.Random(seed); n = len(vals); bs = sorted(S.mean(rng.choice(vals) for _ in range(n)) for _ in range(B))
    return [bs[int(.025*B)], bs[int(.975*B)-1]]
summ = {}
for a in ARMS:
    R = by.get(a, {}); rs = list(R.values())
    if not rs: continue
    succ = [float(r["success"]) for r in rs]; lo, hi = boot(succ, 1)
    tok = [r["prompt_tokens"] + r["completion_tokens"] for r in rs]; ok = [r for r in rs if not tainted(r)]; k = sum(r["success"] for r in rs)
    s = dict(n=len(rs), success=k, pct=round(100*S.mean(succ), 1), ci95=[round(100*lo, 1), round(100*hi, 1)],
             visible_pct=round(100*S.mean(r["visible_pass"] for r in rs), 1), overfit=sum(r["visible_pass"] and not r["success"] for r in rs),
             mean_calls=round(S.mean(r["model_calls"] for r in rs), 2), max_calls=max(r["model_calls"] for r in rs),
             mean_tokens=round(S.mean(tok)), tokens_per_solved=round(sum(tok)/k) if k else None,
             median_wall=round(S.median(r["wall_seconds"] for r in ok), 1), mean_wall=round(S.mean(r["wall_seconds"] for r in ok), 1),
             latency_rows=len(ok), budget_hit=sum(r.get("stop") == "budget" for r in rs), no_code=sum(not r["has_code"] for r in rs),
             stops=dict(collections.Counter(r.get("stop") for r in rs)))
    if a == "critic":
        appr = [r for r in rs if r.get("judge_final")]; s["judge_approved"] = len(appr); s["judge_approved_wrong"] = sum(not r["success"] for r in appr)
        first = [r for r in rs if r.get("verdicts")]
        s["first_verdict_pass"] = sum(bool(r["verdicts"][0]) for r in first); s["first_verdict_pass_but_wrong"] = sum(bool(r["verdicts"][0]) and not r["success"] for r in first)
        s["n_with_verdicts"] = len(first)
    if a in ("goal", "goal_llm"):
        met = [r for r in rs if r.get("stop") == "goal_met"]; s["declared_met"] = len(met)
        s["met_but_visible_fails"] = sum(not r["visible_pass"] for r in met); s["met_but_wrong"] = sum(not r["success"] for r in met)
    if a == "react":
        d = [r for r in rs if r.get("stop") in ("model_done", "no_tool_no_code")]; s["model_said_done"] = len(d); s["model_said_done_but_wrong"] = sum(not r["success"] for r in d)
    summ[a] = s
def paired(a, b, metric="success"):
    ts = sorted(set(by[a]) & set(by[b])); d = [float(by[a][t][metric]) - float(by[b][t][metric]) for t in ts]
    lo, hi = boot(d, 12345); o = dict(a=a, b=b, metric=metric, pairs=len(ts))
    if metric == "success":
        ao = sum(by[a][t]["success"] and not by[b][t]["success"] for t in ts); bo = sum(by[b][t]["success"] and not by[a][t]["success"] for t in ts)
        o.update(diff_pp=round(100*S.mean(d), 1), ci_pp=[round(100*lo, 1), round(100*hi, 1)], a_only=ao, b_only=bo, p=round(mcnemar(ao, bo), 4))
    else: o.update(diff=round(S.mean(d), 2), ci=[round(lo, 2), round(hi, 2)])
    return o
vs = [paired(a, "single") for a in ARMS if a != "single" and a in by]
order = sorted(range(len(vs)), key=lambda i: vs[i]["p"]); prev = 0
for rank, i in enumerate(order):
    adj = min(1.0, max(prev, (len(vs) - rank) * vs[i]["p"])); vs[i]["holm"] = round(adj, 4); prev = adj
pairs = [paired(a, b) for a, b in [("goal", "goal_llm"), ("tdd", "plan"), ("tdd", "goal"), ("goal", "react"), ("tdd", "critic"), ("tdd", "tdd_min")] if a in by and b in by]
cost = [paired(a, "single", m) for a in ARMS if a != "single" and a in by for m in ("model_calls",)]
out = dict(n_rows=len(rows), tasks=len(set(r["task"] for r in rows)), per_arm_n={a: len(by[a]) for a in by}, summary=summ, vs_single=vs, pairs=pairs, calls_vs_single=cost,
           tasks_all_arms_solved=sum(all(by[a][t]["success"] for a in ARMS) for t in sub if all(t in by.get(a, {}) for a in ARMS)),
           tasks_no_arm_solved=sum(not any(by[a][t]["success"] for a in ARMS) for t in sub if all(t in by.get(a, {}) for a in ARMS)))
json.dump(out, open(os.path.join(ROOT, "results/post_analysis.json"), "w"), indent=1)
for a, s in summ.items(): print(a, {k: s[k] for k in ("n", "pct", "ci95", "mean_calls", "mean_tokens", "median_wall", "budget_hit")})
for c in vs + pairs: print(c)
print("all-solved", out["tasks_all_arms_solved"], "none-solved", out["tasks_no_arm_solved"])
