import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import penpot

PAGE = '00000000-0000-0000-0000-000000000001'
NODE = '00000000-0000-0000-0000-000000000002'
RAW = json.dumps({'id': PAGE, 'objects': {NODE: {'id': NODE, 'type': 'frame', 'width': 320,
                  'content': 'private-text', 'shapes': []}}}).encode()
TOOL = Path(penpot.__file__)


class PenpotTest(unittest.TestCase):
    def test_offline_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'page.json')
            path.write_bytes(RAW)
            outputs = [subprocess.check_output([sys.executable, TOOL, cmd, '--page-id', PAGE,
                       '--input', path], env={'PATH': ''}) for cmd in ('context', 'offline')]
            self.assertEqual(*outputs)
            self.assertNotIn(b'private-text', outputs[0])
            self.assertEqual(json.loads(outputs[0])['nodes'][0]['width'], 320)
            path.write_text('private-text')
            bad = subprocess.run([sys.executable, TOOL, 'context', '--page-id', PAGE, '--input', path], capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertNotIn(b'private-text', bad.stderr + bad.stdout)

    def test_probe_missing(self):
        result = subprocess.run([sys.executable, TOOL, 'probe'], env={'PATH': ''}, capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_capture_boundary(self):
        calls = []

        def fake(argv, env, *args):
            calls.append((argv, dict(env)))
            return RAW if len(calls) == 2 else b'{"method":"get-page"}'

        with patch.object(penpot.shutil, 'which', return_value='/trusted/penpot'), patch.object(penpot, 'invoke', fake), patch.dict(penpot.os.environ, {'PENPOT_ACCESS_TOKEN': 'synthetic-only', 'PENPOT_API_URL': 'untrusted'}), patch('builtins.print') as output:
            penpot.main(['rpc-capture', '--origin', 'https://design.example', '--page-id', PAGE, '--file-id', NODE])
        self.assertEqual(calls[0][0][1:], ['describe', 'page', 'get', '--json'])
        self.assertNotIn('PENPOT_ACCESS_TOKEN', calls[0][1])
        self.assertEqual(calls[1][0][1:], ['page', 'get', '--file-id', NODE, '--page-id', PAGE])
        self.assertNotIn('PENPOT_API_URL', calls[1][1])
        self.assertNotIn('synthetic-only', str(output.call_args))
        self.assertEqual(json.loads(output.call_args.args[0])['nodes'], penpot.context(RAW, PAGE)['nodes'])

    def test_wrong_page_and_unsafe_origin(self):
        with self.assertRaises(ValueError):
            penpot.context(RAW, NODE)
        for url in ('http://a', 'https://user:pass@a', 'https://a/path', 'https://a?q=1'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                penpot.origin(url)

# Synthetic 2.6.2 snapshot/design.json, not captured from an open file.
SNAP = json.dumps({'file': 'private-file', 'page': 'private-page', 'snapshot': {
    'id': PAGE, 'type': 'board', 'w': 320, 'layout': {'rowGap': 8, 'padding': [4, 8, 4, 8]},
    'fills': [{'color': '#AbCDEF'}], 'children': [{'id': NODE, 'type': 'text', 'text': 'private-copy',
        'fontFamily': 'Inter', 'fontSize': '16', 'fontWeight': '600', 'letterSpacing': 0}]}}).encode()


class FocusedAdapterTest(unittest.TestCase):
    def test_snapshot_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'design.json')
            path.write_bytes(SNAP)
            result = subprocess.check_output([sys.executable, TOOL, 'context', '--input', path], env={'PATH': ''})
        self.assertNotIn(b'private-', result)
        context = json.loads(result)
        self.assertEqual(context['source_sha256'], penpot.hashlib.sha256(SNAP).hexdigest())
        board, text = context['nodes']
        self.assertEqual((board['fills'], board['rowGap'], board['padding']), (['#abcdef'], 8, [4, 8, 4, 8]))
        self.assertEqual((text['fontFamily'], text['fontSize'], text['letterSpacing']), ('Inter', '16', 0))
        with self.assertRaises(ValueError):
            penpot.snapshot_context(SNAP, NODE)

    def test_focused_state(self):
        data = json.dumps({'file': {'id': PAGE, 'name': 'private-file'}, 'page': {'id': NODE},
                           'selection': [{'id': NODE}], 'root': [{'text': 'private-copy'}]}).encode()
        with patch.object(penpot.shutil, 'which', return_value='/trusted/penpot-cli'), patch.object(penpot, 'verify'), patch.object(penpot, 'invoke', return_value=data) as call, patch('builtins.print') as output:
            penpot.main(['state'])
        self.assertEqual(call.call_args.args[0], ['/trusted/penpot-cli', 'state'])
        self.assertEqual(json.loads(output.call_args.args[0]), {'file_id': PAGE, 'page_id': NODE, 'selection': [NODE]})

    def test_help_mismatch_never_runs_action(self):
        with patch.object(penpot.shutil, 'which', return_value='/trusted/penpot-cli'), patch.object(penpot, 'invoke', return_value=b'unexpected') as call:
            with self.assertRaises(ValueError):
                penpot.main(['capture', '--shape-id', PAGE])
            self.assertEqual(call.call_args.args[0], ['/trusted/penpot-cli', '--help'])
            self.assertEqual(call.call_count, 1)

    def test_primary_capture(self):
        with patch.object(penpot.shutil, 'which', return_value='/trusted/penpot-cli') as lookup, patch.object(penpot, 'verify') as verify, patch.object(penpot, 'invoke', return_value=SNAP) as call, patch('builtins.print') as output:
            penpot.main(['capture', '--shape-id', PAGE])
        lookup.assert_called_once_with('penpot-cli')
        self.assertEqual([x.args[1] for x in verify.call_args_list], ['', 'snapshot'])
        self.assertEqual(call.call_args.args[0], ['/trusted/penpot-cli', 'snapshot', PAGE])
        self.assertEqual(set(call.call_args.args[1]), {'HOME', 'PATH'})
        self.assertEqual(json.loads(output.call_args.args[0])['nodes'], penpot.snapshot_context(SNAP)['nodes'])

    def test_artifacts(self):
        import base64
        png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a23sAAAAASUVORK5CYII=')
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, 'evidence')
            def export(args):
                self.assertEqual(args[:-1], ['export', PAGE, '--format', 'png', '--out'])
                Path(args[-1]).write_bytes(png)
            manifest = penpot.artifact('export', out, export, PAGE)
            self.assertEqual((out / 'reference.png').read_bytes(), png)
            self.assertEqual(manifest['sha256']['reference.png'], penpot.hashlib.sha256(png).hexdigest())
            self.assertEqual(out.stat().st_mode & 0o777, 0o700)
            with self.assertRaises(FileExistsError):
                penpot.artifact('export', out, self.fail, PAGE)
            bad = Path(tmp, 'bad')
            for write in (lambda p: p.write_bytes(b'<svg/>'), lambda p: p.symlink_to(out / 'reference.png')):
                with self.assertRaises(ValueError):
                    penpot.artifact('export', bad, lambda args: write(Path(args[-1])), PAGE)
                self.assertFalse(bad.exists())
            def bundle(args):
                self.assertEqual(args[:-1], ['codegen', 'bundle', PAGE, '--out'])
                for name, data in [('design.json', SNAP), ('manifest.json', b'{}'), ('markup.html', b''), ('styles.css', b'')]:
                    (Path(args[-1]) / name).write_bytes(data)
            penpot.artifact('codegen', Path(tmp, 'bundle'), bundle, PAGE)
            def tokens(args):
                self.assertEqual(args[:-1], ['tokens', 'export', '--out'])
                Path(args[-1]).write_bytes(b'{}')
            penpot.artifact('tokens', Path(tmp, 'tokens'), tokens, None)
