"""Generate a review-only static prototype using local Ollama. Never execute it."""
import argparse
import json
from pathlib import Path
import sys
import uuid
try:
    from .agent import api, ROOT, MODELS
except ImportError:
    from agent import api, ROOT, MODELS

NAMES=('index.html','style.css','app.js')
SCHEMA={'type':'object','additionalProperties':False,'required':list(NAMES),'properties':{name:{'type':'string'} for name in NAMES}}

def validate(text):
    obj=json.loads(text)
    if not isinstance(obj,dict) or set(obj)!=set(NAMES) or any(not isinstance(s,str) or not s.strip() or len(s)>40000 for s in obj.values()):
        raise ValueError('Ответ не является полным пакетом из трёх файлов.')
    return obj

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--task',required=True); p.add_argument('--model',choices=MODELS,default=MODELS[0]); a=p.parse_args()
    if not 1<=len(a.task.strip())<=1500: p.error('Задание должно содержать 1–1500 символов.')
    r=api('/api/chat',{'model':a.model,'think':False,'stream':False,'keep_alive':0,'format':SCHEMA,'options':{'temperature':0.2,'num_ctx':4096,'num_predict':2300},'messages':[{'role':'system','content':'Create a complete small accessible offline prototype matching the user brief. Return exactly index.html, style.css and app.js as JSON strings. Reference the local CSS and JS by filename. Use native HTML controls, visible focus, responsive CSS. No network, external assets, or libraries. Do not include markdown fences.'},{'role':'user','content':a.task}]})
    files=validate(r['message']['content']); runs=ROOT/'runs'
    if runs.is_symlink(): raise ValueError('runs не должен быть ссылкой')
    runs.mkdir(mode=0o700,exist_ok=True); out=runs/('slice-'+uuid.uuid4().hex[:12]); out.mkdir(mode=0o700)
    for name in NAMES: (out/name).write_text(files[name])
    print(f'{out}: непроверенный прототип; проверьте код и сценарий перед открытием. Ничего не запущено.')
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError) as e: sys.exit(str(e))
