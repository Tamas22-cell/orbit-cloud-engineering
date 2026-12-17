import sqlite3
import unittest
from unittest.mock import patch, Mock

from fastapi import HTTPException
import app


class ProductionHardeningTests(unittest.TestCase):
    def test_readiness_storage_failure(self):
        with patch.object(app.app.state, "collector", Mock(done=lambda: False), create=True), patch.object(app, "report", side_effect=sqlite3.OperationalError("private fixture")):
            response = app.ready()
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.body, b"waiting")
            self.assertEqual(app.health().status_code, 200)

    def test_missing_collector(self):
        with patch.object(app.app.state, "collector", None, create=True):
            self.assertEqual(app.ready().status_code, 503)

    def test_status_and_metrics_sanitized(self):
        with patch.object(app, "PUBLIC", False), patch.object(app, "report", side_effect=sqlite3.OperationalError("private fixture")):
            for endpoint in (app.status, app.metrics):
                with self.assertRaises(HTTPException) as ctx:
                    endpoint()
                self.assertEqual(ctx.exception.status_code, 503)
                self.assertEqual(ctx.exception.detail, "Telemetry temporarily unavailable")
                self.assertEqual(ctx.exception.headers["Retry-After"], "15")
