import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from assistant_local import explain
from insights import diagnose, simulate
from posture import audit
from telemetry import configure


class Operations(unittest.TestCase):
    def setUp(self):
        self.row = {"code": 200, "ms": 5, "cpu": 3, "ram": 50}

    def test_budget(self):
        failed = dict(self.row, code=500)
        self.assertEqual(diagnose([self.row] * 199 + [failed])["remaining"], 0)
        self.assertEqual(diagnose([self.row] * 198 + [failed])["remaining"], -1)

    def test_empty(self):
        self.assertIsNone(diagnose([])["remaining"])

    def test_no_spike(self):
        self.assertFalse(diagnose([self.row] * 50)["alerts"])

    def test_warmup(self):
        self.assertFalse(diagnose([self.row] * 19 + [dict(self.row, cpu=99)])["alerts"])

    def test_scenarios(self):
        for name in ("cpu", "memory", "timeout", "latency"):
            with self.subTest(name=name):
                self.assertTrue(simulate(name)["alerts"])

    def test_config(self):
        checks = audit()["checks"]
        self.assertEqual(len(checks), 7)
        self.assertTrue(all(checks.values()))

    def test_missing(self):
        with TemporaryDirectory() as d:
            self.assertFalse(audit(Path(d))["checks"])

    @patch.dict(os.environ, {}, clear=True)
    def test_tracing_disabled(self):
        self.assertIsNone(configure())

    @patch.dict(os.environ, {"ORBIT_OLLAMA_MODEL": "test"})
    @patch("assistant_local.build_opener")
    def test_model_mock(self, build):
        response = MagicMock()
        build.return_value.open.return_value.__enter__.return_value = response
        response.read.return_value = b'{"response":"Check logs"}'
        self.assertEqual(explain(["Spike"]), "Check logs")
        self.assertEqual(
            build.return_value.open.call_args.args[0].full_url,
            "http://127.0.0.1:11434/api/generate",
        )
