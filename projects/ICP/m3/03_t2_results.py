# summarizes the results for t2
# written by Nizar on the 15th of december, 2026
# ai generated parts are highlighted

import json
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

RESULTS = Path(__file__).resolve().parent / "results/t2"
PROM = "http://localhost:9090"
ALERT, CHECK = "OCRDriftA4", "a4"

def firing_times(s, e):
    query = f'ALERTS{{alertname="{ALERT}",alertstate="firing"}}' # query written by opus 5.5
    url=f"{PROM}/api/v1/query_range?" + urllib.parse.urlencode({"query": query, "start": s, "end": e, "step": 5})
    result = json.load(urllib.request.urlopen(url))["data"]["result"]
    return sorted(float(t) for series in result for t, _ in series["values"])
def episodes(times):
    # gap of 30 s starts new firing episode
    return sum(1 for i, t in enumerate(times) if i == 0 or t - times[i - 1] > 30)

def load(a):
    summary=json.loads((RESULTS / a / f"{a}.summary.json").read_text())
    rows=pd.read_json(RESULTS / a / f"{a}.jsonl", lines=True)
    rows = rows[rows.status == "ok"].copy()
    rows["t_unix"] = summary["t0_unix"] + rows.planned_s
    return summary, rows.sort_values("t_unix")

# claude opus 5.5 generated until end but i think i have a good idea how it works
def stats(part):
    return {"cards": len(part),
            "field_exact": round(float(part.correct_fields.sum() / part.nonempty_fields.sum()), 4),
            f"pass_{CHECK}": round(float(part[CHECK].mean()), 4),
            "pass_all": round(float(part["all"].mean()), 4),
            "p50_ms": round(float(part.e2e_ms.quantile(0.50)), 1),
            "p95_ms": round(float(part.e2e_ms.quantile(0.95)), 1)}


drift, drift_rows = load("t2-drift")
clean, clean_rows = load("t2-clean")
t0, switch = drift["t0_unix"], drift["drift_at_unix"]
fired = firing_times(t0, t0 + drift["wall_s"])
fired_after = [t for t in fired if t >= switch]

report = {
    "alert": ALERT,
    "detection_delay_s": round(fired_after[0] - switch, 1) if fired_after else None,
    "alarms_before_switch": episodes([t for t in fired if t < switch]),
    "false_alarms_clean_run": episodes(firing_times(clean["t0_unix"], clean["t0_unix"] + clean["wall_s"])),
    "drift_run_by_level": {int(level): stats(part) for level, part in drift_rows.groupby("level")},
    "clean_run": stats(clean_rows),
}
(RESULTS / "t2_summary.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))

# timeline: 2-minute rolling pass rate and true accuracy, with the switch and the alert marked
d = drift_rows.set_index(pd.to_datetime(drift_rows.t_unix, unit="s"))
minutes = ((d.t_unix - t0) / 60).values
fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(minutes, d[CHECK].rolling("120s").mean().values, label=f"{CHECK} pass rate (2-min window)")
ax.plot(minutes, (d.correct_fields.rolling("120s").sum() / d.nonempty_fields.rolling("120s").sum()).values,
        label="true field exact match (2-min window)")
ax.axvline((switch - t0) / 60, color="k", ls="--", label="switch to L3")
if fired_after:
    ax.axvline((fired_after[0] - t0) / 60, color="r", ls=":", label="alert fires")
ax.set(xlabel="minutes since start", ylim=(0, 1))
ax.legend()
fig.tight_layout()
fig.savefig(RESULTS / "t2_timeline.png", dpi=150)
print("saved", RESULTS / "t2_timeline.png")

