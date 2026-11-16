"""Identity rules + fail-open behaviour of the svn-obskit reporter. None of these talk to a platform."""
import pytest

from app import obskit
from app.obskit import ObskitReporter, instance_id_problem, will_register


@pytest.mark.parametrize('instance_id', ['subtitle-service-api', 'subtitle-service-api-2'])
def test_stable_instance_ids_are_accepted(instance_id):
    assert instance_id_problem(instance_id, 'production') is None


@pytest.mark.parametrize('instance_id', [
    None, '', 'SubtitleService', 'subtitle', 'subtitle-service-12345', 'subtitle-service-4f2a9c1b77',
])
def test_unstable_or_malformed_instance_ids_are_refused(instance_id):
    assert instance_id_problem(instance_id, 'production') is not None


def test_hostname_is_refused_as_instance_id(monkeypatch):
    monkeypatch.setattr(obskit.socket, 'gethostname', lambda: 'subtitle-box')
    assert 'hostname' in instance_id_problem('subtitle-box', 'production')


def test_environment_must_be_explicit():
    assert 'OBSKIT_ENVIRONMENT' in instance_id_problem('subtitle-service-api', None)


def _clear(monkeypatch):
    for key in ('OBSKIT_PLATFORM_URL', 'OBSKIT_API_KEY', 'OBSKIT_INSTANCE_ID', 'OBSKIT_ENVIRONMENT'):
        monkeypatch.delenv(key, raising=False)


def test_nothing_registers_without_platform_config(monkeypatch):
    _clear(monkeypatch)
    assert will_register() is False
    reporter = ObskitReporter()
    reporter.start()  # no-op, must not raise
    reporter.stop()


def test_a_bad_identity_refuses_registration_instead_of_registering_a_ghost(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv('OBSKIT_PLATFORM_URL', 'http://127.0.0.1:1')
    monkeypatch.setenv('OBSKIT_API_KEY', 'k')
    monkeypatch.setenv('OBSKIT_INSTANCE_ID', 'subtitle-service-4f2a9c1b77')
    monkeypatch.setenv('OBSKIT_ENVIRONMENT', 'production')
    assert will_register() is False
    reporter = ObskitReporter()
    reporter.start()
    assert reporter._obs is None


def test_an_unreachable_platform_never_raises_into_the_service(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv('OBSKIT_PLATFORM_URL', 'http://127.0.0.1:1')  # nothing listens here
    monkeypatch.setenv('OBSKIT_API_KEY', 'k')
    monkeypatch.setenv('OBSKIT_INSTANCE_ID', 'subtitle-service-api')
    monkeypatch.setenv('OBSKIT_ENVIRONMENT', 'development')
    reporter = ObskitReporter()
    reporter.start()
    reporter.stop()
