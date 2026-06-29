"""End-to-end pipeline test against the bundled fixtures (demo profile, offline)."""
import tempfile
import unittest
from pathlib import Path

from pulseagent.app import run_chat, run_ingestion
from pulseagent.config import demo_settings
from pulseagent.models import PipelineStatus

ROOT = Path(__file__).resolve().parent.parent


class TestIngestionPipeline(unittest.TestCase):
    def _settings(self):
        tmp = tempfile.mkdtemp()
        return demo_settings(
            fixture_path=str(ROOT / "data" / "samples"),
            theme_store_path=str(Path(tmp) / "theme_store.json"),
            vector_store_path=str(Path(tmp) / "vector_store.json"),
            log_level="ERROR",
        )

    def test_ingestion_end_to_end(self):
        state = run_ingestion(settings=self._settings(),
                              seeded_emerging=["unauthorized", "widget", "screenreader"])
        self.assertGreater(len(state.themes), 0)
        self.assertIsNotNone(state.digest)
        self.assertIn(state.status, (PipelineStatus.OK, PipelineStatus.RESOLVING))
        self.assertTrue(all(t.is_grounded for t in state.themes))
        self.assertIsNotNone(state.metrics)
        self.assertTrue(state.metrics.all_passed)

    def test_ingestion_then_chat_shares_store(self):
        settings = self._settings()
        run_ingestion(settings=settings, seeded_emerging=["unauthorized"])
        chat = run_chat("battery and login problems", settings=settings)
        self.assertGreater(chat.retrieved.__len__(), 0)
        self.assertGreater(len(chat.themes), 0)

    def test_metrics_report_shape(self):
        state = run_ingestion(settings=self._settings())
        d = state.metrics.as_dict()
        self.assertIn("all_passed", d)
        self.assertEqual(len(d["metrics"]), 8)


if __name__ == "__main__":
    unittest.main()
