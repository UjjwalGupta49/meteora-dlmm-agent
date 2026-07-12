import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import scripts.incidents as incidents


class IncidentsTests(unittest.TestCase):
    def temp_root(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        return Path(td.name)

    def load_store(self, root: Path) -> dict:
        return json.loads(incidents.incidents_path(root).read_text())

    def test_creates_incident_with_required_fields(self):
        root = self.temp_root()
        incident_id = incidents.upsert_incident(
            root,
            severity="P1",
            event="watcher_job_error",
            message="meteora-market-watch: boom",
            dedupe_key="watcher_job_error:meteora-market-watch",
            now_ms=1_000,
        )
        self.assertTrue(incident_id.startswith("INC-"))
        store = self.load_store(root)
        self.assertEqual(len(store["incidents"]), 1)
        row = store["incidents"][0]
        self.assertEqual(row["id"], incident_id)
        self.assertEqual(row["severity"], "P1")
        self.assertEqual(row["event"], "watcher_job_error")
        self.assertEqual(row["message"], "meteora-market-watch: boom")
        self.assertEqual(row["dedupe_key"], "watcher_job_error:meteora-market-watch")
        self.assertEqual(row["opened_at_ms"], 1_000)
        self.assertEqual(row["last_seen_at_ms"], 1_000)
        self.assertEqual(row["occurrence_count"], 1)
        self.assertEqual(row["status"], "open")

    def test_same_dedupe_key_reuses_id_and_increments_count(self):
        root = self.temp_root()
        first_id = incidents.upsert_incident(
            root,
            severity="P1",
            event="watcher_health_unreadable",
            message="first",
            dedupe_key="watcher_health_unreadable",
            now_ms=1_000,
        )
        second_id = incidents.upsert_incident(
            root,
            severity="P1",
            event="watcher_health_unreadable",
            message="second",
            dedupe_key="watcher_health_unreadable",
            now_ms=2_000,
        )
        self.assertEqual(first_id, second_id)
        store = self.load_store(root)
        self.assertEqual(len(store["incidents"]), 1)
        row = store["incidents"][0]
        self.assertEqual(row["occurrence_count"], 2)
        self.assertEqual(row["opened_at_ms"], 1_000)
        self.assertEqual(row["last_seen_at_ms"], 2_000)
        self.assertEqual(row["message"], "second")

    def test_bounded_retention_keeps_recent_incidents(self):
        root = self.temp_root()
        for idx in range(incidents.MAX_INCIDENTS + 5):
            incidents.upsert_incident(
                root,
                severity="P2",
                event="test_event",
                message=f"msg-{idx}",
                dedupe_key=f"dedupe-{idx}",
                now_ms=idx,
            )
        store = self.load_store(root)
        self.assertEqual(len(store["incidents"]), incidents.MAX_INCIDENTS)
        last_seen = [row["last_seen_at_ms"] for row in store["incidents"]]
        self.assertEqual(last_seen, sorted(last_seen, reverse=True))
        self.assertNotIn("dedupe-0", {row["dedupe_key"] for row in store["incidents"]})

    def test_incident_id_is_deterministic_from_dedupe_key(self):
        root = self.temp_root()
        dedupe_key = "watcher_job_missing:meteora-trade-decision"
        incident_id = incidents.upsert_incident(
            root,
            severity="P1",
            event="watcher_job_missing",
            message="missing",
            dedupe_key=dedupe_key,
            now_ms=1,
        )
        digest = hashlib.sha256(dedupe_key.encode()).hexdigest()[:8]
        self.assertEqual(incident_id, f"INC-{digest}")


if __name__ == "__main__":
    unittest.main()
