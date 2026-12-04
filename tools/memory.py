"""Локальная картотека проверенных примеров (только стандартная библиотека)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'knowledge' / 'private'
CATEGORIES = ('architecture', 'ui', 'accessibility', 'testing', 'security', 'workflow')
FIELDS = ('brief_design', 'stack', 'architecture', 'code', 'tests', 'errors', 'corrections', 'verified_result')
ID = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
RIGHTS = ('own', 'permission', 'public-domain')
RISK = re.compile(r'[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\w)\+?\d[\d ()-]{8,}\d(?!\w)|'
                  r'-----BEGIN [^-]*PRIVATE KEY-----|\b(?:AKIA[A-Z0-9]{16}|gh[pousr]_\w+|sk-[\w-]{12,})|'
                  r'\bbearer\s+\S+|(?:password|пароль|secret|api[_-]?key|token)\s*[:=]\s*\S+', re.I)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked_text(value):
    require(isinstance(value, str) and value.strip() and len(value) <= 32000,
            'Ожидается непустой текст до 32000 символов')
    require(not RISK.search(value), 'Найдены признаки ПД или секрета; данные не выводятся')
    return value


def load(path):
    require(not path.is_symlink() and path.is_file(), 'Нет обычного файла записи')
    return json.loads(path.read_text(encoding='utf-8'))


def validate(row):
    require(isinstance(row, dict) and set(row) == {*FIELDS, 'category', 'evidence'}, 'Неверная схема примера')
    require(row['category'] in CATEGORIES, 'Неизвестная категория')
    for field in FIELDS:
        checked_text(row[field])
    refs = row['evidence']
    require(isinstance(refs, list) and 1 <= len(refs) <= 32, 'Нужны ссылки на доказательства')
    for ref in refs:
        checked_text(ref)
    return row


def digest(key, row):
    hashes = []
    for ref in row['evidence']:
        path = ROOT / ref
        require(ref.startswith(('examples/', 'qa/', 'docs/', 'tests/', 'tools/', 'knowledge/evidence/'))
                and all(re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._-]*', part) for part in ref.split('/'))
                and path.resolve() == path and path.is_file(), 'Нет допустимого файла доказательства')
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
    return hashlib.sha256(json.dumps([key, row, hashes], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def save(path, text):
    # Exclusive creation; remove incomplete output on write failure.
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    stream = os.fdopen(fd, 'w', encoding='utf-8')
    try:
        with stream:
            stream.write(text)
    except BaseException:
        path.unlink()
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--store', type=Path, default=STORE)
    commands = p.add_subparsers(dest='cmd', required=True)
    add = commands.add_parser('add')
    add.add_argument('id')
    add.add_argument('source', type=Path, help='Структурированный JSON, см. docs/memory.md')
    review = commands.add_parser('review')
    review.add_argument('id')
    review.add_argument('--rights', choices=RIGHTS, required=True)
    review.add_argument('--checked-no-pii', action='store_true', required=True)
    review.add_argument('--checked-no-secrets', action='store_true', required=True)
    review.add_argument('--digest', required=True, help='Отпечаток вручную проверенной версии')
    review.add_argument('--checked-evidence', action='store_true', required=True)
    review.add_argument('--allow-training', action='store_true')
    commands.add_parser('index', help='Текстовый индекс проверенных знаний')
    commands.add_parser('export').add_argument('output', type=Path)
    a = p.parse_args(argv)
    try:
        store = a.store.resolve()
        if a.cmd in ('add', 'review'):
            require(ID.fullmatch(a.id), 'Недопустимый идентификатор')
            record = store / (a.id + '.example.json')
            if a.cmd == 'add':
                row = validate(load(a.source))
                version = digest(a.id, row)
                store.mkdir(mode=0o700, parents=True, exist_ok=True)
                save(record, json.dumps(row, ensure_ascii=False, indent=2) + '\n')
                print(version)
            else:
                row = validate(load(record))
                require(a.digest == digest(a.id, row), 'Версия не совпадает')
                save(store / (a.id + '.review.json'), json.dumps({
                    'digest': a.digest, 'rights': a.rights, 'no_pii': True, 'no_secrets': True,
                    'evidence_checked': True, 'allow_training': a.allow_training}) + '\n')
        else:
            require(store.is_dir(), 'Нет каталога знаний')
            if a.cmd == 'export':
                require(a.output.suffix == '.jsonl', 'Ожидается расширение .jsonl')
                require(store not in a.output.resolve().parents, 'Экспортируйте вне хранилища')
            lines = []
            for path in sorted(store.glob('*.review.json')):
                key = path.name[:-len('.review.json')]
                require(ID.fullmatch(key), 'Недопустимый идентификатор')
                row = validate(load(store / (key + '.example.json')))
                r = load(path)
                require(isinstance(r, dict) and set(r) == {'digest', 'rights', 'no_pii', 'no_secrets', 'evidence_checked', 'allow_training'}
                        and r['digest'] == digest(key, row) and r['rights'] in RIGHTS
                        and r['no_pii'] is True and r['no_secrets'] is True
                        and r['evidence_checked'] is True and type(r['allow_training']) is bool,
                        'Недействительное согласование')
                if a.cmd == 'index':
                    lines.append(f"{row['category']}\t{key}.example.json")
                elif r['allow_training']:
                    answer = {k: v for k, v in row.items() if k != 'brief_design'}
                    lines.append(json.dumps({'messages': [
                        {'role': 'user', 'content': row['brief_design']},
                        {'role': 'assistant', 'content': json.dumps(answer, ensure_ascii=False)}]}, ensure_ascii=False))
            if a.cmd == 'index':
                for line in sorted(lines):
                    print(line)
                return 0
            require(lines, 'Нет согласованных примеров')
            save(a.output, '\n'.join(lines) + '\n')
        return 0
    except (ValueError, OSError, RecursionError) as exc:
        print('Ошибка:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
