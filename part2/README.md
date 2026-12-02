# Lab queue

## Run the file-backed service

From `part2/`:

```sh
cp .env.example .env
docker compose -f compose.single.yaml up --build -d
curl -fsS http://localhost:8000/health
```

Import the collection in `postman/`. Set its `baseUrl` to match `APP_PORT` and run the requests in order. To switch to three file-backed replicas behind Nginx, retain the named volume and switch Compose files:

```sh
docker compose -f compose.single.yaml down
docker compose up --build -d --scale app=3
docker compose ps
docker compose logs proxy
```

For a clean, separate concurrency experiment, use a unique project name and free host port:

```sh
APP_PORT=8011 docker compose -p hw2-race up --build -d --scale app=3
python tools/concurrent_join.py --url http://localhost:8011 --drain
```

The file-backed service takes an exclusive advisory lock on `queue.lock` around every read, modification, and atomic replacement of `queue.txt`. The two files share the volume. Keep the lock file in place while the service is running.

## Tests

```sh
python -m pip install -r requirements-dev.txt
pytest
```

## Redis and Prometheus

```sh
APP_PORT=8012 docker compose -p hw2-redis -f compose.redis.yaml \
  -f compose.metrics.yaml up --build -d --scale app=3
python tools/concurrent_join.py --url http://localhost:8012 --drain
```

Redis holds one list. RPUSH returns the length after insertion and LPOP removes the oldest entry atomically. The AOF on the named volume uses `appendfsync everysec`, which can lose roughly one second of accepted writes on abrupt failure. Configure the service and exporter connection through `REDIS_URL`. The published interface is the proxy and Prometheus binds to loopback. Backend scrapes address each replica by Docker DNS.

In the Prometheus UI at `http://localhost:9090`, use:

| Measurement | PromQL |
| --- | --- |
| Requests per second | `sum(rate(http_requests_total{job="app"}[1m]))` |
| Errors per second by status | `sum by (status) (rate(http_errors_total{job="app"}[1m]))` |
| Average app latency | `sum(rate(http_request_duration_seconds_sum{job="app"}[1m])) / sum(rate(http_request_duration_seconds_count{job="app"}[1m]))` |
| Estimated p95 app latency | `histogram_quantile(0.95,sum by (le) (rate(http_request_duration_seconds_bucket{job="app"}[1m])))` |
| Shared queue length | `max(queue_length{job="app"})` |
| Redis command errors from the app | `sum by (operation) (rate(queue_db_errors_total{job="app"}[1m]))` |
| Redis availability from exporter | `redis_up{job="db"}` |
| Redis memory and total commands | `redis_memory_used_bytes{job="db"}`, `redis_commands_processed_total{job="db"}` |

An empty queue is an expected HTTP 404. Group errors by status to distinguish that result, invalid requests (400), and an unavailable backend (503). The Redis command histogram covers calls from the app and includes client/network time. The HTTP histogram covers request parsing and queue work through response preparation. Exporter metrics describe Redis itself. Each replica reads the same queue length.

## GitHub releases

Configure Pages to use GitHub Actions. A default-branch push that passes CI publishes the tested queue image to GHCR, deploys a stamped copy of the static page and creates an annotated Git tag. To roll back the static page, dispatch **Deploy lab queue site from tag** from the default branch and enter a release tag. The separate greeting-image workflow publishes and verifies the slim Part 1 image.
