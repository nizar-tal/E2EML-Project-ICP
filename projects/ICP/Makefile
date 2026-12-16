# one entry point for m3, run on the vm from ~/icp/T3
# written by Ishan Pathak on the 16th of December 2026

D = docker run --rm -u $$(id -u):$$(id -g) -e HOME=/tmp -e HF_HOME=/hf -e ICP_PATH=/work -v $$HOME/icp/T3:/work -v $$HOME/icp/cache/hf:/hf -w /work icp-ocr:dev
DN = docker run --rm --network host -u $$(id -u):$$(id -g) -e HOME=/tmp -v $$HOME/icp/T3:/work -w /work icp-ocr:dev
RUN = python3 service/profile/run_point.py --variant blue_tesseract_psm6 --replicas 4 --rate 3 --warmup 0 --seed 8001 --start 0 --slo-ms 1079.3

.PHONY: all m3 t1 t2 t3 b1 pf figures
all: m3

m3: t1 t2 t3 b1 figures

t1:
	$(D) python m3/01_t1_sweep.py --variant blue_tesseract_psm6 --workers 44
	$(D) python m3/01_t1_sweep.py --variant blue_easyocr --workers 40

t2:
	$(RUN) --duration 1200 --tag t2-clean --runs-dir $$HOME/icp/T3/m3/results/t2
	sleep 180
	$(RUN) --duration 1200 --drift-level 3 --drift-after 600 --tag t2-drift --runs-dir $$HOME/icp/T3/m3/results/t2

t3:
	$(D) python m3/04_t3_search.py --workers 44
	$(D) python m3/01_t1_sweep.py --variant blue_tesseract_psm6_repair --workers 44 --out m3/results/t3
	sleep 180
	# in make the watcher does the switch, in our run we typed it by hand (see cmd.md)
	python3 m3/07_b1_auto.py --out m3/results/t3/switch.txt & $(RUN) --duration 900 --drift-level 3 --drift-after 300 --tag t3-switch --runs-dir $$HOME/icp/T3/m3/results/t3 ; wait
	kubectl -n icp set env deploy/icp-ocr VARIANT=blue_tesseract_psm6 && kubectl -n icp rollout status deploy/icp-ocr

b1:
	sleep 180
	python3 m3/07_b1_auto.py --out m3/results/b1/switch.txt & $(RUN) --duration 900 --drift-level 3 --drift-after 300 --tag b1-auto --runs-dir $$HOME/icp/T3/m3/results/b1 ; wait
	kubectl -n icp set env deploy/icp-ocr VARIANT=blue_tesseract_psm6 && kubectl -n icp rollout status deploy/icp-ocr

pf:
	kubectl -n icp port-forward svc/prometheus 9090:9090 >/dev/null 2>&1 &
	until curl -s localhost:9090/-/ready; do sleep 2; done

figures: pf
	$(D) python m3/02_t1_report.py
	$(DN) python m3/03_t2_results.py
	$(D) python m3/05_t3_robust.py
	$(DN) python m3/06_t3_results.py
	$(DN) python m3/06_t3_results.py --tag b1-auto --dir results/b1
	pkill -f "[p]ort-forward svc/prometheus" || true
