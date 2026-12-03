"""Re-derive every number from results/runs.jsonl. Task-cluster bootstrap (B=5000), exact McNemar, Holm, Wilson."""
import json, os, sys, random, math, collections, statistics as S
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results/runs.jsonl")
rows = [json.loads(l) for l in open(IN)]
B = 5000
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z*z/n; c = p + z*z/(2*n); r = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)); return ((c - r)/d*100, (c + r)/d*100)
def mcnemar(a_only, b_only):
    n = a_only + b_only
    if n == 0: return 1.0
    k = min(a_only, b_only); p = sum(math.comb(n, i) for i in range(k + 1)) / 2**n * 2; return min(1.0, p)
by = collections.defaultdict(dict)
for r in rows: by[r["arm"]][(r["task"], r["seed"])] = r
arms = [a for a in ["single", "retry", "react", "tdd", "critic", "plan", "goal", "goal_llm", "tdd_min"] if a in by]
summary = {}
for a in arms:
    rs = list(by[a].values()); n = len(rs); k = sum(r["success"] for r in rs)
    tok = [r["prompt_tokens"] + r["completion_tokens"] for r in rs]
    s = dict(runs=n, success=k, success_pct=round(100*k/n, 1), wilson=[round(x, 1) for x in wilson(k, n)],
             visible_pass_pct=round(100*sum(r["visible_pass"] for r in rs)/n, 1),
             overfit_pct=round(100*sum(r["visible_pass"] and not r["success"] for r in rs)/n, 1),
             mean_calls=round(S.mean(r["model_calls"] for r in rs), 2), mean_tokens=round(S.mean(tok)), mean_completion=round(S.mean(r["completion_tokens"] for r in rs)),
             mean_wall=round(S.mean(r["wall_seconds"] for r in rs), 1), median_wall=round(S.median(r["wall_seconds"] for r in rs), 1),
             tokens_per_solved=round(sum(tok)/k) if k else None, wall_per_solved=round(sum(r["wall_seconds"] for r in rs)/k, 1) if k else None,
             budget_hit_pct=round(100*sum(r.get("stop") == "budget" for r in rs)/n, 1),
             no_code_pct=round(100*sum(not r["has_code"] for r in rs)/n, 1))
    if a == "critic":
        appr = [r for r in rs if r.get("judge_final")]
        s["judge_approved"] = len(appr); s["judge_approved_wrong"] = sum(not r["success"] for r in appr)
        s["false_approve_pct_of_approved"] = round(100*s["judge_approved_wrong"]/len(appr), 1) if appr else None
        first = [r for r in rs if r.get("verdicts")]
        s["first_verdict_pass_pct"] = round(100*sum(r["verdicts"][0] for r in first)/len(first), 1)
    if a in ("goal", "goal_llm"):
        met = [r for r in rs if r.get("stop") == "goal_met"]
        s["declared_done"] = len(met); s["declared_done_but_visible_fails"] = sum(not r["visible_pass"] for r in met)
        s["declared_done_but_wrong"] = sum(not r["success"] for r in met)
    if a == "react":
        s["model_said_done"] = sum(r.get("stop") in ("model_done", "no_tool_no_code") for r in rs)
        s["model_said_done_but_wrong"] = sum(r.get("stop") in ("model_done", "no_tool_no_code") and not r["success"] for r in rs)
    summary[a] = s
def paired(a, b, metric="success"):
    keys = sorted(set(by[a]) & set(by[b])); tasks = sorted(set(k[0] for k in keys))
    d = {t: [] for t in tasks}
    for k in keys:
        va, vb = by[a][k][metric], by[b][k][metric]
        d[k[0]].append(float(va) - float(vb))
    allv = [x for t in tasks for x in d[t]]; diff = S.mean(allv)
    rng = random.Random(12345); bs = []
    for _ in range(B):
        samp = [x for t in (rng.choice(tasks) for _ in tasks) for x in d[t]]; bs.append(S.mean(samp))
    bs.sort(); lo, hi = bs[int(0.025*B)], bs[int(0.975*B) - 1]
    out = dict(a=a, b=b, metric=metric, pairs=len(keys))
    if metric == "success":
        ao = sum(by[a][k]["success"] and not by[b][k]["success"] for k in keys); bo = sum(by[b][k]["success"] and not by[a][k]["success"] for k in keys)
        out.update(diff_pp=round(100*diff, 1), ci_pp=[round(100*lo, 1), round(100*hi, 1)], a_only=ao, b_only=bo, p=mcnemar(ao, bo))
    else: out.update(diff=round(diff, 2), ci=[round(lo, 2), round(hi, 2)])
    return out
comps = []
vs_single = [paired(a, "single") for a in arms if a != "single"]
ps = sorted(range(len(vs_single)), key=lambda i: vs_single[i]["p"]); m = len(ps); prev = 0
for rank, i in enumerate(ps):
    adj = min(1.0, max(prev, (m - rank) * vs_single[i]["p"])); vs_single[i]["holm"] = adj; prev = adj
comps += vs_single
for a, b in [("goal", "goal_llm"), ("tdd", "plan"), ("tdd", "goal"), ("goal", "react"), ("tdd", "critic"), ("tdd", "tdd_min")]:
    if a in by and b in by: comps.append(paired(a, b))
for a in arms:
    if a != "single":
        for metric in ("model_calls", "wall_seconds"):
            comps.append(paired(a, "single", metric))
out = dict(n_rows=len(rows), tasks=len(set(r["task"] for r in rows)), seeds=sorted(set(r["seed"] for r in rows)), summary=summary, comparisons=comps)
json.dump(out, open(IN.replace(".jsonl", "_analysis.json"), "w"), indent=1)
for a, s in summary.items(): print(a, s)
for c in comps: print(c)
