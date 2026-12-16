#### commands I run, serves as guideline for me

```shell
rsync -av -e "ssh -i ~/.ssh/id_ed25519" \
  --exclude __pycache__ --exclude 'models*' --exclude '/results' --exclude '*.pdf' --exclude '.venv*' \
  ~/CODE/ICP-CS800106/E2EML-Project-ICP/projects/ICP/ cc@129.114.108.46:~/icp/T3/
```

below only run one
```shell
echo 'alias icp="docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HOME=/hf -e ICP_PATH=/work -v $HOME/icp/T3:/work -v $HOME/icp/cache/hf:/hf -w /work icp-ocr:dev"' >> ~/.bashrc
source ~/.bashrc
```

```shell
icp python registry.py provision-tesseract --model-dir models
icp python registry.py provision-easyocr --variants service/t7/variants.json --name blue_easyocr --model-dir models
ls -la models 
```

to check if things work:
```shell
icp python m3/01_t1_sweep.py --variant blue_tesseract_psm6 --levels 0,3 --limit 20 --workers 4 --out m3/results/smoke
icp python m3/01_t1_sweep.py --variant blue_easyocr        --levels 0,3 --limit 20 --workers 4 --out m3/results/smoke
head -3 m3/results/smoke/blue_tesseract_psm6_L3.csv
```

running T1 full run inside tmux:
```shell
tmux new -s t1
icp python m3/01_t1_sweep.py --variant blue_tesseract_psm6 --workers 44 && \
icp python m3/01_t1_sweep.py --variant blue_easyocr --workers 40 && \
icp python m3/02_t1_report.py
```


#### command i used for t2

one time
```shell
rsync -av -e "ssh -i ~/.ssh/id_ed25519" \
  --exclude __pycache__ --exclude 'models*' --exclude '/results' --exclude '*.pdf' --exclude '.venv*' \
  ~/CODE/ICP-CS800106/E2EML-Project-ICP/projects/ICP/ cc@129.114.108.46:~/icp/T3/
```

```shell
tmux new -s setup

cd ~/icp/T3 && bash service/k8s/setup_vm.sh
kubectl -n icp get pods
kubectl -n icp logs job/registry-fill | grep -i blue
```

deploy m2 config - 4 replicas of blue tess psm6:
```shell
kubectl -n icp set env deploy/icp-ocr VARIANT=blue_tesseract_psm6
bash service/k8s/scale.sh 4
kubectl -n icp logs deploy/icp-ocr | grep "registry download"   # variant=blue_tesseract_psm6
```
check that the rule ocrdrifta4 is loaded
```shell
kubectl -n icp exec deploy/prometheus -- wget -qO- localhost:9090/api/v1/rules | head -c 400; echo
```

I access grafana and prometheus using the following:

==> on my computer
```shell
ssh -i ~/.ssh/id_ed25519 -L 3000:localhost:3000 -L 9090:localhost:9090 cc@129.114.108.46 \
  'kubectl -n icp port-forward svc/grafana 3000:3000 & kubectl -n icp port-forward svc/prometheus 9090:9090'
```
==> on my computer
visiting http://localhost:3000, user `admin`, password for graphana:
```shell
ssh -i ~/.ssh/id_ed25519 cc@129.114.108.46 "kubectl -n icp get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d"; echo
```

prometheus alerts at http://localhost:9090/alerts

run 20 min of clean:
```shell
tmux new -s t2
cd ~/icp/T3
python3 service/profile/run_point.py --variant blue_tesseract_psm6 --replicas 4 --rate 3 \
  --duration 1200 --warmup 0 --seed 8001 --start 0 --slo-ms 1079.3 \
  --tag t2-clean --runs-dir $HOME/icp/T3/m3/results/t2
```

after prev step is done, I wait 3 minutes so the 2-minute window empties. Then run 2: 10 min clean + 10 min L3. we can start recording at about minute 9, and take the screenshot after the alert fires.

```shell
python3 service/profile/run_point.py --variant blue_tesseract_psm6 --replicas 4 --rate 3 \
  --duration 1200 --warmup 0 --seed 8001 --start 0 --slo-ms 1079.3 \
  --drift-level 3 --drift-after 600 \
  --tag t2-drift --runs-dir $HOME/icp/T3/m3/results/t2
```

generate the report:
```shell
cd ~/icp/T3
kubectl -n icp port-forward svc/prometheus 9090:9090 >/dev/null 2>&1 &
docker run --rm --network host -u $(id -u):$(id -g) -e HOME=/tmp -v $HOME/icp/T3:/work -w /work icp-ocr:dev python m3/03_t2_report.py
```

finally i pull the results:
```shell
rsync -av -e "ssh -i ~/.ssh/id_ed25519" \
  cc@129.114.108.46:~/icp/T3/m3/results/t2 \
  ~/CODE/ICP-CS800106/E2EML-Project-ICP/projects/ICP/m3/results/
```

