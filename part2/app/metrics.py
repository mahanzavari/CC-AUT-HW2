"""Per-replica HTTP and Redis metrics for Prometheus."""

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

BUCKETS = (0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5)


class Metrics:
    content_type = CONTENT_TYPE_LATEST

    def __init__(self):
        self.registry = CollectorRegistry()
        labels = ("method", "route", "status")
        self.requests = Counter("http_requests_total", "HTTP responses", labels,
                                registry=self.registry)
        self.duration = Histogram("http_request_duration_seconds", "HTTP handler time",
                                  labels, buckets=BUCKETS, registry=self.registry)
        self.errors = Counter("http_errors_total", "HTTP 4xx and 5xx responses", labels,
                              registry=self.registry)
        self.db_duration = Histogram("queue_db_operation_duration_seconds",
                                     "Redis call time as seen by the app", ("operation",),
                                     buckets=BUCKETS, registry=self.registry)
        self.db_errors = Counter("queue_db_errors_total", "Redis call failures",
                                 ("operation",), registry=self.registry)
        self.queue_length = Gauge("queue_length", "Entries in the shared queue",
                                  registry=self.registry)
        # Publish zero values before the first error so rate() can see that increment.
        for method, route, statuses in (
            ("GET", "/health", ("200",)),
            ("POST", "/join", ("200", "400", "503")),
            ("POST", "/next", ("200", "404", "503")),
        ):
            for status in statuses:
                self.requests.labels(method, route, status)
                self.duration.labels(method, route, status)
                if int(status) >= 400:
                    self.errors.labels(method, route, status)
        for operation in ("join", "next", "length"):
            self.db_errors.labels(operation)

    def attach(self, length):
        def sample_length():
            try:
                return length()
            except OSError:
                # A failed lookup must not appear as an empty queue.
                return float("nan")

        self.queue_length.set_function(sample_length)

    def observe(self, method, route, status, seconds):
        values = (method, route, str(status))
        self.requests.labels(*values).inc()
        self.duration.labels(*values).observe(seconds)
        if status >= 400:
            self.errors.labels(*values).inc()

    def render(self):
        return generate_latest(self.registry)
