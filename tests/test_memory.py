import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from tools import memory
from unittest.mock import patch


class MemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.root / 'store'
        self.source = self.root / 'input.json'
        self.output = self.root / 'out.jsonl'
        self.row = json.loads((memory.ROOT / 'knowledge/counter-template.json').read_text())

    def cli(self, *args):
        self.log = StringIO()
        with redirect_stdout(self.log), redirect_stderr(self.log):
            return memory.main(['--store', str(self.store), *map(str, args)])

    def add(self, key='a'):
        self.source.write_text(json.dumps(self.row))
        return self.cli('add', key, self.source)

    def approve(self, training=True):
        self.assertEqual(self.add(), 0)
        self.assertEqual(self.cli('review', 'a', '--digest', self.log.getvalue().strip(),
                                  '--rights', 'own', '--checked-no-pii', '--checked-no-secrets', '--checked-evidence',
                                  *(['--allow-training'] if training else [])), 0)

    def test_only_approved_exported(self):
        self.approve()
        self.assertEqual(self.add('b'), 0)
        self.assertEqual(self.cli('export', self.output), 0)
        prompt, answer = json.loads(self.output.read_text())['messages']
        self.assertEqual(prompt, {'role': 'user', 'content': self.row['brief_design']})
        self.assertEqual(answer['role'], 'assistant')
        self.assertEqual(json.loads(answer['content']), {k:v for k,v in self.row.items() if k != 'brief_design'})
        self.assertNotEqual(self.cli('export', self.output), 0)

    def test_pending_not_exported(self):
        self.assertEqual(self.add(), 0)
        self.assertNotEqual(self.cli('export', self.output), 0)
        self.assertFalse(self.output.exists())

    def test_changed_record_invalidates_review(self):
        self.approve()
        self.row['code'] = 'Другой ответ'
        (self.store / 'a.example.json').write_text(json.dumps(self.row))
        self.assertNotEqual(self.cli('export', self.output), 0)
        self.assertFalse(self.output.exists())

    def test_unapproved_rights_or_checks_block_export(self):
        self.approve()
        path = self.store / 'a.review.json'
        original = json.loads(path.read_text())
        for field, value in [('rights', 'unknown'), ('no_pii', False), ('no_secrets', 1), ('allow_training', 1), ('evidence_checked', False)]:
            path.write_text(json.dumps({**original, field: value}))
            self.assertNotEqual(self.cli('export', self.output), 0)
            self.assertFalse(self.output.exists())

    def test_sensitive_inputs_rejected_without_echo(self):
        for text in ['tester@example.invalid', 'api_key=synthetic']:
            self.row['code'] = text
            self.assertNotEqual(self.add(), 0)
            self.assertNotIn(text, self.log.getvalue())
            self.assertFalse(self.store.exists())

    def test_invalid_key_and_duplicate(self):
        self.assertNotEqual(self.add('../x'), 0)
        self.assertEqual(self.add(), 0)
        self.assertNotEqual(self.add(), 0)

    def test_knowledge_only_is_indexed_not_exported(self):
        self.approve(training=False)
        self.assertEqual(self.add('pending'), 0)
        self.assertEqual(self.cli('index'), 0)
        self.assertEqual(self.log.getvalue(), 'accessibility\ta.example.json\n')
        self.assertNotEqual(self.cli('export', self.output), 0)
        self.assertFalse(self.output.exists())

    def test_incomplete_or_unverifiable_candidate(self):
        original = self.row.copy()
        for field in original:
            self.row = original.copy()
            del self.row[field]
            self.assertNotEqual(self.add(), 0)
        for replacements in ({'category':'unclassified'}, {'evidence':[]},
                             {'evidence':['tests/missing.py']}, {'evidence':['docs/../AGENTS.md']}):
            self.row = {**original, **replacements}
            self.assertNotEqual(self.add(), 0)
        self.assertFalse(self.store.exists())

    def test_evidence_bytes_bound_to_receipt(self):
        folder = self.root / 'docs'
        folder.mkdir()
        proof = folder / 'result.md'
        proof.write_text('First run')
        self.row['evidence'] = ['docs/result.md']
        with patch.object(memory, 'ROOT', self.root):
            self.approve()
            proof.write_text('Later run')
            self.assertNotEqual(self.cli('index'), 0)
            self.assertNotEqual(self.cli('export', self.output), 0)
            self.assertFalse(self.output.exists())
