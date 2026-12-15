"""Offline byte-integrity check for explicitly pinned AVM example inputs."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'REVIEW-MANIFEST.json'
CAP = 32 * 1024 * 1024


def digest(path, size):
    with path.open('rb') as handle:
        h = hashlib.sha256()
        total = 0
        for data in iter(lambda: handle.read(64 * 1024), b''):
            total += len(data)
            if total > size:
                return None
            h.update(data)
        return h.hexdigest() if total == size else None


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def verify(root):
    root = root.resolve()
    manifest = root / MANIFEST
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError('review manifest must be a regular file')
    with manifest.open('rb') as handle:
        data = handle.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise ValueError('review manifest is too large')
    manifest = json.loads(data, object_pairs_hook=unique_object)
    if not isinstance(manifest, dict) or manifest.get('schema') != 'avm-example-review/v1':
        raise ValueError('unsupported manifest schema')
    for key in ('project', 'version', 'sdk_baseline', 'recorded_from_commit'):
        if not isinstance(manifest.get(key), str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,80}', manifest[key]):
            raise ValueError(f'invalid {key}')
    files = manifest.get('files')
    if not isinstance(files, list) or not 1 <= len(files) <= 512:
        raise ValueError('invalid manifest file list')
    by_path = {}
    for row in files:
        if not isinstance(row, dict):
            raise ValueError('invalid manifest file entry')
        name, role = row.get('path'), row.get('role')
        expected, size = row.get('sha256'), row.get('bytes')
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_./-]{1,240}', name):
            raise ValueError('invalid manifest path')
        pure = PurePosixPath(name)
        if name in by_path or pure.is_absolute() or pure.as_posix() != name or any(part in ('..', '.') or part.startswith('.') for part in pure.parts) or name == MANIFEST:
            raise ValueError('non-canonical, forbidden or duplicate manifest path')
        if type(size) is not int or not 0 <= size <= CAP or not isinstance(expected, str) or not re.fullmatch('[a-f0-9]{64}', expected) or not isinstance(role, str) or not re.fullmatch(r'[A-Za-z0-9 ._-]{1,80}', role):
            raise ValueError('invalid expected metadata')
        by_path[name] = row
    if sum(row['bytes'] for row in by_path.values()) > 128 * 1024 * 1024:
        raise ValueError('combined evidence exceeds review limit')
    status_rows = []
    for name in sorted(by_path):
        row = by_path[name]
        path = root.joinpath(name)
        if any(p.is_symlink() for p in (path, *path.parents) if p != root and root in p.parents):
            status = 'not-regular'
        elif not path.exists():
            status = 'missing'
        elif not path.is_file():
            status = 'not-regular'
        elif path.stat().st_size != row['bytes'] or digest(path, row['bytes']) != row['sha256']:
            status = 'different'
        else:
            status = 'match'
        status_rows.append({'path': name, 'role': row['role'], 'status': status})
    return {**{k: manifest[k] for k in ('project', 'version', 'sdk_baseline', 'recorded_from_commit')}, 'scope': 'byte-integrity-only', 'files':status_rows, 'match': all(row['status']=='match' for row in status_rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--format', choices=('text','json'), default='text')
    args = parser.parse_args()
    try:
        report = verify(args.root)
    except (ValueError, OSError) as exc:
        print(f'review error: {exc}', file=sys.stderr)
        return 2
    if args.format == 'json':
        print(json.dumps(report, sort_keys=True))
    else:
        matches = sum(row['status']=='match' for row in report['files'])
        print(f"{report['project']} {report['version']} (SDK {report['sdk_baseline']}): {matches}/{len(report['files'])} pinned files match")
        print('Byte integrity only. No contract execution, network or deployment validation.')
        for row in report['files']:
            if row['status'] != 'match' or row['role'] != 'source or build input':
                print(f"{row['status']}: {row['path']} ({row['role']})")
    return 0 if report['match'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
