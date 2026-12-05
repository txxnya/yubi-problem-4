import json
import tempfile
import unittest
from pathlib import Path

from voiceguard.streaming import audit_jsonl


class StreamingTests(unittest.TestCase):
    def test_streaming_writes_results_and_quarantines_invalid_lines(self):
        good = {
            "call_id": "OK-1",
            "agent_id": "A-1",
            "started_at": "2026-12-05T10:00:00Z",
            "transcript": [{"speaker": "agent", "text": "Hello", "at_ms": 1}],
            "events": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "calls.jsonl"
            output = root / "results.jsonl"
            errors = root / "errors.jsonl"
            source.write_text(json.dumps(good) + "\n" + "{bad-json}\n", encoding="utf-8")

            summary = audit_jsonl(source, output, errors)

            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            error_rows = [json.loads(line) for line in errors.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["call_id"], "OK-1")
            self.assertEqual(summary["calls_processed"], 1)
            self.assertEqual(summary["invalid_records"], 1)
            self.assertEqual(len(error_rows), 1)
            self.assertEqual(error_rows[0]["line"], 2)


if __name__ == "__main__":
    unittest.main()
