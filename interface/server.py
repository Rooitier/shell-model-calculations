#!/usr/bin/env python3
"""Local point-and-click front end for the shell-model codes kshell and BIGSTICK. Standard library only.
Serves http://127.0.0.1:8765 to this computer only."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import bigstick

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BIN, SNT = os.path.join(ROOT, 'kshell', 'bin'), os.path.join(ROOT, 'kshell', 'snt')
BIG = os.path.join(ROOT, 'bigstick', 'bin', 'bigstick-openmp.x')
RUNS = os.path.join(HERE, 'runs')
PORT = int(os.environ.get('KSHELL_PORT', 8765))
THREADS = max(1, (os.cpu_count() or 2) // 2)
LANC = 200                                    # Lanczos vectors kept on disk
WIN = os.name == 'nt'
CODES = {'kshell': 'kshell', 'bigstick': 'BIGSTICK'}
os.makedirs(RUNS, exist_ok=True)


def memory():
    if not WIN: return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    import ctypes
    class Status(ctypes.Structure):
        _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in 'abcdefg']
    m = Status(); m.size = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.a


RAM = memory()

EL = ('n H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr '
      'Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu '
      'Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn').split()
NAMES = {'w': 'USD', 'usda': 'USDA', 'usdb': 'USDB', 'ckpot': 'Cohen-Kurath (POT)', 'cwg2': 'CWG',
         'sdpf-m': 'SDPF-M', 'sdpf-mu': 'SDPF-MU', 'jj46Y16': 'jj46 (Yuan 2016)'}


class Bad(Exception):
    """A problem to show to the user."""


# ---------------------------------------------------------------- interactions
def read_snt(name):
    path = os.path.join(SNT, name + '.snt')
    notes, params, rows = [], {}, []
    with open(path, errors='replace') as f:
        for line in f:
            s = line.strip()
            if s.startswith('!namelist'):
                k, v = s[9:].split('=', 1)
                params[k.strip()] = v.strip()
            elif s.startswith('!'):
                if not rows: notes.append(s.strip('! '))
            elif s:
                rows.append(s.split('!')[0].split())
                if len(rows) > 60: break
    np_, nn, zc, nc = map(int, rows[0][:4])
    orbs = []
    for r in rows[1:1 + np_ + nn]:
        i, n, l, j, t = map(int, r[:5])
        orbs.append(dict(i=i, n=n, l=l, j=j, t=t, label='%d%s%d/2' % (n, 'spdfghijkl'[l], j), hw=2 * n + l))
    n1 = int(rows[1 + np_ + nn][0])
    for r in rows[2 + np_ + nn:2 + np_ + nn + n1]:
        if r[0] == r[1]: orbs[int(r[0]) - 1]['spe'] = float(r[2])
    note = [x for x in notes if x and not re.match(r'(default input|model space|interaction$|index|num,|i +j)', x)]
    par = {tz: {(-1) ** o['l']: o['j'] for o in orbs if o['t'] == tz} for tz in (-1, 1)}
    cm = any(abs(a['j'] - b['j']) <= 2 and a['l'] % 2 != b['l'] % 2 and a['t'] == b['t'] for a in orbs for b in orbs)
    return dict(id=name, name=NAMES.get(name, name.upper()), z=zc, n=nc, orbits=orbs, params=params,
                note=note[:4], cm=cm, mixed=any(len(p) > 1 for p in par.values()) or
                len({(-1) ** o['l'] for o in orbs}) > 1)


INTER = {}
for fn in sorted(os.listdir(SNT)):
    if fn.endswith('.snt'):
        try: INTER[fn[:-4]] = read_snt(fn[:-4])
        except Exception as e: print('skipping', fn, e)


# ---------------------------------------------------------------- input checks
def integer(v, lo, hi, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or not lo <= v <= hi:
        raise Bad('%s must be a whole number from %d to %d.' % (what, lo, hi))
    return int(v)


def number(v, lo, hi, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise Bad('%s must be between %g and %g.' % (what, lo, hi))
    return float(v)


def clean(q):
    code = q.get('code', 'kshell')
    if code not in CODES: raise Bad('Choose kshell or BIGSTICK.')
    if q.get('snt') not in INTER: raise Bad('Choose an interaction.')
    it = INTER[q['snt']]
    cap = {t: sum(o['j'] + 1 for o in it['orbits'] if o['t'] == t) for t in (-1, 1)}
    z = integer(q.get('z'), it['z'], it['z'] + cap[-1], 'Z')
    n = integer(q.get('n'), it['n'], it['n'] + cap[1], 'N')
    val = {-1: z - it['z'], 1: n - it['n']}
    if sum(val.values()) == 0: raise Bad('This nucleus is the inert core: there are no active nucleons to calculate.')
    lim = {}
    for o in it['orbits']:
        a, b = (q.get('limits') or {}).get(str(o['i']), [0, o['j'] + 1])
        a = integer(a, 0, o['j'] + 1, o['label'] + ' minimum')
        b = integer(b, 0, o['j'] + 1, o['label'] + ' maximum')
        if a > b: raise Bad('%s: the minimum is larger than the maximum.' % o['label'])
        lim[o['i']] = (a, b)
    for t, w in ((-1, 'proton'), (1, 'neutron')):
        ii = [o['i'] for o in it['orbits'] if o['t'] == t]
        if sum(lim[i][1] for i in ii) < val[t]:
            raise Bad('The %s orbits you left on cannot hold %d %ss. Switch on more orbits.' % (w, val[t], w))
        if sum(lim[i][0] for i in ii) > val[t]:
            raise Bad('The %s minimums add up to more than %d %ss.' % (w, val[t], w))
    if code == 'bigstick':
        part = [o for o in it['orbits'] if lim[o['i']][0] > 0 or 0 < lim[o['i']][1] < min(o['j'] + 1, val[o['t']])]
        if part:
            raise Bad('BIGSTICK can switch an orbit on or off, but it cannot set a minimum or maximum for one orbit (%s %s). '
                      'Set that orbit to all or off, or use kshell.' % ('proton' if part[0]['t'] < 0 else 'neutron', part[0]['label']))
    hw = q.get('hw')
    if hw is not None: hw = integer(hw, 0, 20, 'Shell excitations')
    odd = (z + n - it['z'] - it['n']) % 2
    par = [p for p in q.get('parity') or [] if p in (1, -1)]
    st = q.get('states') or {}
    spins = []
    if st.get('mode') == 'spins':
        for s in st.get('spins') or []:
            jj = integer(s.get('jj'), 0, 80, 'Spin')
            if jj % 2 != odd: raise Bad('This nucleus only has %s spins.' % ('half-integer' if odd else 'integer'))
            if s.get('p') not in (1, -1): raise Bad('Choose a parity for each spin.')
            spins.append((jj, s['p'], integer(s.get('k'), 1, 30, 'Number of states')))
        if len({x[:2] for x in spins}) != len(spins): raise Bad('The same spin and parity is listed twice.')
        if not spins: raise Bad('Add at least one spin.')
        par = sorted({s[1] for s in spins}, reverse=True)
    elif not par: raise Bad('Choose a parity.')
    eff = [number(x, -5, 5, 'Effective charge') for x in (q.get('eff') or [1.5, .5])[:2]]
    osc = q.get('osc')           # oscillator-length formula of another interaction, for like-for-like E2 comparisons
    if osc not in (None, 1, 2): raise Bad('Unknown oscillator length.')
    return dict(code=code, osc=osc, snt=q['snt'], z=z, n=n, val=[val[-1], val[1]], limits=lim, hw=hw, parity=par, odd=odd,
                mode='spins' if spins else 'lowest', spins=spins,
                count=integer(st.get('count', 8), 1, 40, 'Number of states'),
                trans=bool(q.get('trans')), eff=eff, quench=number(q.get('quench', 1), 0, 2, 'Spin quenching'))


# ---------------------------------------------------------------- running kshell
def write_ptn(c, parity, d, timeout):
    """Create the partition file with kshell's own generator. Returns its name, or None if no states exist."""
    name = 'p.ptn' if parity == 1 else 'n.ptn'
    it = INTER[c['snt']]
    lims = [(i, a, b) for i, (a, b) in sorted(c['limits'].items())
            if a > 0 or b < it['orbits'][i - 1]['j'] + 1]
    mode = (1 if lims else 0) + (2 if c['hw'] is not None else 0)
    ans = '%d\n' % mode
    if mode >= 2: ans += '0 %d\n' % c['hw']
    if lims: ans += ''.join('%d\n%d %d\n' % x for x in lims) + '\n'
    path = os.path.join(d, name)
    if os.path.exists(path): os.remove(path)
    r = subprocess.run([sys.executable, os.path.join(BIN, 'gen_partition.py'), c['snt'] + '.snt', name,
                        str(c['val'][0]), str(c['val'][1]), '+' if parity == 1 else '-'],
                       cwd=d, input=ans, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=timeout)
    if 'No states in' in r.stdout or 'NO PARTITION' in r.stdout: return None
    if r.returncode or not os.path.exists(path):
        raise Bad('kshell could not set up this model space: ' + (r.stderr.strip().splitlines() or ['no details'])[-1])
    return name


