"""Run with desktop dependencies installed and Ultron closed. No live model required."""

import os
import statistics
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from ultron import ultron_desktop as desktop
from ultron.server import ultron_brain as brain


class Reply(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        data = b'data: {"choices":[{"delta":{"content":"hello"}}]}\n\ndata: [DONE]\n\n'
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Server(ThreadingHTTPServer):
    connections = 0

    def get_request(self):
        sock = super().get_request()
        self.connections += 1
        return sock


def measure() -> None:
    with Server(("127.0.0.1", 0), Reply) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = (f"http://127.0.0.1:{server.server_port}", {}, "fake")
        durations = []
        try:
            with patch.object(brain, "_endpoint", return_value=endpoint):
                for _ in range(31):
                    started = time.perf_counter()
                    messages = [{"role": "user", "content": "hi"}]
                    if list(brain._chat_stream(messages, False)) != ["hello"]:
                        raise RuntimeError("Unexpected model output")
                    durations.append((time.perf_counter() - started) * 1000)
        finally:
            server.shutdown()
            thread.join()
        print(f"Median of 30 warm replies {statistics.median(durations[1:]):.2f} ms")
        print(f"Connections for 31 requests {server.connections}")

    scans = []
    for _ in range(5):
        started = time.perf_counter()
        if hasattr(desktop, "_find_hud"):
            port = desktop._find_hud()
        else:  # Run this same benchmark against the earlier checkout.
            port = next((p for p in range(5173, 5183) if desktop._is_hud(p)), None)
        if port:
            raise RuntimeError("Close Ultron before timing empty HUD scans")
        scans.append((time.perf_counter() - started) * 1000)
    print(f"Median of 5 HUD scans {statistics.median(scans):.2f} ms")


if __name__ == "__main__":
    with patch.dict(
        os.environ, ULTRON_PROVIDER="custom", NO_PROXY="*", ULTRON_HUD_PORT=""
    ):
        measure()
