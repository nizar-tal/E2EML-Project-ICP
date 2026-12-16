# automatic switch to the repair variant when OCRDriftA4 is firing
# written by Ishan Pathak on the 16th of December 2026

import argparse
import json
import subprocess
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--variant", default="blue_tesseract_psm6_repair")
parser.add_argument("--out", default="m3/results/b1/switch.txt")
parser.add_argument("--interval", type=float, default=2)
args = parser.parse_args()

def alerts():
    raw = subprocess.check_output(
        ["kubectl", "-n", "icp", "exec", "deploy/prometheus", "--",
         "wget", "-qO-", "localhost:9090/api/v1/alerts"],
        text=True,
    )
    # asked claude for the alerts api parsing
    return json.loads(raw)["data"]["alerts"]

def current_variant():
    return subprocess.check_output(
        ["kubectl", "-n", "icp", "get", "deploy", "icp-ocr", "-o",
         'jsonpath={.spec.template.spec.containers[0].env[?(@.name=="VARIANT")].value}'],
        text=True,
    ).strip()

out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)

while True:
    fired = [a for a in alerts()
             if a.get("labels", {}).get("alertname") == "OCRDriftA4" and a.get("state") == "firing"]
    if fired:
        now = current_variant()
        if now == args.variant:
            print("already on", args.variant)
            raise SystemExit(0)
        out.write_text(f"cmd {time.time()}\n")
        subprocess.check_call(["kubectl", "-n", "icp", "set", "env", "deploy/icp-ocr",
                               f"VARIANT={args.variant}"])
        subprocess.check_call(["kubectl", "-n", "icp", "rollout", "status", "deploy/icp-ocr",
                               "--timeout=600s"])
        with out.open("a") as f:
            f.write(f"done {time.time()}\n")
        print("switched to", args.variant)
        print(out.read_text(), end="")
        raise SystemExit(0)
    time.sleep(args.interval)
