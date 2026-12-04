import tempfile
import json
import io
from contextlib import redirect_stdout, redirect_stderr
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import quality


class QualityTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_findings_without_content(self):
        (self.root / 'x.js').write_text("node.innerHTML = html;\nlocalStorage.setItem('access_token', secret)")
        checked, findings = quality.inspect(self.root)
        self.assertEqual(checked, 1)
        self.assertEqual(findings, [f'{self.root}/x.js:1: DOM_HTML', f'{self.root}/x.js:2: TOKEN_STORAGE'])
        self.assertEqual(quality.main([str(self.root)]), 1)

    def test_vendor_skipped(self):
        (self.root / 'node_modules').mkdir()
        (self.root / 'node_modules/x.js').write_text('x.innerHTML = s')
        (self.root / 'ok.ts').write_text('node.textContent = text;')
        self.assertEqual(quality.main([str(self.root)]), 0)

    def test_empty_fails(self):
        self.assertEqual(quality.main([str(self.root)]), 2)

    @patch('tools.quality.subprocess.run', side_effect=AssertionError('unexpected execution'))
    def test_plan_never_runs_or_prints_manifest_commands(self, run):
        (self.root / 'package.json').write_text(json.dumps({'scripts': {
            'pretest': 'secret', 'test': 'secret', 'lint': 'secret'}}))
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(quality.main([str(self.root), '--plan', 'Custom',
                                          '--gate', 'unit', '--gate', 'visual']), 0)
        self.assertNotIn('secret', output.getvalue())
        rows = json.loads(output.getvalue())['gates']
        self.assertEqual([(r['gate'], r['status'], r['candidate_script']) for r in rows],
                         [('unit', 'not-run', 'test'), ('visual', 'not-run', None)])
        run.assert_not_called()

    def test_no_manifest_and_invalid_manifest(self):
        self.assertTrue(all(not r['candidate_script'] for r in
                            quality.plan(self.root, 'Static HTML', None)['gates']))
        manifest = self.root / 'package.json'
        for content in ('{', '[]', '{"scripts":false}'):
            manifest.write_text(content)
            with self.assertRaises(ValueError):
                quality.plan(self.root, 'Custom', None)
        manifest.unlink()
        manifest.symlink_to(self.root / 'absent')
        with self.assertRaises(ValueError):
            quality.plan(self.root, 'Custom', None)

    def test_plan_rejects_browser(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            quality.main(['--plan', 'Custom', '--browser'])
        self.assertEqual(exc.exception.code, 2)

    @patch('tools.quality.subprocess.run')
    def test_browser_failure_propagates(self, run):
        run.return_value.returncode = 1
        self.assertEqual(quality.main(['--browser']), 1)
