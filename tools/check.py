#!/usr/bin/env python3
"""Checks every listing in codecs/ against its schema and against GitHub.

    python3 tools/check.py              every listing
    python3 tools/check.py codecs/x.json one

What it holds a listing to, beyond the schema:

- Its file is named for its id, and no two listings name the same package.
- The repository is public and has a licence GitHub recognises.
- `ref` is a tag in it, and `commit` is the commit that tag names, so a moved
  tag shows here instead of changing what people run.
- At that commit, `path` holds device.json, commands.json and decoder.js:
  both JSON files parse, the type is an IP one, and every library its
  device.json names resolves to a tag with a pulzr-library.json.
- A logo, when given, is there and at most 64 KB.

The package's examples are not run here: CI's examples job runs them with
pulzr-codec test, and Pulzr again when a listing is imported. This script needs
nothing but Python and the network. Set GITHUB_TOKEN to avoid the API's
anonymous rate limit.
"""

import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / 'schema' / 'listing.schema.json').read_text())
TOKEN = os.environ.get('GITHUB_TOKEN')
TAG = re.compile(r'^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$')


def get(url, accept='application/vnd.github+json'):
    req = urllib.request.Request(url, headers={'Accept': accept, 'User-Agent': 'community-ip-codecs'})
    if TOKEN and url.startswith('https://api.github.com/'):
        req.add_header('Authorization', f'Bearer {TOKEN}')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def api(path):
    body = get(f'https://api.github.com/{path}')
    return json.loads(body) if body is not None else None


def raw(repo, commit, path):
    return get(f'https://raw.githubusercontent.com/{repo}/{commit}/{path}', 'text/plain')


def tag_commit(repo, tag):
    ref = api(f'repos/{repo}/git/ref/tags/{tag}')
    if not ref:
        return None
    obj = ref['object']
    # An annotated tag points at a tag object, which points at the commit.
    while obj['type'] == 'tag':
        obj = api(f'repos/{repo}/git/tags/{obj["sha"]}')['object']
    return obj['sha']


def check(path, seen):
    problems = []
    try:
        listing = json.loads(path.read_text())
    except ValueError as e:
        return [f'not JSON: {e}']
    for e in sorted(Draft202012Validator(SCHEMA).iter_errors(listing), key=str):
        problems.append(f'{"/".join(map(str, e.absolute_path)) or "listing"}: {e.message}')
    if problems:
        return problems
    if listing['id'] != path.stem:
        problems.append(f'id is {listing["id"]!r}, the file is {path.name}')
    where = (listing['repo'].lower(), listing['path'].strip('/'))
    if where in seen:
        problems.append(f'{seen[where]} already lists {listing["repo"]} {listing["path"]}')
    seen[where] = path.name

    repo = api(f'repos/{listing["repo"]}')
    if not repo:
        return problems + [f'{listing["repo"]} is not a public GitHub repository']
    if repo.get('private'):
        problems.append(f'{listing["repo"]} is private')
    if not (repo.get('license') or {}).get('spdx_id') or repo['license']['spdx_id'] == 'NOASSERTION':
        problems.append(f'{listing["repo"]} has no licence GitHub recognises (add a LICENSE file)')
    commit = tag_commit(listing['repo'], listing['ref'])
    if commit is None:
        return problems + [f'{listing["repo"]} has no tag {listing["ref"]}']
    if commit != listing['commit']:
        problems.append(f'{listing["ref"]} is {commit}, the listing says {listing["commit"]}')

    base = listing['path'].strip('/')
    files = {}
    for name in ('device.json', 'commands.json', 'decoder.js'):
        body = raw(listing['repo'], listing['commit'], f'{base}/{name}')
        if body is None:
            problems.append(f'{base}/{name} is not in {listing["repo"]} at {listing["commit"][:12]}')
        files[name] = body
    for name in ('device.json', 'commands.json'):
        if files.get(name) is not None:
            try:
                files[name] = json.loads(files[name])
            except ValueError as e:
                problems.append(f'{base}/{name} is not JSON: {e}')
                files[name] = None
    device = files.get('device.json')
    if isinstance(device, dict):
        if device.get('transport', 'ip') != 'ip':
            problems.append(f'{base}/device.json: transport is ip for an IP codec')
        if device.get('vendor') != listing['vendor']:
            problems.append(f'{base}/device.json says vendor {device.get("vendor")!r}, the listing {listing["vendor"]!r}')
        for name, spec in (device.get('libraries') or {}).items():
            lib_repo, lib_ref = (spec or {}).get('repo'), (spec or {}).get('ref')
            if not (isinstance(lib_repo, str) and isinstance(lib_ref, str) and TAG.match(lib_ref)):
                problems.append(f'{base}/device.json: libraries.{name} names a repo and a release tag')
                continue
            lib_commit = tag_commit(lib_repo, lib_ref)
            manifest = lib_commit and raw(lib_repo, lib_commit, 'pulzr-library.json')
            if not manifest:
                problems.append(f'library {name}: {lib_repo}@{lib_ref} has no pulzr-library.json')
            elif json.loads(manifest).get('name') != name:
                problems.append(f'library {name}: {lib_repo}\'s pulzr-library.json names itself otherwise')
    elif device is not None:
        problems.append(f'{base}/device.json is not an object')

    if listing.get('logo'):
        logo = raw(listing['repo'], listing['commit'], listing['logo'])
        if logo is None:
            problems.append(f'logo {listing["logo"]} is not in the repository')
        elif len(logo) > 64 * 1024:
            problems.append(f'logo {listing["logo"]} is {len(logo) // 1024} KB; at most 64')
    return problems


def main():
    paths = [pathlib.Path(p) for p in sys.argv[1:]] or sorted((ROOT / 'codecs').glob('*.json'))
    seen, failed = {}, 0
    # Every listing takes part in the duplicate check, even when one is named.
    if sys.argv[1:]:
        for other in sorted((ROOT / 'codecs').glob('*.json')):
            if other.resolve() not in {p.resolve() for p in paths}:
                try:
                    o = json.loads(other.read_text())
                    seen[(o['repo'].lower(), o['path'].strip('/'))] = other.name
                except (ValueError, KeyError):
                    pass
    for path in paths:
        problems = check(path, seen)
        if problems:
            failed += 1
            print(f'FAIL  {path.name}')
            for p in problems:
                print(f'      {p}')
        else:
            print(f'ok    {path.name}')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
