import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import recovery


class OrbitTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        mock = patch.object(app, "DB", self.root / "test.db")
        mock.start()
        self.addCleanup(mock.stop)
        app.initialize()

    def test_empty(self):
        self.assertIsNone(app.report()["success"])
        self.assertTrue(app.report()["stale"])

    def test_metrics(self):
        app.record(200, 2, 4, 50)
        app.record(0, 3000, 3, 51)
        self.assertEqual(app.report()["success"], 50)
        self.assertEqual(app.report()["p95"], 2)
        self.assertIn(b"cloud_up 0", app.metrics().body)

    def test_p95(self):
        for i in range(20):
            app.record(200, i + 1, 0, 20)
        self.assertEqual(app.report()["p95"], 19)

    def test_retention(self):
        with patch("app.time.time", return_value=time.time() - 90000):
            app.record(200, 1, 1, 1)
        app.record(500, 1, 1, 1)
        self.assertEqual(app.report()["count"], 1)
        self.assertIsNone(app.report()["p95"])

    def test_stale(self):
        app.record(200, 1, 1, 1)
        with patch("app.time.time", return_value=time.time() + 50):
            self.assertTrue(app.report()["stale"])
            self.assertIn(b"cloud_up 0", app.metrics().body)

    def test_restore(self):
        app.record(200, 1, 1, 1)
        backup = self.root / "safe.db"
        recovery.copy(app.DB, backup)
        with self.assertRaises(FileExistsError):
            recovery.copy(backup, app.DB)
        with patch.object(app, "DB", self.root / "restored.db"):
            recovery.copy(backup, app.DB)
            self.assertEqual(app.report()["count"], 1)

    def test_invalid_backup(self):
        with self.assertRaises(sqlite3.DatabaseError):
            recovery.copy(Path(__file__), self.root / "bad.db")
        self.assertFalse((self.root / "bad.db").exists())

    def test_health(self):
        self.assertEqual(app.health().body, b"ok")
