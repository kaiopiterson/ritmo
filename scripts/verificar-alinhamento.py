"""Read-only audit of checkout, cached main, build labels and public versions."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent


def valid_revision(value):
    return value if isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) else None


def command(args):
    return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.DEVNULL, timeout=20).decode().strip()


def git(*args):
    return command(['git', '-c', f'safe.directory={ROOT.as_posix()}', *args])


def same_source(left, right):
    if not valid_revision(left) or not valid_revision(right):
        return False
    if left == right:
        return True
    try:
        return git('rev-parse', left + '^{tree}') == git('rev-parse', right + '^{tree}')
    except (OSError, subprocess.SubprocessError):
        return False


def assess(expected, main_revision, dirty, versions, equivalent=same_source):
    """A merge with the same tree is aligned even when its commit ID differs."""
    if not valid_revision(expected):
        raise ValueError('Expected revision must be a full commit SHA.')
    missing = [name for name, value in versions.items() if not valid_revision(value)] if versions else ['versions']
    different = [name for name, value in versions.items() if valid_revision(value) and not equivalent(expected, value)]
    main_matches = equivalent(expected, main_revision)
    status = 'divergent' if dirty or different else 'unidentified' if missing else 'aligned' if main_matches else 'pending_merge'
    return {'status': status, 'expected': expected, 'working_tree_dirty': dirty,
            'main_matches_source': main_matches, 'unidentified': missing, 'different_source': different}


def public_revision(base, service):
    path = '/api/version' if service == 'api' else '/version'
    try:
        request = Request(base + path, headers={'User-Agent': 'Ritmo-Deployment-Audit/1.0', 'Accept': 'application/json'})
        with urlopen(request, timeout=10) as response:
            if response.status != 200:
                return None
            # These tiny endpoints should never require downloading an entire page.
            value = json.loads(response.read(4096))
        return valid_revision(value.get('revision')) if isinstance(value, dict) and value.get('service') == service else None
    except (OSError, URLError, ValueError):
        return None


def container_identity(service):
    try:
        ids = command(['docker', 'compose', 'ps', '-q', service]).splitlines()
        if len(ids) != 1:
            return {'available': False, 'revision': None}
        # Request only identity fields; never retrieve Config.Env or credentials.
        template = '{{json .Id}}\n{{json .Image}}\n{{json .State.Health.Status}}\n{{json (index .Config.Labels "org.opencontainers.image.revision")}}'
        identity, image, health, revision = [json.loads(line) for line in command(['docker', 'inspect', '--format', template, ids[0]]).splitlines()]
        return {'available': True, 'id': identity[:12], 'image_id': image,
                'health': health, 'revision': valid_revision(revision)}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError):
        return {'available': False, 'revision': None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='https://ritmo.cortexlab.software')
    parser.add_argument('--expected', help='Expected full commit SHA; defaults to local HEAD.')
    parser.add_argument('--main', help='Authoritative main SHA checked separately on GitHub; otherwise uses cached origin/main.')
    args = parser.parse_args()
    url = urlsplit(args.url)
    if url.scheme not in ('http', 'https') or not url.netloc or url.username or url.password or url.query or url.fragment:
        parser.error('Use an HTTP(S) base URL without credentials, query or fragment.')
    expected = args.expected or git('rev-parse', 'HEAD')
    main_revision = args.main or git('rev-parse', 'refs/remotes/origin/main')
    if not valid_revision(expected) or not valid_revision(main_revision):
        parser.error('Use full commit SHAs for expected and main.')
    dirty = bool(git('status', '--porcelain'))
    containers = {name: container_identity(name) for name in ('api', 'web')}
    versions = {name + '_http': public_revision(args.url.rstrip('/'), name) for name in ('api', 'web')}
    versions.update({name + '_image': value['revision'] for name, value in containers.items()})
    report = assess(expected, main_revision, dirty, versions)
    report.update(main=main_revision, main_reference='provided' if args.main else 'cached_origin_main',
                  versions=versions, containers=containers)
    if any(not value['available'] or value.get('health') != 'healthy' for value in containers.values()):
        report['status'] = 'divergent'
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['status'] == 'aligned' else 1


if __name__ == '__main__':
    raise SystemExit(main())