def dims(c, d):
    """Dimension per parity. Raises Bad when the space is too large even to count."""
    shutil.copy(os.path.join(SNT, c['snt'] + '.snt'), d)
    out = {}
    try:
        for p in c['parity']:
            name = write_ptn(c, p, d, 15)
            if not name: continue
            r = subprocess.run([sys.executable, os.path.join(HERE, 'dims.py'), c['snt'] + '.snt', name], cwd=d,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=15)
            if r.returncode: raise Bad('Could not count the configurations for this choice.')
            x = json.loads(r.stdout)
            if x['m']: out[p] = x
    except subprocess.TimeoutExpired:
        raise Bad('This model space is too large for this computer. Switch off orbits or limit how many nucleons they hold.')
    return out


def mdim(x, m):
    """Number of basis states with 2M = m, from the number of levels of each spin."""
    return sum(k for jj, k in x['j'].items() if int(jj) >= m)


def iterations(keep): return max(400, 25 * keep)


def check_size(dd, c):
    big = max(x['m'] for x in dd.values())
    if c['code'] == 'bigstick':         # keeps its Lanczos vectors in memory, 4 bytes per number
        need = big * 4 * min(big, iterations(c['count'] + 4))
        return dict(max=big, mem=need, ok=need < .4 * RAM)
    if WIN:         # see mode_lv_hdd below
        need = big * 8 * min(big, LANC)
        return dict(max=big, mem=need, ok=need < .4 * RAM)
    need, free = big * 8 * LANC, shutil.disk_usage(RUNS).free
    return dict(max=big, disk=need, ok=need < .5 * free)


