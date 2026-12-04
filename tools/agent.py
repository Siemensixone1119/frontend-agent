"""Local task packets and an isolated, non-executing Ollama capability probe."""
import argparse
import http.client
import json
from pathlib import Path
import re
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
MODES = ('from-design', 'from-specification', 'improve-existing')
MODELS = ('qwen3.5:4b', 'qwen3.5:9b')


def route(mode, existing, design):
    if mode:
        return mode
    if existing and design:
        raise ValueError('Уточните режим: указаны существующий проект и макет.')
    return MODES[2] if existing else MODES[0] if design else MODES[1]


def stack_skills(stack):
    patterns = [('nextjs', r'\bnext(?:\.js|js)?\b'), ('nuxt', r'\bnuxt(?:\.js)?\b'),
                ('vue', r'\bvue(?:js|3)?\b'), ('react', r'\breact\b'),
                ('typescript-best-practices', r'\b(?:typescript|ts)\b')]
    return [s for s, p in patterns if re.search(p, stack, re.I)]


def packet(mode, task, stack, runs):
    if not task.strip() or len(task) > 4000 or len(stack) > 300:
        raise ValueError('Нужно короткое задание (до 4000 символов), стек до 300.')
    if runs.is_symlink():
        raise ValueError('Символическая ссылка вместо каталога запусков.')
    runs.mkdir(mode=0o700, exist_ok=True)
    dest = runs / uuid.uuid4().hex[:12]
    dest.mkdir(mode=0o700)
    data = {'mode': mode, 'task': task, 'stack': stack or 'не задан; согласовать выбор',
            'workflow': f'.clinerules/workflows/{mode}.md', 'stack_skills': stack_skills(stack)}
    (dest/'task.json').write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    (dest/'progress.md').write_text('# Ход задачи\nСтатус: не начато.\n\nСледующий шаг: уточнить входы и записать критерии приёмки.\n')
    return dest


def api(path, body=None):
    conn = http.client.HTTPConnection('127.0.0.1', 11434, timeout=120 if body else 3)
    try:
        conn.request('POST' if body else 'GET', path, json.dumps(body) if body else None, {'Content-Type': 'application/json'})
        r = conn.getresponse()
        if r.status != 200:
            raise ValueError(f'Ollama: HTTP {r.status} (модель/память/сервис)')
        return json.loads(r.read(2_000_000))
    finally:
        conn.close()


def smoke(model):
    fn = {'name':'confirm_ready','description':'Confirm local readiness','parameters':{'type':'object','properties':{'status':{'type':'string','enum':['ready']}},'required':['status']}}
    reply = api('/api/chat', {'model':model,'stream':False,'think':False,'keep_alive':0,
                'options':{'num_ctx':2048,'temperature':0,'num_predict':128},
                'messages':[{'role':'user','content':'Call confirm_ready with status ready. No prose.'}],
                'tools':[{'type':'function','function':fn}]})
    calls = reply['message'].get('tool_calls', [])
    ok = len(calls)==1 and calls[0]['function']['name']=='confirm_ready' and calls[0]['function']['arguments']=={'status':'ready'}
    print(model, 'PASS' if ok else 'FAIL', '(синтетический вызов, без исполнения)')
    return 0 if ok else 1


def main():
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor'); s=sub.add_parser('smoke'); s.add_argument('model',choices=MODELS)
    n=sub.add_parser('new'); n.add_argument('--mode',choices=MODES); n.add_argument('--existing',action='store_true'); n.add_argument('--design',action='store_true'); n.add_argument('--task',required=True); n.add_argument('--stack',default='')
    a=p.parse_args()
    if a.cmd=='doctor':
        for name in ['git','node','npm','cline-app','ollama','penpot-cli']:
            print(name, shutil.which(name) or 'не обнаружен в PATH')
        names={x['name'] for x in api('/api/tags')['models']}
        for m in MODELS: print(m, 'установлена' if m in names else 'отсутствует')
    elif a.cmd=='smoke': return smoke(a.model)
    else:
        dest=packet(route(a.mode,a.existing,a.design),a.task,a.stack,ROOT/'runs'); print(f'В Cline: прочитай AGENTS.md и {dest}/task.json, затем выполни указанный workflow. Прогресс сохраняй в {dest}/progress.md.')
    return 0

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError,http.client.HTTPException) as exc: sys.exit(f'Остановлено: {exc}')
