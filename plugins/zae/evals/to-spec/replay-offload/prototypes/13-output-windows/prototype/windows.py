#!/usr/bin/env python3
"""PROTOTYPE, throwaway. Issue 13: do output windows show a command's lines while it runs?

  windows.py OWNER/REPO OUT_DIR

Pushes one offload of three pieces (see pieces/), follows it through the windows only, cancels piece two
when the others have ended, and writes what it saw to OUT_DIR. Private zeroae repos that the CI runners serve only.
"""
import datetime as dt, gzip, json, os, re, secrets, subprocess, sys, tempfile, time
here = os.path.dirname(os.path.abspath(__file__)); repo, out = sys.argv[1:]; os.makedirs(out, exist_ok=True)
LENGTHS = [10] * 6 + [30] * 18 + [60] * 100   # 124 windows, 110 minutes
NAMES = {3: 50, 5: 300, 7: 2000}              # piece two: the window after these gets a name of that length
T0 = time.time(); requests = 0
events = open(f"{out}/events.jsonl", "w")


def say(*a): print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)
def note(**k): events.write(json.dumps({"at": time.time(), **k}) + "\n"); events.flush()


def api(path, method="GET"):
    global requests; requests += 1; t = time.time()
    r = subprocess.run(["gh", "api", "-i", "--allow-escape-sequences", "-X", method, f"repos/{repo}/{path}"], capture_output=True)
    head, _, body = r.stdout.replace(b"\r\n", b"\n").partition(b"\n\n")
    m = re.match(rb"HTTP/\S+ (\d+)", head)
    return (int(m[1]) if m else 0), body.decode("utf-8", "replace"), time.time() - t


def job(name, services=None):
    read = lambda f: open(f"{here}/{f}").read()
    put = lambda path, text: f"cat > {path} <<'OFFLOAD_EOF'\n{text}OFFLOAD_EOF\n"
    labels = ["self-hosted", "ci-fargate-spot", "ci-cpu-2", "x64", "ci-job-${{ github.run_id }}-${{ github.run_attempt }}-" + name + "-0"]
    steps = [
        {"name": "prepare", "run": 'd=$RUNNER_TEMP/offload; mkdir $d; : > $d/log; : > $d/line; echo 0 > $d/pos\n'
            + put("$d/show-window", read("show-window")) + put("$d/command", read(f"pieces/{name}.sh")) + "chmod +x $d/show-window"},
        {"name": "command", "id": "command", "background": True, "run":
            'set -o pipefail; d=$RUNNER_TEMP/offload; rc=0\n{ bash $d/command; } 2>&1 | tee $d/log || rc=$?\ntouch $d/done; exit $rc'}]
    for i, s in enumerate(LENGTHS, 1):
        w = {"name": "${{ env.OFFLOAD_LINE || 'Output %d' }}" % i, "id": f"w{i}", "run": f'"$RUNNER_TEMP/offload/show-window" {s}'}
        if i > 1: w["if"] = "env.OFFLOAD_DONE != '1'"
        if name == "two" and i in NAMES: w["env"] = {"NAME_LEN": str(NAMES[i])}
        steps.append(w)
    steps += [{"name": "wait", "wait": "command"},
              {"name": "rest", "if": "always() && env.OFFLOAD_DONE != '1'", "run": '"$RUNNER_TEMP/offload/show-window" 5'}]
    j = {"name": name, "runs-on": labels, "timeout-minutes": 15, "steps": steps}
    if services: labels.append("ci-services"); j["services"] = services
    return j


