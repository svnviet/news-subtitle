"""One log line per request. Registered in app/main.py inside ObservabilityMiddleware, so the line carries
the caller's trace_id / correlation_id / workflow_run_id (svn-obskit adds them to every log record emitted
while the request's context is active). /health and /metrics are probes, not work: skipped."""
import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger('subtitle-service')

_QUIET_PATHS = frozenset({'/health', '/metrics'})


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        started_at = time.monotonic()
        response = await call_next(request)
        if request.url.path not in _QUIET_PATHS:
            duration_ms = round((time.monotonic() - started_at) * 1000)
            logger.info('%s %s -> %s (%sms)', request.method, request.url.path, response.status_code, duration_ms)
        return response
