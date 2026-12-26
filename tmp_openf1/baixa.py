import json,time,urllib.request
B='https://api.openf1.org/v1/'
def g(u):
    for t in range(6):
        try:
            time.sleep(2.2)
            with urllib.request.urlopen(urllib.request.Request(B+u,headers={'User-Agent':'pcg-juninho-simuladores/1.0'}),timeout=60) as r: return json.load(r)
        except Exception as e: print(u,e,flush=True); time.sleep(10)
S=g('sessions?year=2026&session_type=Race'); json.dump(S,open('tmp_openf1/sessions.json','w'))
keys=[s['session_key'] for s in S if s['session_name']=='Sprint']+[[s for s in S if s['session_name']=='Race'][i]['session_key'] for i in (-1,4,10)]
for k in keys:
    for e in ('laps','position','pit'):
        json.dump(g(f'{e}?session_key={k}'),open(f'tmp_openf1/{k}-{e}.json','w'))
