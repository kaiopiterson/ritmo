import importlib.util
from pathlib import Path

import pytest

from app import release
from test_app import client  # noqa: F401

spec = importlib.util.spec_from_file_location('alignment', Path(__file__).resolve().parents[2] / 'scripts' / 'verificar-alinhamento.py')
alignment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alignment)
SHA = 'a' * 40
OTHER = 'b' * 40


def test_public_version_is_minimal_and_not_cached(client, monkeypatch):
    monkeypatch.setenv('RITMO_REVISION', SHA)
    monkeypatch.setenv('GROQ_API_KEY', 'private-value-never-in-version')
    response = client.get('/version')
    assert response.status_code == 200
    assert response.json() == {'service': 'api', 'revision': SHA}
    assert response.headers['cache-control'] == 'no-store'
    assert 'private-value' not in response.text


@pytest.mark.parametrize('value', ['', 'unknown', 'not-a-commit', 'a' * 39, 'private-config-value'])
def test_unidentified_revision_never_echoes_arbitrary_configuration(value, monkeypatch):
    monkeypatch.setenv('RITMO_REVISION', value)
    assert release.revision() == 'unknown'


def test_aligned_merge_uses_tree_equivalence():
    report = alignment.assess(SHA, OTHER, False, {'api': SHA, 'web': OTHER}, lambda left, right: right in (SHA, OTHER))
    assert report['status'] == 'aligned'


def test_public_probe_identifies_the_audit_client_without_credentials(monkeypatch):
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, size):
            assert size == 4096
            return ('{"service":"web","revision":"' + SHA + '"}').encode()

    def open_request(request, timeout):
        assert request.full_url == 'https://ritmo.cortexlab.software/version'
        assert timeout == 10
        assert dict(request.header_items()) == {'User-agent': 'Ritmo-Deployment-Audit/1.0', 'Accept': 'application/json'}
        return Response()

    monkeypatch.setattr(alignment, 'urlopen', open_request)
    assert alignment.public_revision('https://ritmo.cortexlab.software', 'web') == SHA


@pytest.mark.parametrize('main,dirty,versions,status', [
    (SHA, False, {'api': SHA, 'web': SHA}, 'aligned'),
    (OTHER, False, {'api': SHA, 'web': SHA}, 'pending_merge'),
    (SHA, True, {'api': SHA, 'web': SHA}, 'divergent'),
    (SHA, False, {'api': SHA, 'web': OTHER}, 'divergent'),
    (SHA, False, {'api': SHA, 'web': None}, 'unidentified'),
    (SHA, False, {}, 'unidentified'),
])
def test_audit_does_not_report_drift_or_missing_identity_as_aligned(main, dirty, versions, status):
    assert alignment.assess(SHA, main, dirty, versions, lambda a, b: a == b)['status'] == status
