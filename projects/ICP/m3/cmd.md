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