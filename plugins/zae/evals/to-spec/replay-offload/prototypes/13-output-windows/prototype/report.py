#!/usr/bin/env python3
"""PROTOTYPE, throwaway. report.py OUT_DIR: what windows.py saw, from its files."""
import datetime as dt, glob, json, re, statistics as st, sys
out = sys.argv[1]; jobs = {j["name"]: j for j in json.load(open(f"{out}/jobs.json"))}
ev = [json.loads(l) for l in open(f"{out}/events.jsonl")]
ep = lambda s: dt.datetime.fromisoformat(s[:26].rstrip("Z") + "+00:00").timestamp()
def lines(f):
    """(stamp, text) after GitHub's header of the step. GitHub puts a BOM at the start of every 2 MB block."""
    l = [(x[:28], x[29:]) for x in open(f, newline="\n").read().replace("\ufeff", "").split("\n") if re.match(r"\d{4}-\d\d-\d\dT", x)]
    k = next((i for i, x in enumerate(l) if x[1].startswith("##[endgroup]")), -1)
    return l[k + 1:]
for name, j in jobs.items():
    steps = {s["number"]: s for s in j["steps"]}; cmd = next(n for n, s in steps.items() if s["name"] == "command")
    seen, late, text = [], [], []
    for f in sorted(glob.glob(f"{out}/{name}-[0-9]*.log")):
        n = int(f[-7:-4])
        if n == cmd: continue
        at = float(open(f[:-3] + "at").read())
        for _, x in lines(f):
            m = re.match(r"n=(\d+) t=([\d.]+)", x); text.append(x)
            if m: seen.append(int(m[1])); late.append(at - float(m[2]))
    whole = [x for _, x in lines(f"{out}/{name}-{cmd:03}.log")]
    own = [int(m[1]) for x in whole if (m := re.match(r"n=(\d+) ", x))]
    q = sorted(late)
    print(f"\n== {name}: {j['conclusion']}, {len(steps)} steps, queued {ep(j['started_at']) - ep(j['created_at']):.0f}s")
    print(f"lines in windows {len(seen)}, repeats {len(seen) - len(set(seen))}, in order {seen == sorted(seen)}; in the command's log {len(own)}; only there {sorted(set(own) - set(seen))[:12]}; only in windows {sorted(set(seen) - set(own))[:5]}")
    print(f"late: median {st.median(q):.0f}s, 90% {q[int(len(q) * .9)]:.0f}s, most {q[-1]:.0f}s, least {q[0]:.0f}s")
    for size, lo, hi in ((10, 1, 6), (30, 7, 24)):
        r = [e["at"] - e["ended"] for e in ev if e["kind"] == "log" and e["job"] == name and e["code"] == 200 and lo <= e["step"] - cmd <= hi]
        if r: print(f"  windows of {size}s: log read {min(r):.1f} to {max(r):.1f}s after the step's end")
    print("  not 200:", [(e["step"], e["code"], round(e["at"] - e["ended"], 1)) for e in ev if e["kind"] == "log" and e["job"] == name and e["code"] != 200])
    c = steps[cmd]; skipped = [s for s in steps.values() if s["conclusion"] == "skipped"]
    print(f"command {c['started_at'][11:19]} to {c['completed_at'][11:19]} {c['conclusion']}; job ended {j['completed_at'][11:19]}; {len(skipped)} skipped")
    print("  last steps that ran:", [(s["number"], s["name"][:30], s["conclusion"], s["started_at"][11:19], s["completed_at"][11:19]) for s in steps.values() if s["conclusion"] != "skipped"][-5:])
    print("  command's own last lines:", [(a[11:23], x[:80]) for a, x in lines(f"{out}/{name}-{cmd:03}.log")][-4:])
    print("  windows' last lines:", [x[:60] for x in text if not re.match(r"::(stop|offload)", x)][-3:])
    if name == "two": print("  secret or warning:", {x for x in text + whole if "value is" in x or "add-mask" in x or "warning" in x}, "| command's tail past cancel")
js = [e for e in ev if e["kind"] == "jobs"]
print(f"\nlist of jobs: {js[-1]['bytes']} bytes, {js[-1]['gz']} gzipped, most {max(e['bytes'] for e in js)}; median {st.median(e['took'] for e in js):.2f}s, most {max(e['took'] for e in js):.2f}s of {len(js)}")