NUM = r'\s*(-?\d+\.?\d*)'
LEVEL = re.compile(r'^\s*(\d+)\s+<H>:%s\s+<JJ>:%s\s+J:\s*(-?\d+)/2\s+prty\s*(-?\d+)' % (NUM, NUM))


def parse_levels(path):
    out, cur = [], None
    with open(path, errors='replace') as f:
        for line in f:
            m = LEVEL.match(line)
            if m:
                cur = dict(k=int(m[1]), e=float(m[2]), jj=int(m[4]), p=int(m[5]), occ=[[], []])
                jx = cur['jj'] / 2.0
                cur['pure'] = abs(float(m[3]) - jx * (jx + 1)) < .02
                out.append(cur)
            elif cur is not None:
                t = re.search(r'\sT:\s*(-?\d+)/2', line)
                if t: cur['tt'] = int(t[1])
                h = re.search(r'<Hcm>:' + NUM, line)
                if h: cur['hcm'] = float(h[1])
                for s, i in (('<p Nj>', 0), ('<n Nj>', 1)):
                    if line.lstrip().startswith(s): cur['occ'][i] = [float(x) for x in line.split('>')[1].split()]
    return out


def parse_trans(path, kind):
    """Rows of the E2 or M1 table: (2J, k) left, (2J, k) right, B(left->right), B(right->left)."""
    rows, on = [], False
    with open(path, errors='replace') as f:
        for line in f:
            if line.startswith(' %s transition' % kind): on = True; continue
            if not on: continue
            if '2xJ' in line: continue
            if not line.strip(): on = False; continue
            try:
                rows.append((int(line[:2]), int(line[3:7]), int(line[17:19]), int(line[20:24]),
                             float(line[52:62]), float(line[62:72])))
            except ValueError: pass
    return rows