#### command i used for t3

from my laptop, same excludes as before. host is icp-vm, not an ip

```shell
rsync -av \
  --exclude __pycache__ --exclude 'models*' --exclude '/results' --exclude '*.pdf' --exclude '.venv*' \
  ~/School/ETE/04_Project_ICP/E2EML-Project-ICP/projects/ICP/ icp-vm:~/icp/T3/
```

rebuild + import the image. do not re-run setup_vm.sh, it restarts prometheus

```shell
cd ~/icp/T3 && docker build -f service/Dockerfile -t icp-ocr:dev . && docker save icp-ocr:dev | sudo k3s ctr images import -
```

re-run registry only so the repair variant gets uploaded

```shell
kubectl -n icp delete job registry-fill --ignore-not-found
kubectl apply -f service/k8s/registry-job.yaml
kubectl -n icp wait --for=condition=complete job/registry-fill --timeout=900s
kubectl -n icp logs job/registry-fill | grep -i repair
```

apply the ocr deployment (rolling update)

```shell
kubectl apply -f service/k8s/ocr.yaml && kubectl -n icp rollout status deploy/icp-ocr
```

offline, using the icp alias

```shell
icp python m3/04_t3_search.py --workers 44
icp python m3/01_t1_sweep.py --variant blue_tesseract_psm6_repair --workers 44 --out m3/results/t3
icp python m3/05_t3_robust.py
```

if the 04 winner is not b20 c1.6 s1, change the repair entry in variants.json, rsync, rebuild, re-run registry

live: wait 3 min, then

```shell
tmux new -s t3
python3 service/profile/run_point.py --variant blue_tesseract_psm6 --replicas 4 --rate 3 \
  --duration 900 --warmup 0 --seed 8001 --start 0 --slo-ms 1079.3 \
  --drift-level 3 --drift-after 300 \
  --tag t3-switch --runs-dir $HOME/icp/T3/m3/results/t3
```

by hand when http://localhost:9090/alerts shows FIRING (second tmux window)

```shell
echo "cmd $(date +%s.%N)" > m3/results/t3/switch.txt
kubectl -n icp set env deploy/icp-ocr VARIANT=blue_tesseract_psm6_repair
kubectl -n icp rollout status deploy/icp-ocr
echo "done $(date +%s.%N)" >> m3/results/t3/switch.txt
```

results like t2 (port-forward prometheus first)

```shell
cd ~/icp/T3
kubectl -n icp port-forward svc/prometheus 9090:9090 >/dev/null 2>&1 &
docker run --rm --network host -u $(id -u):$(id -g) -e HOME=/tmp -v $HOME/icp/T3:/work -w /work icp-ocr:dev python m3/06_t3_results.py
```

after

```shell
kubectl -n icp set env deploy/icp-ocr VARIANT=blue_tesseract_psm6
```

pull results to my laptop

```shell
rsync -av icp-vm:~/icp/T3/m3/results/t3 \
  ~/School/ETE/04_Project_ICP/E2EML-Project-ICP/projects/ICP/m3/results/
```

#### command i used for b1

same rsync as t3

```shell
rsync -av \
  --exclude __pycache__ --exclude 'models*' --exclude '/results' --exclude '*.pdf' --exclude '.venv*' \
  ~/School/ETE/04_Project_ICP/E2EML-Project-ICP/projects/ICP/ icp-vm:~/icp/T3/
```

start the auto switch first, then the live run. do not switch by hand

```shell
cd ~/icp/T3
mkdir -p m3/results/b1
tmux new -s b1auto
python3 m3/07_b1_auto.py
```

second tmux window

```shell
tmux new -s b1live
python3 service/profile/run_point.py --variant blue_tesseract_psm6 --replicas 4 --rate 3 \
  --duration 900 --warmup 0 --seed 8001 --start 0 --slo-ms 1079.3 \
  --drift-level 3 --drift-after 300 \
  --tag b1-auto --runs-dir $HOME/icp/T3/m3/results/b1
```

results (port-forward prometheus first)

```shell
cd ~/icp/T3
kubectl -n icp port-forward svc/prometheus 9090:9090 >/dev/null 2>&1 &
docker run --rm --network host -u $(id -u):$(id -g) -e HOME=/tmp -v $HOME/icp/T3:/work -w /work icp-ocr:dev python m3/06_t3_results.py --tag b1-auto --dir results/b1
```

after

```shell
kubectl -n icp set env deploy/icp-ocr VARIANT=blue_tesseract_psm6
```

pull results to my laptop

```shell
rsync -av icp-vm:~/icp/T3/m3/results/b1 \
  ~/School/ETE/04_Project_ICP/E2EML-Project-ICP/projects/ICP/m3/results/
```

#### one entry point

run on the vm from ~/icp/T3

make m3 runs everything, this takes hours
make figures only redraws tables and plots from saved results
make t1 / t2 / t3 / b1 run one part

