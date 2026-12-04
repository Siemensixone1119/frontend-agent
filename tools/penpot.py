"""Read-only Penpot page context; Python standard library, no shell or installer."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import selectors
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit
from uuid import UUID

LIMIT = 16 * 1024 * 1024


class MissingCLI(Exception):
    pass


def invoke(argv, env, limit=LIMIT, timeout=30):
    with subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            data = bytearray()
            deadline = time.monotonic() + timeout
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise ValueError('CLI timeout')
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    data.extend(chunk)
                    if len(data) > limit:
                        raise ValueError('CLI output too large')
            if proc.wait(timeout=max(0, deadline - time.monotonic())):
                raise ValueError('CLI failed; check version, access and IDs locally')
            return bytes(data)
        finally:
            if proc.poll() is None:
                proc.kill()


def origin(value):
    url = urlsplit(value)
    if (url.scheme != 'https' or not url.hostname or url.username is not None or
            url.path not in ('', '/') or url.query or url.fragment or not value.isascii() or
            any(c.isspace() or c in '\\%' for c in value)):
        raise ValueError('expected an HTTPS origin without credentials or path')
    _ = url.port  # validate port
    return value.rstrip('/')


def context(raw, page_id):
    page = json.loads(raw)
    if not isinstance(page, dict) or page.get('id') != page_id or not isinstance(page.get('objects'), dict):
        raise ValueError('expected the requested page with objects')
    nodes = []
    for key, shape in sorted(page['objects'].items()):
        uid = str(UUID(key))
        if not isinstance(shape, dict) or shape.get('id') != uid:
            raise ValueError('invalid shape')
        kind = shape.get('type')
        node = {'id': uid, 'type': kind if kind in ('frame', 'group', 'rect', 'circle', 'path', 'text', 'image', 'bool', 'svg-raw') else 'other'}
        for field in ('x', 'y', 'width', 'height'):
            n = shape.get(field)
            if type(n) in (float, int) and math.isfinite(n):
                node[field] = n
        if 'shapes' in shape:
            if not isinstance(shape['shapes'], list):
                raise ValueError('invalid children')
            node['children'] = [str(UUID(child)) for child in shape['shapes']]
        nodes.append(node)
    return {'schema': 1, 'source_sha256': hashlib.sha256(raw).hexdigest(), 'page_id': page_id, 'nodes': nodes}


# SHA-256 of stdout from the installed 2.6.2 binary's real help (see docs).
HELP = {
    '': '232c0ba75549cc761ce94a22f06f4d64bba5416ef1ad242ca314836348344bc3',
    'state': '27b8e6e847326055a445185a5857a741f2c5f16a1abf88ca81facc54d0cdd0b5',
    'overview': '51958eb6da0b5c9c69a4da3a3a536debdcc7f8b62df70f61e5980d46824d5ec4',
    'snapshot': '0c75c77e56e5317fe71c09918b7a4863ba582a89150de50eda9e30c098edc98a',
    'export': '0e7fb8a5524c3187af4b09833e6ffd99ea981755147c6d42f8c08298bedcaf1e',
    'tokens': '6cdc18d9b7432407ecdcb8a10991eaaf8c3f47bb5f5cfdaf8d3e183ccecfc2bc',
    'codegen': '69f681ba42d01ccc610e45d4f0b70c72440cf730fb93ca6480e0301363378890',
}


def verify(exe, command):
    raw = invoke([exe, *([command] if command else []), '--help'], {'PATH': os.defpath}, 131072, 5)
    if hashlib.sha256(raw).hexdigest() != HELP[command]:
        raise ValueError('unverified command help')


def read_local(path):
    with path.open('rb') as f:
        raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('input too large')
    return raw


def snapshot_context(raw, target=None):
    root = json.loads(raw)['snapshot']
    nodes = []
    seen = set()

    def number(x):
        return type(x) in (float, int) and math.isfinite(x)

    def visit(s):
        uid = str(UUID(s['id']))
        if uid in seen:
            raise ValueError('duplicate shape')
        seen.add(uid)
        kind = s['type']
        n = {'id': uid, 'type': kind if kind in ('board', 'group', 'rectangle', 'ellipse', 'path', 'text', 'image', 'boolean', 'svg-raw') else 'other'}
        nodes.append(n)
        for k in ('x', 'y', 'w', 'h'):
            if number(s.get(k)):
                n[k] = s[k]
        for k in ('fills', 'strokes'):
            colors = [v['color'].lower() for v in s.get(k, []) if isinstance(v, dict) and
                      isinstance(v.get('color'), str) and re.fullmatch(r'#[0-9a-fA-F]{6}', v['color'])]
            if colors:
                n[k] = colors
        if kind == 'text':
            font = s.get('fontFamily')
            if isinstance(font, str) and re.fullmatch(r'[\w .-]{1,80}', font):
                n['fontFamily'] = font
            for k in ('fontSize', 'fontWeight', 'lineHeight', 'letterSpacing'):
                v = s.get(k)
                if number(v) or isinstance(v, str) and re.fullmatch(r'-?\d{1,5}(\.\d{1,5})?%?', v):
                    n[k] = v
        layout = s.get('layout') or {}
        for k in ('rowGap', 'columnGap'):
            if number(layout.get(k)):
                n[k] = layout[k]
        pad = layout.get('padding')
        if isinstance(pad, list) and len(pad) == 4 and all(map(number, pad)):
            n['padding'] = pad
        n['children'] = [visit(child) for child in s.get('children', [])]
        return uid

    uid = visit(root)
    if target and uid != str(target):
        raise ValueError('unexpected root')
    return {'schema': 2, 'source': 'penpot-cli/snapshot', 'source_sha256': hashlib.sha256(raw).hexdigest(),
            'shape_id': uid, 'nodes': nodes}


def artifact(command, out, run, target):
    # Never hand upstream an existing user file/directory. Fixed basenames only.
    out.mkdir(mode=0o700)  # exclusive; caller controls and trusts parent
    names = {'export': ['reference.png'], 'codegen': ['design.json', 'manifest.json', 'markup.html', 'styles.css'],
             'tokens': ['tokens.json']}[command]
    try:
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            work = Path(tmp)
            if command == 'export':
                args = ['export', str(target), '--format', 'png', '--out', str(work / names[0])]
            elif command == 'codegen':
                args = ['codegen', 'bundle', str(target), '--out', str(work)]
            else:
                args = ['tokens', 'export', '--out', str(work / names[0])]
            run(args)
            if {p.name for p in work.iterdir()} != set(names):
                raise ValueError('unexpected artifacts')
            manifest = {}
            for name in names:
                path = work / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError('unexpected artifact type')
                raw = read_local(path)
                if name == 'reference.png' and not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                    raise ValueError('not PNG')
                if name == 'design.json':
                    snapshot_context(raw, target)
                elif name.endswith('.json') and not isinstance(json.loads(raw), dict):
                    raise ValueError('not an object')
                manifest[name] = hashlib.sha256(raw).hexdigest()
            for name in names:
                (work / name).rename(out / name)
        return {'sha256': manifest}
    except BaseException:
        shutil.rmtree(out)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    for name in ('probe', 'overview', 'state', 'snapshot', 'capture', 'export', 'codegen', 'tokens',
                 'context', 'offline', 'rpc-capture', 'rpc-probe'):
        sub = subs.add_parser(name)
        if name in ('context', 'offline'):
            sub.add_argument('--input', required=True, type=Path)
            sub.add_argument('--page-id', type=UUID, help='legacy get-page JSON only')
        if name in ('capture', 'snapshot', 'export', 'codegen'):
            sub.add_argument('--shape-id', required=True, type=UUID)
        if name in ('export', 'codegen', 'tokens'):
            sub.add_argument('--out', required=True, type=Path, help='new private directory under trusted parent')
        if name == 'rpc-capture':
            sub.add_argument('--file-id', required=True, type=UUID)
            sub.add_argument('--page-id', required=True, type=UUID)
            sub.add_argument('--origin', required=True)
    args = parser.parse_args(argv)
    cmd = args.command
    if cmd in ('context', 'offline'):
        raw = read_local(args.input)
        result = context(raw, str(args.page_id)) if args.page_id else snapshot_context(raw)
        result['mode'] = 'offline'
    elif cmd.startswith('rpc-'):
        exe = shutil.which('penpot')
        if not exe:
            raise MissingCLI
        env = {'PATH': os.defpath}
        description = json.loads(invoke([exe, 'describe', 'page', 'get', '--json'], env, 131072, 5))
        digest = hashlib.sha256(json.dumps(description, sort_keys=True).encode()).hexdigest()
        result = {'page_get_description_sha256': digest}
        if cmd == 'rpc-capture':
            env['PENPOT_BASE_URL'] = origin(args.origin)
            env['PENPOT_ACCESS_TOKEN'] = os.environ['PENPOT_ACCESS_TOKEN']
            raw = invoke([exe, 'page', 'get', '--file-id', str(args.file_id), '--page-id', str(args.page_id)], env)
            result.update(context(raw, str(args.page_id)), mode=cmd, file_id=str(args.file_id))
    else:
        exe = shutil.which('penpot-cli')
        if not exe:
            raise MissingCLI
        action = 'snapshot' if cmd == 'capture' else cmd
        verify(exe, '')
        if action == 'probe':
            for key in HELP:
                if key:
                    verify(exe, key)
            result = {'dialect': 'ans-4175/penpot-cli', 'version': '2.6.2', 'help_sha256': HELP}
        else:
            verify(exe, action)
            env = {'PATH': os.defpath, 'HOME': str(Path.home())}
            def run(words):
                return invoke([exe, *words], env)
            if action == 'overview':
                sys.stdout.buffer.write(run(['overview', '--cached']))
                return
            if action == 'state':
                state = json.loads(run(['state']))
                result = {k + '_id': str(UUID(state[k]['id'])) for k in ('file', 'page')}
                result['selection'] = [str(UUID(s['id'])) for s in state['selection']]
            elif action == 'snapshot':
                result = snapshot_context(run(['snapshot', str(args.shape_id)]), args.shape_id)
                result.update(mode='capture', snapshot_help_sha256=HELP[action])
            else:
                result = artifact(action, args.out.absolute(), run, getattr(args, 'shape_id', None))
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    try:
        main()
    except MissingCLI:
        sys.exit('Requested CLI not found; use context --input with local JSON.')
    except (ValueError, KeyError, OSError, TypeError, AttributeError, RecursionError, OverflowError, subprocess.SubprocessError):
        sys.exit('Penpot unavailable, incompatible, or invalid input; see docs/penpot.md.')
