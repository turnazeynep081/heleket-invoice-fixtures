"""Negative tests: the replay must reject deliveries that pass the signature but
disagree with the invoice.

Tampering alone proves nothing here — any change breaks the signature. These tests
re-sign the mutated payload with the published fixture key, so the only thing left
to catch the change is the financial guard itself.
"""

import base64
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import json

REPO = Path(__file__).resolve().parent.parent
KEY = "b41d8f6c2a97e3501d4f8c6b3e09a752"


def sign(raw_payload: str) -> str:
    return hashlib.md5((base64.b64encode(raw_payload.encode()).decode() + KEY).encode()).hexdigest()


def raw_payload(line: str) -> str:
    start = line.index('"payload":') + len('"payload":')
    depth = 0
    for pos in range(start, len(line)):
        if line[pos] == "{":
            depth += 1
        elif line[pos] == "}":
            depth -= 1
            if depth == 0:
                return line[start:pos + 1]
    raise AssertionError("no payload")


class FinancialGuards(unittest.TestCase):
    def run_mutated(self, mutate):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "repo"
            shutil.copytree(REPO, copy, ignore=shutil.ignore_patterns(".git"))
            ndjson = copy / "fixtures/webhook-events.ndjson"
            lines = ndjson.read_text(encoding="utf-8").split("\n")
            out = []
            for line in lines:
                if not line.strip():
                    out.append(line)
                    continue
                payload = raw_payload(line)
                changed = mutate(payload)
                if changed != payload:
                    line = line.replace(payload, changed).replace(
                        re.search(r'"sign":"[0-9a-f]+"', line).group(0), f'"sign":"{sign(changed)}"'
                    )
                out.append(line)
            ndjson.write_text("\n".join(out), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(copy / "examples/replay-events.py")],
                capture_output=True, text=True, timeout=60, cwd=str(copy),
            )

    def test_wrong_currency_is_caught(self):
        proc = self.run_mutated(lambda p: p.replace('"currency":"USDT"', '"currency":"USDC"', 1))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("currency", proc.stdout)

    def test_short_payment_is_caught(self):
        def short(p):
            if '"payment_status":"paid"' not in p:
                return p
            return p.replace('"amount":"15.00"', '"amount":"14.00"', 1)
        proc = self.run_mutated(short)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("amount", proc.stdout)

    def test_wrong_invoice_uuid_is_caught(self):
        proc = self.run_mutated(lambda p: p.replace('"invoice_id":"1f3a7c2e', '"invoice_id":"0000000', 1))
        self.assertNotEqual(proc.returncode, 0)

    def test_stringified_false_is_not_read_truthily(self):
        def stringify(p):
            if '"payment_status":"paid"' not in p:
                return p
            return p.replace('"is_final":true', '"is_final":"false"', 1)
        proc = self.run_mutated(stringify)
        self.assertNotEqual(proc.returncode, 0, "is_final as the string \"false\" was treated as true")


if __name__ == "__main__":
    unittest.main()
