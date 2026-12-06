"""Run candidate code + assert tests in a subprocess with time and memory limits. Returns per-test results."""
import subprocess, json, os, tempfile, resource, sys, textwrap
RUNNER = r'''
import json, sys, ast, traceback, io, contextlib
src = open(sys.argv[1]).read(); spec = json.load(open(sys.argv[2]))
ns = {}
out = {"compile_error": None, "tests": []}
try:
    with contextlib.redirect_stdout(io.StringIO()):
        for imp in spec["imports"]: exec(imp, ns)
        exec(compile(src, "solution.py", "exec"), ns)
except BaseException as e:
    out["compile_error"] = "".join(traceback.format_exception_only(type(e), e)).strip()[-600:]
    print(json.dumps(out)); sys.exit(0)
for t in spec["tests"]:
    r = {"test": t, "ok": False, "error": None, "got": None}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(t, ns)
        r["ok"] = True
    except AssertionError:
        r["error"] = "AssertionError"
        try:
            node = ast.parse(t).body[0]
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                left = ast.unparse(node.test.left)
                with contextlib.redirect_stdout(io.StringIO()):
                    r["got"] = repr(eval(left, ns))[:300]
                r["expr"] = left; r["expected"] = ast.unparse(node.test.comparators[0])[:300]
        except BaseException as e2:
            r["got"] = "error while evaluating: " + repr(e2)[:200]
    except BaseException as e:
        tb = traceback.format_exception(type(e), e, e.__traceback__)
        r["error"] = "".join(tb[-3:]).strip()[-600:]
    out["tests"].append(r)
print(json.dumps(out))
'''
def _limits():
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30)); resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
def run_tests(code, tests, imports=(), timeout=12):
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/sol.py", "w").write(code or "")
        json.dump({"tests": list(tests), "imports": list(imports)}, open(f"{d}/spec.json", "w"))
        open(f"{d}/run.py", "w").write(RUNNER)
        try:
            p = subprocess.run([sys.executable, "run.py", "sol.py", "spec.json"], cwd=d, capture_output=True, text=True,
                               timeout=timeout, preexec_fn=_limits)
            line = (p.stdout.strip().splitlines() or [""])[-1]
            if not line.startswith("{"):
                return {"compile_error": "The code crashed or ran too long and was killed. " + p.stderr[-300:], "killed": True, "tests": [{"test": t, "ok": False, "error": "killed", "got": None} for t in tests]}
            return json.loads(line)
        except subprocess.TimeoutExpired:
            return {"compile_error": None, "timeout": True, "tests": [{"test": t, "ok": False, "error": "Timeout: the code ran longer than 10 seconds (infinite loop?)", "got": None} for t in tests]}
        except Exception as e:
            return {"compile_error": "sandbox failure: " + repr(e)[:300], "tests": []}
def run_script(code, timeout=12):
    """Free-form python execution for the agent's run_python tool."""
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/s.py", "w").write(code or "")
        try:
            p = subprocess.run([sys.executable, "s.py"], cwd=d, capture_output=True, text=True, timeout=timeout, preexec_fn=_limits)
            o = (p.stdout[-1500:] + ("\nSTDERR:\n" + p.stderr[-1500:] if p.stderr.strip() else "")).strip()
            return (o or "(no output)") + f"\n[exit code {p.returncode}]"
        except subprocess.TimeoutExpired:
            return "Timeout: the script ran longer than 10 seconds."
def all_pass(res): return bool(res.get("tests")) and not res.get("compile_error") and all(t["ok"] for t in res["tests"])
def feedback(res, detail="full"):
    if detail == "min": return "The test failed."
    if res.get("compile_error"): return "The code does not run:\n" + res["compile_error"]
    lines = []
    for t in res["tests"]:
        if t["ok"]: continue
        if t["error"] == "AssertionError" and t.get("expr"):
            lines.append(f"Test: {t['test']}\nResult: {t['expr']} returned {t['got']}, expected {t['expected']}.")
        else:
            lines.append(f"Test: {t['test']}\nError: {t['error']}")
    return "\n\n".join(lines) or "The test failed."
