"""Plain-text HTTP API for the lab queue."""

import json
import os
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

from app.queue import join, take

ROUTES = {"/health", "/join", "/next", "/metrics"}


class QueueServer(ThreadingHTTPServer):
    request_queue_size = 512


def serve(host: str, port: int, data_dir: str) -> None:
    directory = Path(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "queue.txt"
    enqueue, dequeue = partial(join, path), partial(take, path)
    redis_url = os.environ.get("REDIS_URL")
    metrics = None
    if redis_url:
        from app.metrics import Metrics
        from app.redis_backend import RedisQueue

        metrics = Metrics()
        backend = RedisQueue(redis_url, metrics)
        metrics.attach(backend.length)
        enqueue, dequeue = backend.join, backend.take

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.handle_route()

        def do_POST(self) -> None:
            self.handle_route()

        def handle_route(self) -> None:
            start = perf_counter()
            route = urlsplit(self.path).path
            if route == "/metrics" and self.command == "GET" and metrics:
                self.reply(200, metrics.render(), metrics.content_type)
                return
            try:
                status, body = self.dispatch(route)
            except OSError:
                self.log_error("queue storage unavailable")
                status, body = 503, "unavailable"
            if metrics:
                metrics.observe(self.command, route if route in ROUTES else "unknown",
                                status, perf_counter() - start)
            self.reply(status, body.encode("utf-8"))

        def dispatch(self, route: str) -> tuple[int, str]:
            if (self.command, route) == ("GET", "/health"):
                return 200, "ok"
            if (self.command, route) == ("POST", "/join"):
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 8192:
                        raise ValueError("invalid body length")
                    payload = json.loads(self.rfile.read(size))
                    if not isinstance(payload, dict):
                        raise TypeError("expected an object")
                    return 200, str(enqueue(payload.get("name")))
                except (ValueError, TypeError, RecursionError):
                    return 400, "invalid name"
            if (self.command, route) == ("POST", "/next"):
                try:
                    return 200, dequeue()
                except LookupError:
                    return 404, "empty"
            return 404, "not found"

        def reply(self, status: int, body: bytes,
                  content_type: str = "text/plain; charset=utf-8") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with QueueServer((host, port), Handler) as server:
        server.serve_forever()


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR", "/data")
    serve("0.0.0.0", port, data_dir)


if __name__ == "__main__":
    main()
