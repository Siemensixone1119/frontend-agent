"""Локальные ворота качества: эвристики для исходников и браузерные тесты."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = {'.html', '.htm', '.js', '.jsx', '.ts', '.tsx', '.vue', '.svelte'}
EXCLUDED = {'.git', 'node_modules', 'dist', 'build', 'coverage', 'test-results'}
RULES = {
    'DOM_HTML': re.compile(r'\.\s*(?:innerHTML|outerHTML)\s*=(?!=)|\bdangerouslySetInnerHTML\s*='),
    'TOKEN_STORAGE': re.compile(r'''\b(?:localStorage|sessionStorage)\s*\.setItem\s*\(\s*['"](?:access[_-]?token|refresh[_-]?token|password)['"]''', re.I),
}

# Only fixed script names are reported; manifest values are never interpreted.
CANDIDATES = {'types': ('typecheck', 'type-check', 'check:types'),
              'lint': ('lint',), 'unit': ('test:unit', 'test'), 'build': ('build',),
              'e2e': ('test:e2e', 'e2e'), 'visual': ('test:visual',),
              'a11y': ('test:a11y',), 'security': (), 'privacy': ()}


def plan(target, stack, gates):
    if not target.is_dir() or not stack.strip():
        raise ValueError('Укажите каталог проекта и непустое название стека')
    manifest = target / 'package.json'
    scripts = {}
    if manifest.is_symlink():
        raise ValueError('Ссылка вместо package.json')
    if manifest.exists():
        if not manifest.is_file():
            raise ValueError('Ожидался файл package.json')
        with manifest.open('rb') as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError('Слишком большой package.json')
        data = json.loads(raw)
        scripts = data.get('scripts', {}) if isinstance(data, dict) else None
        if not isinstance(scripts, dict):
            raise ValueError('Некорректный манифест или scripts')
    rows = []
    for gate in dict.fromkeys(gates or CANDIDATES):
        name = next((s for s in CANDIDATES[gate] if isinstance(scripts.get(s), str)
                     and scripts[s].strip()), None)
        rows.append({'gate': gate, 'status': 'not-run', 'candidate_script': name,
                     'next': 'review-script' if name else 'choose-manual-check'})
    return {'stack': stack, 'gates': rows}


def inspect(target):
    files = target.rglob('*') if target.is_dir() else [target]
    checked = 0
    findings = []
    for path in sorted(files):
        if (path.is_symlink() or EXCLUDED.intersection(path.relative_to(target).parts)
                or path.suffix.lower() not in SUFFIXES or not path.is_file()):
            continue
        checked += 1
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            for name, pattern in RULES.items():
                if pattern.search(line):
                    findings.append(f'{path}:{number}: {name}')
    if not checked:
        raise ValueError('Нет исходников для проверки')
    return checked, findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path, nargs='?', default=ROOT / 'qa/fixtures')
    parser.add_argument('--browser', action='store_true', help='Также проверить эталонную форму')
    parser.add_argument('--plan', metavar='STACK', help='Только подготовить JSON-план для указанного стека')
    parser.add_argument('--gate', action='append', choices=CANDIDATES, help='Выбрать проверку для плана')
    args = parser.parse_args(argv)
    if (args.plan is not None and args.browser) or (args.gate and args.plan is None):
        parser.error('--plan несовместим с --browser; --gate требует --plan')
    try:
        if args.plan is not None:
            print(json.dumps(plan(args.target, args.plan, args.gate), indent=2))
            return 0
        checked, findings = inspect(args.target)
        print(f'Проверено файлов: {checked}', *findings, sep='\n', flush=True)
        if findings:
            return 1
        if args.browser:
            return subprocess.run(['npm', 'test'], cwd=ROOT / 'qa', check=False).returncode
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
