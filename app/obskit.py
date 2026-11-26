"""svn-obskit integration: reports this process to the OBS platform (a heartbeat so the service shows
up under Services, plus trace/correlation ids through ObservabilityMiddleware -- see app/main.py).

Fail-open on purpose: if the SDK isn't installed, the OBSKIT_* config is missing or invalid, or the
platform is unreachable, the service runs exactly as before -- observability must never be the reason
a subtitle request fails. Registration is refused (not attempted) under an unstable identity, because
a throwaway instance id leaves ghost instances UNHEALTHY on the platform.

The SDK reads its own OBSKIT_* env vars (see .env.example). With OBSKIT_PLATFORM_URL / OBSKIT_API_KEY
unset (tests, local runs) nothing is sent anywhere.
"""
import atexit
import importlib.util
import logging
import os
import re
import socket
from contextlib import asynccontextmanager

from fastapi import FastAPI

logger = logging.getLogger('subtitle-service')

SERVICE_NAME = 'subtitle-service'

_INSTANCE_RE = re.compile(r'^[a-z][a-z0-9]*(-[a-z0-9]+)+$')


def instance_id_problem(instance_id, environment):
    """Client-side naming rules (stable identity). Returns why registration must be refused, else None.

    - OBSKIT_INSTANCE_ID is a fixed `<service>-<role>[-<n>]` (subtitle-service-api): never a pid,
      random value, timestamp or hostname.
    - OBSKIT_ENVIRONMENT is explicit: development and production must not split into two services.
    """
    if not instance_id:
        return 'OBSKIT_INSTANCE_ID is not set (use a fixed id like subtitle-service-api)'
    if not _INSTANCE_RE.match(instance_id):
        return (
            f"OBSKIT_INSTANCE_ID '{instance_id}' must look like <service>-<role>[-<n>] "
            '(lowercase, hyphens)'
        )
    for part in instance_id.split('-'):
        if (part.isdigit() and len(part) >= 4) or re.fullmatch(r'[0-9a-f]{8,}', part):
            return (
                f"OBSKIT_INSTANCE_ID '{instance_id}' looks like a pid/timestamp/random value; "
                'use a stable replica index (-1, -2)'
            )
    if instance_id == socket.gethostname().lower():
        return 'OBSKIT_INSTANCE_ID must not be the hostname (it changes when the host is recreated)'
    if not environment:
        return "OBSKIT_ENVIRONMENT is not set (use 'development' on dev machines, 'production' in prod)"
    return None


def enabled():
    return bool(os.environ.get('OBSKIT_PLATFORM_URL') and os.environ.get('OBSKIT_API_KEY'))


def will_register():
    """True when this process will report: config present, identity valid, SDK installed (decides
    whether ObservabilityMiddleware is added -- it needs the SDK importable)."""
    if not enabled() or importlib.util.find_spec('svn_obskit') is None:
        return False
    problem = instance_id_problem(os.environ.get('OBSKIT_INSTANCE_ID'), os.environ.get('OBSKIT_ENVIRONMENT'))
    return problem is None


class ObskitReporter:
    def __init__(self):
        self._obs = None

    def start(self):
        if not enabled():
            return
        problem = instance_id_problem(
            os.environ.get('OBSKIT_INSTANCE_ID'), os.environ.get('OBSKIT_ENVIRONMENT'),
        )
        if problem:
            logger.warning('obskit disabled: %s', problem)
            return
        try:
            from svn_obskit import Observability

            self._drop_busy_metrics_port()
            self._obs = Observability(SERVICE_NAME)
            self._obs.initialize()  # registers the service, installs JSON logging, starts heartbeats
            atexit.register(self.stop)  # last resort if the process exits without reaching stop()
        except Exception as error:  # noqa: BLE001 -- never block the service on observability
            logger.warning('obskit disabled: %s: %s', type(error).__name__, error)
            self.stop()  # do not leave a half-started SDK heartbeating under a failed setup

    @staticmethod
    def _drop_busy_metrics_port():
        """initialize() serves Prometheus on OBSKIT_METRICS_PORT and raises if it is taken, which would
        abort registration. Metrics are optional, reporting is not: drop the port and carry on."""
        port = os.environ.get('OBSKIT_METRICS_PORT')
        if not port:
            return
        try:
            with socket.socket() as probe:
                probe.bind(('0.0.0.0', int(port)))  # bind probe only, never listens
        except (OSError, ValueError) as error:
            logger.warning('obskit metrics port %s unavailable (%s); continuing without Prometheus', port, error)
            os.environ.pop('OBSKIT_METRICS_PORT', None)

    def mount_metrics(self, app):
        """GET /metrics (Prometheus, open like /health; the service listens on localhost only). No-op when
        the SDK is inactive or svn-obskit[metrics] is not installed."""
        if self._obs is None:
            return
        try:
            self._obs.mount_metrics(app)
        except Exception as error:  # noqa: BLE001
            logger.warning('obskit metrics route not mounted: %s: %s', type(error).__name__, error)

    def stop(self):
        obs, self._obs = self._obs, None  # idempotent: shutdown and atexit may both call
        if obs is None:
            return
        try:
            obs.shutdown()  # heartbeat with stopping=true so the instance shows STOPPED
        except Exception as error:  # noqa: BLE001
            logger.warning('obskit shutdown failed: %s: %s', type(error).__name__, error)


@asynccontextmanager
async def observability_lifespan(app: FastAPI):
    reporter = ObskitReporter()
    reporter.start()
    reporter.mount_metrics(app)
    app.state.obs = reporter
    try:
        yield
    finally:
        reporter.stop()
