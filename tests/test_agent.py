import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from tools.agent import MODES, ROOT, packet, route, stack_skills
from tools.static_slice import validate


class Contract(unittest.TestCase):
    def test_explicit_mode_wins(self):
        for m in MODES: self.assertEqual(route(m,True,True),m)

    def test_ambiguous_is_blocked(self):
        with self.assertRaises(ValueError): route(None,True,True)
        self.assertEqual(route(None,False,True),'from-design')
        self.assertEqual(route(None,True,False),'improve-existing')

    def test_scope_by_stack(self):
        self.assertEqual(stack_skills('Vue 3 + TS + SCSS'), ['vue','typescript-best-practices'])
        self.assertEqual(stack_skills('HTML + CSS'), [])

    def test_packets_are_independent(self):
        with TemporaryDirectory() as d:
            paths=[packet(m,'Тест сценария','HTML',Path(d)/'runs') for m in MODES]
            for path,m in zip(paths,MODES):
                task=json.loads((path/'task.json').read_text()); self.assertTrue((ROOT/task['workflow']).is_file()); self.assertEqual(task['mode'],m)
            self.assertEqual(len(set(paths)),3)

    def test_never_follow_runs_link(self):
        with TemporaryDirectory() as d:
            link=Path(d)/'alias'; link.symlink_to(d)
            with self.assertRaises(ValueError): packet(MODES[0],'test','',link)

    def test_model_cannot_select_paths(self):
        with self.assertRaises(ValueError): validate(json.dumps({'../.env':'bad'}))
        self.assertEqual(len(validate(json.dumps({k:'ok' for k in ('index.html','app.js','style.css')}))),3)

    def test_custom_skills_present(self):
        names='penpot-to-react frontend-architecture typescript-best-practices responsive-design ui-patterns web-accessibility web-security privacy-152fz automated-testing visual-testing performance-optimization code-review design-system react vue nextjs nuxt'.split()
        for name in names:
            header=(ROOT/'.cline/skills'/name/'SKILL.md').read_text().split('---',2)[1]; self.assertIn(f'name: {name}', header); self.assertIn('description:',header)
