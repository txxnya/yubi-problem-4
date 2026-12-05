.PHONY: run test benchmark

run:
	PYTHONPATH=src python -m voiceguard.cli audit --input data/sample_calls.jsonl --output audit-results.jsonl --errors audit-errors.jsonl

test:
	PYTHONPATH=src python -m unittest discover -s tests -v

benchmark:
	PYTHONPATH=src python scripts/run_benchmark.py --calls 100000