class Job:
    def __init__(self, c, raw):
        base = time.strftime('%Y%m%d-%H%M%S') + '-%s%d-%s' % (EL[c['z']], c['z'] + c['n'], c['snt'])
        if c['code'] != 'kshell': base += '-' + c['code']
        self.id, i = base, 1
        while os.path.exists(os.path.join(RUNS, self.id)):
            i += 1; self.id = '%s-%d' % (base, i)
        self.c, self.raw, self.dir = c, raw, os.path.join(RUNS, self.id)
        os.makedirs(self.dir)
        self.state, self.stage, self.error, self.proc = 'running', 'Setting up the model space', '', None
        self.step, self.steps, self.t0, self.t1, self.stop, self.log = 0, 1, time.time(), None, False, None
        threading.Thread(target=self.run, daemon=True).start()

    def info(self):
        tail = ''
        if self.log and os.path.exists(self.log):
            with open(self.log, 'rb') as f:
                f.seek(max(0, os.path.getsize(self.log) - 1500)); tail = f.read().decode(errors='replace')
            tail = '\n'.join(tail.splitlines()[-8:])
        return dict(id=self.id, state=self.state, stage=self.stage, error=self.error, step=self.step,
                    steps=self.steps, seconds=(self.t1 or time.time()) - self.t0, tail=tail)

    def cancel(self):
        self.stop = True
        p = self.proc
        if p and p.poll() is None:
            if WIN: p.kill()
            else: os.killpg(p.pid, signal.SIGTERM)

    def call(self, argv, log, stage, given=None):
        """Run one program in the job folder; returns (exit code, its output)."""
        if self.stop: raise Bad('Stopped.')
        self.stage, self.log = stage, os.path.join(self.dir, log)
        env = dict(os.environ, OMP_NUM_THREADS=str(THREADS), OMP_STACKSIZE='64m', GFORTRAN_UNBUFFERED_PRECONNECTED='y')
        own = dict(creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if WIN else dict(start_new_session=True)
        with open(self.log, 'w') as out:
            self.proc = subprocess.Popen(argv if WIN else ['nice'] + argv, cwd=self.dir, env=env, stdout=out, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL if given is None else given, **own)
            if self.stop: self.cancel()
            rc = self.proc.wait()
        self.step += 1
        with open(self.log, errors='replace') as f: return rc, f.read()

    def exe(self, prog, inp, log, stage):
        with open(os.path.join(self.dir, 'in.input'), 'w') as f:
            f.write('&input\n' + ''.join('  %s = %s\n' % kv for kv in inp.items()) + '&end\n')
        rc, text = self.call([os.path.join(BIN, prog), 'in.input'], log, stage)
        for fn in os.listdir(self.dir):
            if fn.startswith(('tmp_snapshot', 'tmp_lv')): os.remove(os.path.join(self.dir, fn))
        if self.stop: raise Bad('Stopped.')
        if rc or 'STOP' in text:
            raise Bad('kshell stopped with an error while: %s. The end of its log is shown below.' % stage.lower())
        return 'NOT converged' in text or 'JJ not converged' in text

    def common(self):
        c, it = self.c, INTER[self.c['snt']]
        P = it['params']
        gs = [float(x) * c['quench'] for x in P.get('gs', '5.585, -3.826').split(',')[:2]]
        return dict(fn_int='"%s.snt"' % c['snt'], eff_charge='%g, %g' % tuple(c['eff']), gl=P.get('gl', '1.0, 0.0'),
                    gs='%.4f, %.4f' % tuple(gs),
                    hw_type=str(c['osc'] or P.get('hw_type', '2' if (it['z'], it['n']) == (8, 8) else '1'))), P, it

    def solve(self, p, n, jj=None):
        """One kshell run. jj=None: lowest n states of parity p. Otherwise n states of spin jj/2."""
        base, P, it = self.common()
        s = 'pn'[p < 0]
        tag = '%s%d%s' % ('m' if jj is None else 'j', self.c['odd'] if jj is None else jj, s)
        restart = max(int(n * 1.5), 10)
        # mode_lv_hdd=1 keeps the Lanczos vectors on disk. kshell then renames files over older ones, which
        # Windows refuses, and it goes on with the old vectors. So on Windows they stay in memory.
        inp = dict(base, fn_ptn='"%s.ptn"' % s, mtot=self.c['odd'] if jj is None else jj,
                   is_double_j='.false.' if jj is None else '.true.', n_eigen=n, n_restart_vec=restart,
                   max_lanc_vec=max(LANC, restart + 50), maxiter=300, mode_lv_hdd=0 if WIN else 1, n_block=0,
                   beta_cm=P.get('beta_cm', '10.0' if it['cm'] else '0.0'))
        if 'orbs_ratio' in P: inp['orbs_ratio'] = P['orbs_ratio']
        if self.c['trans'] and jj is not None: inp['fn_save_wave'] = '"%s.wav"' % tag
        what = 'the lowest states' if jj is None else 'spin %s' % (jj // 2 if jj % 2 == 0 else '%d/2' % jj)
        log = 'log_%s.txt' % tag
        stage = 'Calculating %s, %s parity' % (what, 'positive' if p > 0 else 'negative')
        for tries in range(8):      # kshell can stop with 'JJ collapse' in small spaces; its own advice is add_randinit
            try: bad = self.exe('kshell.exe', inp, log, stage); break
            except Bad:
                with open(self.log, errors='replace') as f: collapse = 'JJ collapse' in f.read()
                if self.stop or not collapse or tries == 7: raise
                self.step -= 1
                inp['add_randinit'] = '%.1fd0' % (.1 * (tries + 1))
        lv = parse_levels(os.path.join(self.dir, log))
        if not lv: raise Bad('kshell finished but gave no levels. The end of its log is shown below.')
        for x in lv: x['wav'] = tag
        return lv[:n], bad

    def run(self):
        try: self.work(); self.state = 'done'
        except Bad as e: self.error, self.state = str(e), 'stopped' if self.stop else 'failed'
        except Exception as e: self.error, self.state = 'Unexpected problem: %r' % e, 'failed'
        self.t1 = time.time()
        for fn in os.listdir(self.dir):
            if fn.endswith(('.wav', '.wfn', '.dres', '.bigstick', '.lcoef')) or fn.startswith(('tmp_', 'fort.')) or fn == 'in.input': os.remove(os.path.join(self.dir, fn))
        if self.stop: shutil.rmtree(self.dir, ignore_errors=True)

    def work(self):
        c = self.c
        dd = dims(c, self.dir)
        if not dd: raise Bad('No states exist with this parity in this model space.')
        size = check_size(dd, c)
        if not size['ok'] and 'mem' in size:
            raise Bad('%s would need about %.0f GB of memory for this, more than this computer can spare. Limit the space first%s.'
                      % (CODES[c['code']], size['mem'] / 1e9, ', or use kshell' if c['code'] == 'bigstick' else ''))
        if not size['ok']: raise Bad('This needs about %.0f GB of temporary disk space, more than this computer can spare. '
                                     'Limit the orbits first.' % (size['disk'] / 1e9))
        levels, trans, warn, dropped = (self.bigstick if c['code'] == 'bigstick' else self.kshell)(dd)
        A = c['z'] + c['n']
        res = dict(id=self.id, code=c['code'], z=c['z'], n=c['n'], a=A, el=EL[c['z']], snt=c['snt'], name=INTER[c['snt']]['name'],
                   levels=levels, trans=trans, hasTrans=c['trans'], dim=size['max'], warn=warn, dropped=dropped, input=self.raw,
                   seconds=round(time.time() - self.t0, 1), when=time.strftime('%Y-%m-%d %H:%M'))
        with open(os.path.join(self.dir, 'result.json'), 'w') as f: json.dump(res, f)

    @staticmethod
    def rank(levels):
        levels.sort(key=lambda x: x['e'])
        seen = {}
        for i, x in enumerate(levels):
            seen[x['p'], x['jj']] = x['nj'] = seen.get((x['p'], x['jj']), 0) + 1
            x['i'], x['ex'] = i, round(x['e'] - levels[0]['e'], 5)

    def kshell(self, dd):
        c = self.c
        levels, warn, dropped = [], False, 0
        jobs = []
        if c['mode'] == 'spins':
            for jj, p, k in c['spins']:
                have = dd.get(p, {}).get('j', {}).get(str(jj), 0)
                if have: jobs.append((p, min(k, have), jj))
            if not jobs: raise Bad('None of the chosen spins exists in this model space.')
        else:
            self.steps = len(dd)
            for p in dd:
                # Two spins within about 1 keV can come out mixed at the edge of the requested set.
                # Ask for a few spare states, and for more if one of the wanted ones is still mixed.
                for spare in (4, 10, 20):
                    lv, bad = self.solve(p, min(c['count'] + spare, dd[p]['m']))
                    lv = lv[:c['count']]
                    if all(x['pure'] and x['jj'] >= 0 for x in lv): break
                    self.steps += 1
                mixed = [x for x in lv if not x['pure'] or x['jj'] < 0]
                dropped += len(mixed)
                levels += [x for x in lv if x not in mixed]; warn |= bad
            if c['trans']:       # transitions need states of good M=J, so recalculate each spin on its own
                n = {}
                for x in levels: n[x['p'], x['jj']] = n.get((x['p'], x['jj']), 0) + 1
                jobs = [(p, k, jj) for (p, jj), k in sorted(n.items(), key=lambda a: (-a[0][0], a[0][1]))]
                levels = []
        pairs = [(a, b) for i, a in enumerate(jobs) for b in jobs[i:] if a[0] == b[0] and abs(a[2] - b[2]) <= 4] \
            if c['trans'] else []
        self.steps = self.step + len(jobs) + len(pairs)
        for p, k, jj in jobs:
            lv, bad = self.solve(p, k, jj)
            levels += lv; warn |= bad
        self.rank(levels)
        idx = {(x['wav'], x['k']): x['i'] for x in levels}
        trans = []
        for (p, _, j1), (_, _, j2) in pairs:
            base, _, _ = self.common()
            s = 'pn'[p < 0]
            w1, w2 = 'j%d%s' % (j1, s), 'j%d%s' % (j2, s)
            inp = dict(base, fn_ptn_l='"%s.ptn"' % s, fn_ptn_r='"%s.ptn"' % s,
                       fn_load_wave_l='"%s.wav"' % w1, fn_load_wave_r='"%s.wav"' % w2)
            log = 'log_tr_%s_%s.txt' % (w1, w2)
            self.exe('transit.exe', inp, log, 'Calculating transitions')
            for kind in ('E2', 'M1'):
                for a, ka, b, kb, ab, ba in parse_trans(os.path.join(self.dir, log), kind):
                    ia, ib = idx.get((w1, ka)), idx.get((w2, kb))
                    if ia is None or ib is None or ia == ib or (w1 == w2 and ia < ib): continue
                    hi, lo, B = (ia, ib, ab) if ia > ib else (ib, ia, ba)
                    trans.append(dict(f=hi, t=lo, kind=kind, b=B))
        return levels, trans, warn, dropped

    # ------------------------------------------------------------ BIGSTICK
    def big(self, script, log, stage, tag):
        with open(os.path.join(self.dir, 'in_%s.txt' % tag), 'w') as f: f.write(script)
        with open(os.path.join(self.dir, 'in_%s.txt' % tag)) as f: rc, text = self.call([BIG], log, stage, f)
        if self.stop: raise Bad('Stopped.')
        if rc or 'STOPPING' in text or 'End of main program' not in text:
            raise Bad('BIGSTICK stopped with an error while: %s. The end of its log is shown below.' % stage.lower())
        return text

    def bigstick(self, dd):
        """The same calculation as kshell(), done by BIGSTICK: same interaction, orbits, limits and charges."""
        c, it, A = self.c, INTER[self.c['snt']], self.c['z'] + self.c['n']
        path = lambda fn: os.path.join(self.dir, fn)
        try: H = bigstick.Hamiltonian(path(c['snt'] + '.snt'), A)
        except ValueError as e: raise Bad('This interaction file uses something BIGSTICK cannot read here: %s.' % e)
        off = {i - 1 for i, (a, b) in c['limits'].items() if b == 0}
        base, P, _ = self.common()
        beta = float(P.get('beta_cm', '10.0' if it['cm'] else '0.0'))
        if beta:
            one, two, one_cm, two_cm = H.with_cm(beta)
            H.write_int(path('h.int'), one, two); H.write_int(path('cm.int'), one_cm, two_cm)
        else: H.write_int(path('h.int'), H.e, H.v)
        on = [o for i, o in enumerate(H.orb) if i not in off]
        quanta, two_par = c['hw'] is not None and len({2 * o[0] + o[1] for o in on}) > 1, len({o[1] % 2 for o in on}) > 1
        H.write_sps(path('sp.sps'), off, quanta)
        gl = [float(x) for x in base['gl'].split(',')]; gs = [float(x) for x in base['gs'].split(',')]
        osc = bigstick.oscillator(A, base['hw_type'])
        levels, trans, warn, dropped = [], [], False, 0
        self.steps = len(dd) * (1 + bool(beta) + 2 * c['trans'])

        def solve(p, jz, keep):
            dim, tag = mdim(dd[p], jz), 'm%d%s' % (jz, 'pn'[p < 0])
            keep = min(keep, dim)
            text = self.big(bigstick.script_solve(tag, c['val'], jz, two_par, p, c['hw'], quanta, dim, keep, iterations(keep)),
                            'log_%s.txt' % tag, 'Calculating the %s states' % ('positive-parity' if p > 0 else 'negative-parity'), tag)
            m = re.search(r'Total basis\s*=\s*(\d+)', text)
            if not m or int(m[1]) != dim:
                raise Bad('BIGSTICK built a different model space (%s states instead of %d), so its result would not be comparable.'
                          % (m[1] if m else 'unknown', dim))
            lv = bigstick.parse_levels(path(tag + '.res'))
            if not lv: raise Bad('BIGSTICK finished but gave no levels. The end of its log is shown below.')
            m = re.search(r'(\d+)\s+iterations', open(path(tag + '.res'), errors='replace').read())
            bad = dim > bigstick.EXACT and m is not None and int(m[1]) >= iterations(keep)
            count = {}
            for x in lv:            # nk: how many-th level of its spin in this run
                x['wav'], x['p'], x['raw'] = tag, p, x['e']
                if x['pure']: count[x['jj']] = x['nk'] = count.get(x['jj'], 0) + 1
            return lv, bad

        for p in dd:
            if c['mode'] == 'spins':
                want = {jj: min(k, dd[p]['j'].get(str(jj), 0)) for jj, q_, k in c['spins'] if q_ == p}
                want = {jj: k for jj, k in want.items() if k}
                if not want: continue
                jz, keep = min(want), max(10, 2 * sum(want.values()))
                while True:
                    lv, bad = solve(p, jz, keep)
                    pick = [x for jj, k in want.items() for x in [y for y in lv if y['jj'] == jj and y['pure']][:k]]
                    if len(pick) == sum(want.values()) or keep >= mdim(dd[p], jz): break
                    if keep >= 160: raise Bad('BIGSTICK finds the lowest states of all spins together, and some of the spins you '
                                              'asked for lie above its lowest 160. Use kshell for these, or ask for the lowest states.')
                    keep *= 2; self.steps += 1
            else:
                jz = c['odd']
                for spare in (4, 10, 20):
                    lv, bad = solve(p, jz, c['count'] + spare)
                    first = lv[:c['count']]
                    if all(x['pure'] for x in first): break
                    self.steps += 1
                pick = [x for x in first if x['pure']]
                dropped += len(first) - len(pick)
            tag, warn = lv[0]['wav'], warn or bad
            if beta:
                self.big(bigstick.script_expect(tag, 'x' + tag, 'cm'), 'log_x%s.txt' % tag, 'Checking the centre of mass', 'x' + tag)
                h = bigstick.parse_expect(path('x%s.res' % tag))
                if len(h) != len(lv): raise Bad('BIGSTICK gave no centre-of-mass values. The end of its log is shown below.')
                for x, v in zip(lv, h): x['hcm'], x['e'] = round(v, 5), round(x['e'] - beta * v, 5)
            zero = [0.0] * len(H.space)          # nothing is printed for a species without valence particles
            if it['z'] != it['n']:              # BIGSTICK counts only the valence isospin, so do not show it here
                for x in pick: x['tt'] = -1
            for x in pick:                       # occupations in the order of the interaction file
                x['occ'] = [[(x['occ'][t] or zero)[H.pos[i]] for i, o in enumerate(H.orb) if (o[3] > 0) == t] for t in (0, 1)]
            self.rank(pick)
            if c['trans']: trans += self.densities(pick, lv, p, jz, solve, H, (osc, c['eff'], gl, gs))
            levels += pick
        if not levels: raise Bad('None of the chosen spins exists in this model space.')
        levels = self.finish(levels, trans)
        for x in levels: x.pop('raw'); x.pop('nk')
        return levels, self.moved, warn, dropped

    def finish(self, levels, trans):
        """Number the levels of both parities together and renumber the transitions to match."""
        self.rank(levels)
        self.moved = []
        for a, b, kind, B in trans:              # (initial, final, kind, B(initial -> final))
            hi, lo = (a, b) if a['i'] > b['i'] else (b, a)
            self.moved.append(dict(f=hi['i'], t=lo['i'], kind=kind, b=B if hi is a else B * (a['jj'] + 1) / (b['jj'] + 1)))
        return levels

    def densities(self, pick, lv, p, jz, solve, H, how):
        out, todo = [], {}
        for i, a in enumerate(pick):
            for b in pick[:i]:
                for K, kind in ((2, 'E2'), (1, 'M1')):
                    if abs(a['jj'] - b['jj']) <= 2 * K <= a['jj'] + b['jj']:
                        # with M=0 on both sides the Clebsch-Gordan coefficient vanishes when Ji+Jf+K is odd: use M=1
                        todo.setdefault(2 if jz == 0 and ((a['jj'] + b['jj']) // 2 + K) % 2 else jz, []).append((a, b, K, kind))
        for m, rows in sorted(todo.items()):
            if m == jz: num = {id(x): x['k'] for x in pick}; use = lv
            else:
                use, bad = solve(p, m, len(lv))
                same = {(y['jj'], y['nk']): y for y in use if y['pure']}
                num = {}
                for x in {id(x): x for r_ in rows for x in r_[:2]}.values():
                    y = same.get((x['jj'], x['nk']))
                    if not y or abs(y['raw'] - x['raw']) > .002: raise Bad('BIGSTICK could not match the levels for the transitions. '
                                                                           'Ask for a few more or fewer states.')
                    num[id(x)] = y['k']
            tag = use[0]['wav']
            top = max(num[id(x)] for r_ in rows for x in r_[:2])
            self.big(bigstick.script_density(tag, 'd' + tag, top), 'log_d%s.txt' % tag, 'Calculating transitions', 'd' + tag)
            want = {(num[id(a)], num[id(b)]) for a, b, _, _ in rows}
            rho = bigstick.parse_densities(os.path.join(self.dir, 'd%s.dres' % tag), want)
            for a, b, K, kind in rows:
                r_ = rho.get((num[id(a)], num[id(b)]))
                if r_ is None: raise Bad('BIGSTICK did not give the densities needed for the transitions.')
                out.append((a, b, kind, bigstick.strength(r_.get(K, []), K, H.space, a['jj'], *how)))
        return out


JOB, LOCK, RUN_ID = None, threading.Lock(), re.compile(r'^[\w.-]+$')


def history():
    out = []
    for d in sorted(os.listdir(RUNS), reverse=True):
        try:
            with open(os.path.join(RUNS, d, 'result.json')) as f: r = json.load(f)
            out.append(dict({k: r[k] for k in ('id', 'a', 'el', 'name', 'when', 'seconds', 'dim')}, code=r.get('code', 'kshell'), count=len(r['levels'])))
        except (OSError, ValueError, KeyError): pass
    return out


class Server(ThreadingHTTPServer):
    allow_reuse_address = not WIN      # on Windows this would let two copies share the port


class Web(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, kind='application/json'):
        if not isinstance(body, bytes): body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers(); self.wfile.write(body)

    def local(self):       # only pages served by this program may talk to it
        ok = {'127.0.0.1:%d' % PORT, 'localhost:%d' % PORT}
        o = self.headers.get('Origin')
        if self.headers.get('Host') in ok and (o is None or o.split('://')[-1] in ok): return True
        self.send(403, {'error': 'Not allowed'}); return False

    def do_GET(self):
        if not self.local(): return
        p = self.path.split('?')[0]
        if p == '/':
            with open(os.path.join(HERE, 'static', 'index.html'), 'rb') as f: return self.send(200, f.read(), 'text/html')
        if p == '/api/interactions': return self.send(200, {'list': list(INTER.values()), 'el': EL, 'big': os.path.exists(BIG)})
        if p == '/api/job': return self.send(200, JOB.info() if JOB else {'state': 'none'})
        if p == '/api/history': return self.send(200, history())
        if p.startswith('/api/result/') and RUN_ID.match(p[12:]):
            try:
                with open(os.path.join(RUNS, p[12:], 'result.json'), 'rb') as f: return self.send(200, f.read())
            except OSError: pass
        self.send(404, {'error': 'Not found'})

    def do_POST(self):
        global JOB
        if not self.local(): return
        try:
            if 'application/json' not in self.headers.get('Content-Type', ''): raise Bad('Expected JSON.')
            q = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 100000)) or b'{}')
            if self.path == '/api/estimate':
                c = clean(q)
                with tempfile.TemporaryDirectory() as d: dd = dims(c, d)
                if not dd: raise Bad('No states exist with this parity in this model space.')
                return self.send(200, dict(check_size(dd, c), parities={str(p): x for p, x in dd.items()}))
            if self.path == '/api/run':
                with LOCK:
                    if JOB and JOB.state == 'running': raise Bad('A calculation is already running.')
                    JOB = Job(clean(q), q)
                return self.send(200, JOB.info())
            if self.path == '/api/cancel':
                if JOB: JOB.cancel()
                return self.send(200, {'ok': True})
            self.send(404, {'error': 'Not found'})
        except Bad as e: self.send(400, {'error': str(e)})
        except (ValueError, TypeError, AttributeError, KeyError): self.send(400, {'error': 'That input was not understood.'})


if __name__ == '__main__':
    url = 'http://127.0.0.1:%d' % PORT
    try: srv = Server(('127.0.0.1', PORT), Web)
    except OSError:
        print('Already running, opening', url); webbrowser.open(url); sys.exit()
    print('Shell-model interface at %s\nKeep this window open. Press Ctrl+C to stop.' % url)
    if '--no-open' not in sys.argv: threading.Timer(.5, webbrowser.open, [url]).start()
    try: srv.serve_forever()
    except KeyboardInterrupt:
        if JOB: JOB.cancel()
