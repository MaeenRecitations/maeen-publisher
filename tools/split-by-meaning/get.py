import json,subprocess,os
from concurrent.futures import ThreadPoolExecutor
def g(a):
    c,l=a; f=f'g_{c:03d}_{l}.json'
    if os.path.exists(f): return
    out=[];p=1
    while p:
        for t in range(5):
            r=subprocess.run(['curl','-s','-m','60',f'https://api.quran.com/api/v4/verses/by_chapter/{c}?words=true&language={l}&per_page=50&page={p}&word_fields=text_uthmani'],capture_output=True,encoding='utf-8').stdout
            try: d=json.loads(r); d['verses']; break
            except Exception: d=None
        if not d: print('fail',a,p); return
        for v in d['verses']: out.append([[w['text_uthmani'],w['translation']['text'] or ''] for w in v['words'] if w['char_type_name']=='word'])
        p=d['pagination']['next_page']
    json.dump(out,open(f,'w',encoding='utf-8'),ensure_ascii=False)
with ThreadPoolExecutor(6) as ex: list(ex.map(g,[(c,l) for c in range(1,115) for l in('en','ur','id')]))
for i in (20,54,134): subprocess.run(['curl','-s','-m','120','-o',f't_{i}.json',f'https://api.quran.com/api/v4/quran/translations/{i}'])
