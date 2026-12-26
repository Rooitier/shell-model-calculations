"""Uses a running interface the way the page does: 44Ti in both codes, then a run that is stopped."""
import json, time, urllib.request as u


def call(path, body=None):
    r = u.Request('http://127.0.0.1:8765' + path, None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(u.urlopen(r))


assert b'Shell model calculations' in u.urlopen('http://127.0.0.1:8765/').read()
assert call('/api/interactions')['big']
q = dict(snt='gxpf1a', z=22, n=22, parity=[1], trans=True, states=dict(mode='lowest', count=6))
res = []
for code in ('kshell', 'bigstick'):
    call('/api/run', dict(q, code=code))
    while call('/api/job')['state'] == 'running': time.sleep(.2)
    j = call('/api/job'); assert j['state'] == 'done', j
    r = call('/api/result/' + j['id']); res.append(r)
    print(code, round(r['seconds'], 1), 's', [(x['jj'] / 2, round(x['e'], 4)) for x in r['levels']], round(max(t['b'] for t in r['trans']), 2))
assert all(abs(a['e'] - b['e']) < .001 for a, b in zip(*(r['levels'] for r in res)))
assert all(abs(max(t['b'] for t in r['trans']) - 130.59) < .1 for r in res)      # the value on a Mac

call('/api/run', dict(q, z=24, n=24, code='kshell'))
time.sleep(3); call('/api/cancel', {})
for _ in range(50):
    if call('/api/job')['state'] != 'running': break
    time.sleep(.2)
print('stopped run:', call('/api/job')['state'])
assert call('/api/job')['state'] == 'stopped' and len(call('/api/history')) == 2
