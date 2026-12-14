"""Contract test between examples/handler.ts and docs/schema.sql.

The SQL strings live in TypeScript, so they cannot be imported here. They are
extracted from the source and executed against a real SQLite database built from
the published schema — which is the only way this pair can be proven to agree.

This test exists because the first published revision did not agree: the insert
omitted `delivered_at` while the column was NOT NULL, so every correctly signed
event died on the first statement.
"""

import re
import sqlite3
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HANDLER = REPO / "examples" / "handler.ts"
SCHEMA = REPO / "docs" / "schema.sql"


def sql_constant(name: str) -> str:
    source = HANDLER.read_text(encoding="utf-8")
    match = re.search(rf"const {name} = `(.*?)`;", source, re.S)
    if not match:
        raise AssertionError(f"{name} not found in handler.ts")
    return match.group(1)


class HandlerSchemaContract(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))

    def tearDown(self):
        self.db.close()

    def insert_event(self, event_id="whe-1", status="paid", final=1):
        self.db.execute(
            sql_constant("INSERT_EVENT_SQL"),
            [event_id, "ORD-1", status, final, None, None, "2026-12-14T00:00:00Z"],
        )

    def test_insert_from_handler_satisfies_the_schema(self):
        """Would have caught the delivered_at mismatch."""
        self.insert_event()
        row = self.db.execute("select event_id, delivered_at from heleket_webhook_events").fetchone()
        self.assertEqual(row["event_id"], "whe-1")
        self.assertTrue(row["delivered_at"])

    def test_delivery_row_keeps_the_raw_body_and_signature(self):
        """A resend must be storable and re-verifiable, not collapsed."""
        sql = sql_constant("INSERT_DELIVERY_SQL")
        self.db.execute(sql, [
            "whe-1", "ORD-1", "paid", 1, None, None, "deadbeef", '{"a":1}', "2026-12-14T00:00:00Z",
        ])
        self.db.execute(sql, [
            "whe-1", "ORD-1", "paid", 1, None, None, "deadbeef", '{"a":1}', "2026-12-14T00:00:20Z",
        ])
        rows = self.db.execute(
            "select raw_body, sign, delivered_at from heleket_webhook_deliveries order by delivered_at"
        ).fetchall()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["raw_body"], '{"a":1}')
        self.assertEqual(rows[0]["sign"], "deadbeef")

    def test_verified_payment_gate(self):
        """paid + is_final alone must not be enough: a verified row is required."""
        self.db.execute(
            "insert into heleket_verified_payments (order_id, payer_txid) values ('ORD-1', ?)",
            ["a" * 64],
        )
        hit = self.db.execute(sql_constant("VERIFIED_SQL"), ["ORD-1", "a" * 64]).fetchall()
        miss = self.db.execute(sql_constant("VERIFIED_SQL"), ["ORD-1", "b" * 64]).fetchall()
        self.assertEqual(len(hit), 1)
        self.assertEqual(len(miss), 0)

    def test_attempts_and_last_error_exist_for_the_worker(self):
        self.db.execute("insert into heleket_fulfilment (order_id) values ('ORD-1')")
        self.db.execute("update heleket_fulfilment set attempts = attempts + 1, last_error = ? where order_id = 'ORD-1'", ["boom"])
        row = self.db.execute("select attempts, last_error from heleket_fulfilment where order_id = 'ORD-1'").fetchone()
        self.assertEqual((row["attempts"], row["last_error"]), (1, "boom"))

    def test_claim_then_done_and_the_resume_list(self):
        self.insert_event()
        self.db.execute(sql_constant("CLAIM_SQL"), ["ORD-1"])
        stuck = self.db.execute(sql_constant("STUCK_SQL"), ["2999-01-01T00:00:00Z"]).fetchall()
        self.assertEqual([r["order_id"] for r in stuck], ["ORD-1"])

        self.db.execute(sql_constant("MARK_DONE_SQL"), ["2026-12-14T00:05:00Z", "ORD-1"])
        stuck = self.db.execute(sql_constant("STUCK_SQL"), ["2999-01-01T00:00:00Z"]).fetchall()
        self.assertEqual(stuck, [])

    def test_second_claim_for_the_same_order_changes_nothing(self):
        self.db.execute(sql_constant("CLAIM_SQL"), ["ORD-1"])
        again = self.db.execute(sql_constant("CLAIM_SQL"), ["ORD-1"]).fetchall()
        self.assertEqual(again, [])
        count = self.db.execute("select count(*) as n from heleket_fulfilment").fetchone()["n"]
        self.assertEqual(count, 1)

    def test_schema_rejects_a_done_row_without_a_time(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("insert into heleket_fulfilment (order_id, state) values ('ORD-1', 'done')")

    def test_schema_rejects_is_final_outside_zero_and_one(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert_event(final=7)

    def test_event_state_lookup_feeds_the_conflict_check(self):
        self.insert_event(status="paid", final=1)
        row = self.db.execute(sql_constant("EVENT_STATE_SQL"), ["whe-1"]).fetchone()
        self.assertEqual(row["payment_status"], "paid")
        self.assertEqual(row["is_final"], 1)


if __name__ == "__main__":
    unittest.main()
