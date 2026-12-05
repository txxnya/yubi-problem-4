FROM python:3.12.8-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app
COPY pyproject.toml requirements.txt ./
COPY src ./src
COPY data ./data
COPY tests ./tests
COPY README.md SUBMISSION.md ./

CMD ["python", "-m", "voiceguard.cli", "audit", "--input", "data/sample_calls.jsonl", "--output", "/output/audit-results.jsonl", "--errors", "/output/audit-errors.jsonl"]
