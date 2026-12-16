# code responsible to send for each degradation level all 2000 test cards through the pipeline
# written by Nizar Talty on 15th of Dec, 2026

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from datasets import load_dataset
from tqdm import tqdm

# fix added by claude opus 5.5
ICP = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ICP), str(ICP / "service")]
# -------------

from assertions import check_assertions
from degrade import degrade
from image import process_image
from metrics import assign_fields, required_metrics
from ocr import run_ocr_detailed
from pipeline import find_fields
from prepare_splits import load_record

DATA, SETTINGS, MODEL_DIR = None, None, None

def score_card(job):
    idx, lvl = job

    row=DATA[idx]
    annotations=row['ocr']
    if isinstance(annotations, str): annotations=json.loads(annotations)

    original_img = np.asarray(row['image'].convert('RGB'))
    img=degrade(original_img, lvl)

    start=time.perf_counter()
    results=run_ocr_detailed(process_image(img, SETTINGS), settings=SETTINGS, model_dir=MODEL_DIR)
    s = time.perf_counter()-start

    # acc metrics (offline)
    per_field=required_metrics(assign_fields(results['detections'], annotations),annotations)['per_class']

    # online assertions
    checks=check_assertions(find_fields(results['detections']))
    c=[d['confidence'] for d in results['detections'] if d['confidence'] is not None] # get the confidences for alternative signal
    conf=float(np.mean(c)) if c else 0.0

    card_results = {'index': idx, 'level': lvl, 'seconds': s, 'confidence':conf}

    card_results.update({name: hit if total else None for name, (hit, total) in per_field.items()})
    card_results.update({key: int(passed) for key, passed in checks.items()})

    return card_results

def main():
    global DATA, SETTINGS, MODEL_DIR

    parser=argparse.ArgumentParser()
    parser.add_argument("--variant", required=True)# i am using blue_tesseract_psm6 or blue_easyocr
    parser.add_argument("--levels", default="0,1,2,3,4")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--model-dir", default=str(ICP / "models"))
    parser.add_argument("--out", default=str(ICP / "m3/results/t1"))
    args = parser.parse_args()

    variants=json.loads((ICP / "service/t7/variants.json").read_text())
    # fetch setting for the selected variant
    SETTINGS=next(v for v in variants if v['name']==args.variant)
    MODEL_DIR=args.model_dir
    record=load_record(ICP/'splits.json')
    indices=record['indices']['test'][:args.limit]
    DATA=load_dataset(record['dataset'],split=record['split'], revision=record['revision'])

    out_path=Path(args.out)
    out_path.mkdir(parents=True,exist_ok=True)

    # asked claude how to the multithreading
    with Pool(args.workers) as pool:
        for lvl in map(int, args.levels.split(",")):
            path = out_path / f"{args.variant}_L{lvl}.csv"
            if path.exists():
                print("skip, already done:", path)
                continue
            jobs = [(index, lvl) for index in indices]
            rows = list(tqdm(pool.imap(score_card, jobs, chunksize=4), total=len(jobs), desc=f"{args.variant} L{lvl}"))
            pd.DataFrame(rows).to_csv(path, index=False)
            print("saved", path)

if __name__=='__main__':
    main()
