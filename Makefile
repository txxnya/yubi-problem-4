
.PHONY: run test benchmark

run:
	PYTHONPATH=src python3 -m voiceguard.cli audit --input data/sample_calls.jsonl --output audit-results.jsonl --errors audit-errors.jsonl

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

benchmark:
	PYTHONPATH=src python3 scripts/run_benchmark.py --calls 100000

