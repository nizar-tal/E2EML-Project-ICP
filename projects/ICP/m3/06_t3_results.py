# summarize the t3 live switch: detect, roll to repair, recover
# written by Ishan Pathak on the 16th of December 2026

import argparse
import json
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

parser = argparse.ArgumentParser()
parser.add_argument("--tag", default="t3-switch")
parser.add_argument("--dir", default="results/t3")
args = parser.parse_args()
RESULTS = Path(__file__).resolve().parent / args.dir
PROM = "http://localhost:9090"
ALERT, CHECK = "OCRDriftA4", "a4"

def firing_times(s, e):
    # query written by opus 5.5
    query = f'ALERTS{{alertname="{ALERT}",alertstate="firing"}}'
    url=f"{PROM}/api/v1/query_range?" + urllib.parse.urlencode({"query": query, "start": s, "end": e, "step": 5})
    result = json.load(urllib.request.urlopen(url))["data"]["result"]
    return sorted(float(t) for series in result for t, _ in series["values"])
def episodes(times):
    # gap of 30 s starts new firing episode
    return sum(1 for i, t in enumerate(times) if i == 0 or t - times[i - 1] > 30)

def pod_series(s, e):
    query = 'count(up{job="icp-ocr"} == 1)'
    url=f"{PROM}/api/v1/query_range?" + urllib.parse.urlencode({"query": query, "start": s, "end": e, "step": 5})
    result = json.load(urllib.request.urlopen(url))["data"]["result"]
    if not result: return [], []
    times = [float(t) for t, _ in result[0]["values"]]
    pods = [float(v) for _, v in result[0]["values"]]
    return times, pods

def load(a):
    summary=json.loads((RESULTS / a / f"{a}.summary.json").read_text())
    rows=pd.read_json(RESULTS / a / f"{a}.jsonl", lines=True)
    rows["t_unix"] = summary["t0_unix"] + rows.planned_s
    return summary, rows.sort_values("t_unix")

def stats(part):
    ok = part[part.status == "ok"]
    fe = None
    if part.nonempty_fields.sum():
        fe = round(float(part.correct_fields.sum() / part.nonempty_fields.sum()), 4)
    a4 = None if ok[CHECK].isna().all() else round(float(ok[CHECK].mean()), 4)
    p95 = None if ok.e2e_ms.isna().all() else round(float(ok.e2e_ms.quantile(0.95)), 1)
    variants = part.variant.fillna("none").astype(str).value_counts().to_dict()
    return {"cards": int(len(part)), "errors": int((part.status != "ok").sum()),
            "field_exact": fe, "pass_a4": a4, "p95_ms": p95, "variants": variants}

summary, rows = load(args.tag)
times = {}
for line in (RESULTS / "switch.txt").read_text().splitlines():
    kind, val = line.split()
    times[kind] = float(val)
cmd, done = times["cmd"], times["done"]
t0, drift = summary["t0_unix"], summary["drift_at_unix"]
end = t0 + summary["wall_s"]

phases = {
    "P1": rows[rows.t_unix < drift],
    "P2": rows[(rows.t_unix >= drift) & (rows.t_unix < cmd)],
    "P3": rows[(rows.t_unix >= cmd) & (rows.t_unix <= done)],
    "P4": rows[rows.t_unix > done],
}
phase_stats = {name: stats(part) for name, part in phases.items()}

fired = firing_times(t0, end)
fired_after = [t for t in fired if t >= drift]
alert = fired_after[0] if fired_after else None
pod_t, pod_n = pod_series(t0, end)

def pods_at(ts, default=None):
    before = [n for t, n in zip(pod_t, pod_n) if t <= ts]
    return int(before[-1]) if before else default

p1, p2, p4 = phase_stats["P1"]["field_exact"], phase_stats["P2"]["field_exact"], phase_stats["P4"]["field_exact"]
recovery = None if p4 is None or p2 is None else round(100 * (p4 - p2), 2)
share = None
if None not in (p1, p2, p4) and p1 != p2:
    share = round((p4 - p2) / (p1 - p2), 4)

report = {
    "alert": ALERT,
    "detection_delay_s": None if alert is None else round(alert - drift, 1),
    "alert_to_cmd_s": None if alert is None else round(cmd - alert, 1),
    "switch_s": round(done - cmd, 1),
    "recovery_pp": recovery,
    "share_recovered": share,
    "pods_before": pods_at(cmd),
    "pods_max_during": None if not pod_n else int(max((n for t, n in zip(pod_t, pod_n) if cmd <= t <= done), default=0)),
    "pods_after": pods_at(end),
    "errors_total": int((rows.status != "ok").sum()),
    "phases": phase_stats,
}
(RESULTS / "t3_summary.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))

ok_rows = rows[rows.status == "ok"]
d = ok_rows.set_index(pd.to_datetime(ok_rows.t_unix, unit="s"))
minutes = ((d.t_unix - t0) / 60).values
fig, (ax, ax2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
ax.plot(minutes, d[CHECK].rolling("120s").mean().values, label=f"{CHECK} pass rate (2-min window)")
ax.plot(minutes, (d.correct_fields.rolling("120s").sum() / d.nonempty_fields.rolling("120s").sum()).values,
        label="true field exact match (2-min window)")
ax.axvline((drift - t0) / 60, color="k", ls="--", label="switch to L3")
if alert is not None:
    ax.axvline((alert - t0) / 60, color="r", ls=":", label="alert fires")
ax.axvline((cmd - t0) / 60, color="b", ls="-.", label="cmd")
ax.axvline((done - t0) / 60, color="g", ls="-.", label="done")
ax.set(ylim=(0, 1))
# legend outside so it does not cover the lines
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, fontsize=8)
ax2.step([(t - t0) / 60 for t in pod_t], pod_n, where="post", label="pods")
ax2.set(xlabel="minutes since start", ylabel="pods")
ax2.legend()
fig.tight_layout()
fig.savefig(RESULTS / "t3_timeline.png", dpi=150, bbox_inches="tight")
print("saved", RESULTS / "t3_summary.json")
print("saved", RESULTS / "t3_timeline.png")
