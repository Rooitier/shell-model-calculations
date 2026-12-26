"""Installation test: 20Ne in the sd shell with USDB, in both codes. Leaves nothing in runs/."""
import json, os, shutil, sys, tempfile, time
import server

ENERGY, FIRST = -40.4723, 1.7466      # MeV: lowest state relative to 16O, and the first 2+ state


def run(code):
    q = dict(snt='usdb', z=10, n=10, parity=[1], trans=True, code=code, states=dict(mode='lowest', count=5))
    job = server.JOB = server.Job(server.clean(q), q)
    while job.state == 'running': time.sleep(.1)
    if job.state != 'done': sys.exit('%s: %s' % (code, json.dumps(job.info())[:2000]))
    with open(os.path.join(job.dir, 'result.json')) as f: r = json.load(f)
    lv = r['levels']
    if not r['trans']:
        with open(job.log, errors='replace') as f: tail = f.read().splitlines()[-45:]
        sys.exit('\n'.join(tail) + '\n%s gave no transitions. The end of its log is shown above.' % code)
    be2 = max(t['b'] for t in r['trans'] if t['kind'] == 'E2')
    print('    %-9s ground state %.4f MeV, first 2+ at %.4f MeV, largest B(E2) %.2f e2fm4' % (code, lv[0]['e'], lv[1]['ex'], be2))
    return lv[0]['e'], lv[1]['ex'], be2


if __name__ == '__main__':
    server.RUNS = tempfile.mkdtemp()
    try: a, b = run('kshell'), run('bigstick')
    finally: shutil.rmtree(server.RUNS, ignore_errors=True)
    ok = all(abs(x[0] - ENERGY) < .001 and abs(x[1] - FIRST) < .001 for x in (a, b)) and abs(a[2] - b[2]) < .1
    print('    Both codes agree with the expected result.' if ok else '    Expected %.4f and %.4f MeV.' % (ENERGY, FIRST))
    sys.exit(not ok)
