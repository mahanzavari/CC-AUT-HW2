"""Redis FIFO operations. Mutating commands are sent once."""

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from app.queue import validate_name


class RedisQueue:
    key = "lab-queue"

    def __init__(self, url, metrics):
        self.client = Redis.from_url(
            url, decode_responses=True, socket_connect_timeout=1, socket_timeout=1,
            retry=Retry(NoBackoff(), 0),
        )
        self.metrics = metrics

    def _run(self, operation, command, *args):
        try:
            with self.metrics.db_duration.labels(operation).time():
                return command(self.key, *args)
        except RedisError as error:
            self.metrics.db_errors.labels(operation).inc()
            raise OSError("Redis unavailable") from error

    def join(self, name):
        return self._run("join", self.client.rpush, validate_name(name))

    def take(self):
        name = self._run("next", self.client.lpop)
        if name is None:
            raise LookupError("empty")
        return name

    def length(self):
        return self._run("length", self.client.llen)