def push(oid, text):
    with tempfile.TemporaryDirectory() as tmp:
        def git(*a, i=None): return subprocess.run(["git", "-C", tmp, *a], input=i, capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q", "--bare")
        tree = git("mktree", i=f"100644 blob {git('hash-object', '-w', '--stdin', i=text)}\tgh-offload.yml\n")
        for d in ("workflows", ".github"): tree = git("mktree", i=f"040000 tree {tree}\t{d}\n")
        sha = git("commit-tree", tree, "-m", f"offload {oid}")
        git("push", "-q", f"https://github.com/{repo}.git", f"{sha}:refs/heads/offload/{oid}")
        return sha


def epoch(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def main():
    oid = "windows-" + secrets.token_hex(3)
    redis = {"redis": {"image": "public.ecr.aws/docker/library/redis:7-alpine", "ports": ["6379:6379"]}}
    text = json.dumps({"name": "gh-offload", "run-name": f"offload {oid}", "on": {"push": {"branches": ["offload/**"]}},
                       "permissions": {"contents": "read"}, "jobs": {"one": job("one", redis), "two": job("two"), "three": job("three")}})
    open(f"{out}/workflow.json", "w").write(text); say(f"workflow: {len(text)} bytes for 3 jobs")
    sha = push(oid, text); say("pushed", oid)
    run = None
    while not run:
        time.sleep(1)
        run = next((r["id"] for r in json.loads(api("actions/runs?per_page=20")[1])["workflow_runs"] if r["head_sha"] == sha), None)
    say(f"https://github.com/{repo}/actions/runs/{run}"); open(f"{out}/run", "w").write(str(run))

    got, names, cancel, probed, over = set(), {}, None, 0, None
    while True:
        code, body, took = api(f"actions/runs/{run}/jobs?per_page=100")
        note(kind="jobs", code=code, bytes=len(body), gz=len(gzip.compress(body.encode())), took=took)
        if code != 200: say("jobs: HTTP", code); time.sleep(3); continue
        jobs = json.loads(body)["jobs"]
        for j in jobs:
            for s in j["steps"]:
                if s["status"] == "in_progress" and names.get((j["name"], s["number"])) != s["name"]:
                    names[j["name"], s["number"]] = s["name"]
                    note(kind="name", job=j["name"], step=s["number"], name=s["name"])
                    say(f"{j['name']} step {s['number']} runs, {len(s['name'])} chars: {s['name'][:70]}")
                key = (j["name"], s["number"])
                if s["status"] == "completed" and s["conclusion"] != "skipped" and key not in got and s["name"] not in ("wait",) and s["number"] > 1:
                    c, log, _ = api(f"actions/jobs/{j['id']}/steps/{s['number']}/logs"); now = time.time()
                    note(kind="log", job=j["name"], step=s["number"], name=s["name"], code=c, bytes=len(log), ended=epoch(s["completed_at"]), conclusion=s["conclusion"], jobstatus=j["status"])
                    if c == 200:
                        got.add(key); open(f"{out}/{j['name']}-{s['number']:03}.log", "w").write(log)
                        open(f"{out}/{j['name']}-{s['number']:03}.at", "w").write(str(now))
                    else: say(f"{key}: HTTP {c}, {now - epoch(s['completed_at']):.0f}s after its end")
            cmd = next((s for s in j["steps"] if s["name"] == "command"), None)
            if j["name"] == "three" and cmd and cmd["status"] == "in_progress" and time.time() - probed > 8:
                probed = time.time(); c, log, _ = api(f"actions/jobs/{j['id']}/steps/{cmd['number']}/logs")
                note(kind="running log", code=c, bytes=len(log)); say(f"three's running command: HTTP {c}, {len(log)} bytes")
        ended = [j["name"] for j in jobs if j["status"] == "completed"]
        if not cancel and {"one", "three"} <= set(ended):
            over = over or time.time()
            if time.time() - over > 20 and "two" not in ended:
                cancel = time.time(); say("cancel: HTTP", api(f"actions/runs/{run}/cancel", "POST")[0]); note(kind="cancel")
        if len(ended) == 3: over = over or time.time()
        if len(ended) == 3 and (cancel is None or time.time() - cancel > 30): break
        time.sleep(3)
    json.dump(jobs, open(f"{out}/jobs.json", "w"), indent=1)
    for j in jobs:
        notes = json.loads(api(f"check-runs/{j['id']}/annotations")[1])
        say(j["name"], j["conclusion"], [(n["annotation_level"], n["message"]) for n in notes])
        open(f"{out}/{j['name']}-job.log", "w").write(api(f"actions/jobs/{j['id']}/logs")[1])
    subprocess.run(["git", "push", "-q", f"https://github.com/{repo}.git", f":refs/heads/offload/{oid}"], check=True, cwd=here)
    say(f"branch deleted; {requests} requests in {time.time() - T0:.0f}s")


main()
