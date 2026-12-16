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

