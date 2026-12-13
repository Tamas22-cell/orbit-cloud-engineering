"""Receive a real OTLP trace in a temporary loopback HTTP server."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import patch

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)

from telemetry import configure


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        message = ExportTraceServiceRequest.FromString(
            self.rfile.read(int(self.headers["Content-Length"]))
        )
        self.server.names.extend(
            span.name
            for resource in message.resource_spans
            for scope in resource.scope_spans
            for span in scope.spans
        )
        self.send_response(200)
        self.end_headers()


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 0), Receiver) as server:
        server.names = []
        Thread(target=server.serve_forever, daemon=True).start()
        with patch.dict(
            os.environ,
            {
                "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": f"http://127.0.0.1:{server.server_port}/v1/traces",
                "NO_PROXY": "127.0.0.1",
            },
            clear=True,
        ):
            provider = configure()
            with provider.get_tracer("test").start_as_current_span("orbit.test"):
                pass
            provider.shutdown()
        server.shutdown()
        assert server.names == ["orbit.test"]
        print("OTLP delivery passed")
