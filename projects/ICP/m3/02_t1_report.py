# summarize the results
# written by Nizar Talty on 15th of Dec, 2026

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

RESULTS = Path(__file__).resolve().parent / "results/t1"

FIELDS = ["name", "gender", "ethnicity", "birth_year", "birth_month", "birth_day", "address", "id_number"]
CHECKS = ["all", "A1", "A2", "A3", "A4"]

rows=[]
for path in sorted(RESULTS.glob("*_L*.csv")):
    cards=pd.read_csv(path)
    rows.append({'variant':path.stem.rsplit("_L", 1)[0],
                 "level": int(cards['level'].iloc[0]),
                 "field_exact": cards[FIELDS].sum().sum() / cards[FIELDS].count().sum(),
                 **{field: cards[field].mean() for field in FIELDS},
                 **{f"pass_{check}": cards[check].mean() for check in CHECKS},
                 'confidence':cards['confidence'].mean(),
                 "sec_per_card": cards["seconds"].median(),
                })

tab=pd.DataFrame(rows).sort_values(['variant', 'level'])
tab.to_csv(RESULTS / "t1_summary.csv", index=False, float_format="%.4f")
print(tab.to_string(index=False))

# plotting
# ------- Written by Opus 5.5 (medium) -------
# idk how to use matplotlib xd

lines = [("field_exact", "field exact match", "-o"), ("pass_all", "all assertions", "-o"),
         ("pass_A1", "A1", "--."), ("pass_A2", "A2", "--."), ("pass_A3", "A3", "--."), ("pass_A4", "A4", "--.")]
variants = tab.groupby("variant")
fig, axes = plt.subplots(1, len(variants), figsize=(12, 4), sharey=True, squeeze=False)
for ax, (variant, t) in zip(axes[0], variants):
    clean = t.iloc[0]  # the L0 row (sorted by level)
    for column, label, style in lines:
        ax.plot(t["level"], 100 * (clean[column] - t[column]), style, label=label)
    ax.set(title=variant, xlabel="drift level", xticks=range(5))
axes[0][0].set_ylabel("drop from L0 (percentage points)")
axes[0][0].legend()
fig.tight_layout()
fig.savefig(RESULTS / "t1_drop.png", dpi=150)
print("saved", RESULTS / "t1_drop.png")