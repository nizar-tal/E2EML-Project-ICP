# summarize t3 robustness: field exact vs drift level for 3 variants
# written by Ishan Pathak on the 16th of December 2026

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

M3 = Path(__file__).resolve().parent
T1 = M3 / "results/t1"
T3 = M3 / "results/t3"
FIELDS = ["name", "gender", "ethnicity", "birth_year", "birth_month", "birth_day", "address", "id_number"]

rows = []
for pattern, folder in (
    ("blue_tesseract_psm6_L*.csv", T1),
    ("blue_easyocr_L*.csv", T1),
    ("blue_tesseract_psm6_repair_L*.csv", T3),
):
    for path in sorted(folder.glob(pattern)):
        cards = pd.read_csv(path)
        rows.append({"variant": path.stem.rsplit("_L", 1)[0],
                     "level": int(cards["level"].iloc[0]),
                     "field_exact": cards[FIELDS].sum().sum() / cards[FIELDS].count().sum(),
                     "pass_A4": cards["A4"].mean(),
                     "sec_per_card": cards["seconds"].median()})

tab = pd.DataFrame(rows).sort_values(["variant", "level"])
T3.mkdir(parents=True, exist_ok=True)
tab.to_csv(T3 / "t3_robust.csv", index=False, float_format="%.4f")
print(tab.to_string(index=False))

# plot written by opus 5.5
fig, ax = plt.subplots(figsize=(7, 4))
for name, t in tab.groupby("variant"):
    ax.plot(t["level"], t["field_exact"], "-o", label=name)
ax.set(xlabel="drift level", ylabel="field exact match", xticks=range(5))
ax.legend()
fig.tight_layout()
fig.savefig(T3 / "t3_robust.png", dpi=150)
print("saved", T3 / "t3_robust.csv")
print("saved", T3 / "t3_robust.png")

print("L3 rows:")
print(tab[tab["level"] == 3].to_string(index=False))
