# pick the t3 image repair on the development split at L3 only
# written by Ishan Pathak on the 16th of December 2026
# test cards are not used for this choice

import argparse
import importlib
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import pandas as pd
from datasets import load_dataset
from tqdm import tqdm

M3 = Path(__file__).resolve().parent
sys.path.insert(0, str(M3))
# asked claude how to reuse score_card from 01
sweep = importlib.import_module("01_t1_sweep")
ICP = M3.parent
FIELDS = ["name", "gender", "ethnicity", "birth_year", "birth_month", "birth_day", "address", "id_number"]

def enh(bright, contrast, sharpen):
    # same shape as variants.json; skip an op that does nothing
    out = []
    if bright != 0: out.append({"type": "brightness", "amount": bright})
    if contrast != 1.0: out.append({"type": "contrast", "factor": contrast})
    if sharpen != 0: out.append({"type": "sharpen", "amount": sharpen})
    return out

parser = argparse.ArgumentParser()
parser.add_argument("--workers", type=int, default=8)
parser.add_argument("--limit", type=int)
parser.add_argument("--model-dir", default=str(ICP / "models"))
parser.add_argument("--out", default=str(ICP / "m3/results/t3"))
args = parser.parse_args()

base = next(v for v in json.loads((ICP / "service/t7/variants.json").read_text()) if v["name"] == "blue_tesseract_psm6")
record = sweep.load_record(ICP / "splits.json")
indices = record["indices"]["development"][:args.limit]
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
rows = []
jobs = [(idx, 3) for idx in indices]
DATA = load_dataset(record["dataset"], split=record["split"], revision=record["revision"])
for bright in (0, 20, 40, 60):
    for contrast in (1.0, 1.3, 1.6):
        for sharpen in (0, 1, 2):
            sweep.DATA = DATA
            sweep.SETTINGS = {**base, "enhancement": enh(bright, contrast, sharpen)}
            sweep.MODEL_DIR = args.model_dir
            with Pool(args.workers) as pool:
                cards = pd.DataFrame(list(tqdm(pool.imap(sweep.score_card, jobs, chunksize=4),
                                               total=len(jobs), desc=f"b{bright} c{contrast} s{sharpen}")))
            rows.append({"brightness": bright, "contrast": contrast, "sharpen": sharpen,
                         "field_exact": cards[FIELDS].sum().sum() / cards[FIELDS].count().sum(),
                         "pass_A4": cards["A4"].mean()})

tab = pd.DataFrame(rows).sort_values(["field_exact", "pass_A4"], ascending=False)
tab.to_csv(out / "search.csv", index=False, float_format="%.4f")
print(tab.head(5).to_string(index=False))
print("saved", out / "search.csv")
