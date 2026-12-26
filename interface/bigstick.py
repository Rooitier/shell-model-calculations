"""Everything needed to run BIGSTICK on the same problem as kshell. Standard library only.
Reads a kshell .snt interaction and writes BIGSTICK input; reads levels, occupations and
one-body densities back; works out B(E2) and B(M1) with kshell's operators and conventions."""
import math, os, re

DMA, HC = (938.27231 + 939.56563) / 2, 197.32696      # same constants as kshell
EXACT = 600                      # below this dimension BIGSTICK diagonalises the whole matrix
F = [1.0]
for _i in range(1, 160): F.append(F[-1] * _i)


# ---------------------------------------------------------------- angular momentum and oscillator
def sixj(a, b, c, d, e, f):
    """6j symbol; arguments are doubled."""
    def tri(x, y, z):
        if (x + y + z) % 2 or z < abs(x - y) or z > x + y: return None
        return F[(x + y - z) // 2] * F[(x - y + z) // 2] * F[(-x + y + z) // 2] / F[(x + y + z) // 2 + 1]
    t = [tri(a, b, c), tri(a, e, f), tri(d, b, f), tri(d, e, c)]
    if None in t: return 0.0
    lo = max(a + b + c, a + e + f, d + b + f, d + e + c) // 2
    hi = min(a + b + d + e, b + c + e + f, c + a + f + d) // 2
    s = 0.0
    for k in range(lo, hi + 1):
        s += (-1) ** k * F[k + 1] / (F[k - (a + b + c) // 2] * F[k - (a + e + f) // 2] * F[k - (d + b + f) // 2] *
             F[k - (d + e + c) // 2] * F[(a + b + d + e) // 2 - k] * F[(b + c + e + f) // 2 - k] * F[(c + a + f + d) // 2 - k])
    return s * math.sqrt(t[0] * t[1] * t[2] * t[3])


def cg(j1, m1, j2, m2, j, m):
    """Clebsch-Gordan coefficient; arguments are doubled."""
    if m1 + m2 != m or j < abs(j1 - j2) or j > j1 + j2 or abs(m1) > j1 or abs(m2) > j2 or abs(m) > j: return 0.0
    f = lambda x: F[x // 2]
    pre = math.sqrt((j + 1) * f(j1 + j2 - j) * f(j1 - j2 + j) * f(-j1 + j2 + j) / f(j1 + j2 + j + 2) *
                    f(j + m) * f(j - m) * f(j1 + m1) * f(j1 - m1) * f(j2 + m2) * f(j2 - m2))
    s = 0.0
    for k in range(0, j1 + j2 + 2):
        x = [2 * k, j1 + j2 - j - 2 * k, j1 - m1 - 2 * k, j2 + m2 - 2 * k, j - j2 + m1 + 2 * k, j - j1 - m2 + 2 * k]
        if min(x) >= 0: s += (-1) ** k / math.prod(f(y) for y in x)
    return pre * s


def r2(n1, l1, n2, l2):
    """<n1 l1| r^2 |n2 l2> in units of b^2, radial functions positive at the origin."""
    if l1 == l2:
        if n1 == n2: return 2 * n1 + l1 + 1.5
        if abs(n1 - n2) == 1: n = max(n1, n2); return -math.sqrt(n * (n + l1 + .5))
        return 0.0
    if l1 > l2: n1, l1, n2, l2 = n2, l2, n1, l1       # now l2 = l1 + 2
    if l2 != l1 + 2: return 0.0
    if n2 == n1: return math.sqrt((n1 + l1 + 1.5) * (n1 + l1 + 2.5))
    if n2 == n1 - 1: return -2 * math.sqrt(n1 * (n1 + l1 + 1.5))
    if n2 == n1 - 2: return math.sqrt(n1 * (n1 - 1))
    return 0.0


def e2_sp(a, b):
    """<a|| r^2 Y2 ||b> / b^2."""
    (n1, l1, j1), (n2, l2, j2) = a, b
    if (l1 + l2) % 2 or abs(l1 - l2) > 2 or abs(j1 - j2) > 4 or j1 + j2 < 4: return 0.0
    return (-1) ** (l1 + l2 + 1 + (j1 + j2) // 2) * cg(j2, 1, 4, 0, j1, 1) * math.sqrt((j2 + 1) * 5 / (4 * math.pi)) * r2(n1, l1, n2, l2)


def m1_sp(a, b, gl, gs):
    """<a|| sqrt(3/4pi) (gl l + gs s) ||b>."""
    (n1, l1, j1), (n2, l2, j2) = a, b
    if n1 != n2 or l1 != l2: return 0.0
    l = (-1) ** (l1 + 1 + (j2 + 1) // 2) * math.sqrt(l1 * (l1 + 1) * (2 * l1 + 1) * (j1 + 1) * (j2 + 1)) * sixj(2 * l1, j1, 1, j2, 2 * l2, 2)
    s = (-1) ** (l1 + 1 + (j1 + 1) // 2) * math.sqrt(1.5 * (j1 + 1) * (j2 + 1)) * sixj(1, j1, 2 * l1, j2, 1, 2)
    return math.sqrt(3 / (4 * math.pi)) * (gl * l + gs * s)


def vec_j(a, b, rad):
    """kshell's radius_j (rad=True) and nabla_j."""
    (n1, l1, j1), (n2, l2, j2) = a, b
    if n1 == n2 and l1 == l2 + 1: r = math.sqrt((l2 + 1) * (n2 + l2 + 1.5)) * (1 if rad else -1)
    elif n1 == n2 - 1 and l1 == l2 + 1: r = -math.sqrt((l2 + 1) * n2)
    elif n1 == n2 and l1 == l2 - 1: r = -math.sqrt(l2 * (n2 + l2 + .5))
    elif n1 == n2 + 1 and l1 == l2 - 1: r = math.sqrt(l2 * (n2 + 1)) * (1 if rad else -1)
    else: return 0.0
    return r * (-1) ** (((3 + 2 * l1 + j2) % 4) // 2) * math.sqrt((j1 + 1) * (j2 + 1)) * sixj(j1, 2, j2, 2 * l2, 1, 2 * l1)


def hcm2(a, b, c, d, J):
    """Two-body part of kshell's centre-of-mass Hamiltonian. Orbits are (n, l, 2j, tz)."""
    if a[3] + b[3] != c[3] + d[3] or (a[1] + b[1] + c[1] + d[1]) % 2: return 0.0
    f = lambda x, y: (vec_j(x[:3], y[:3], True), vec_j(x[:3], y[:3], False)) if x[3] == y[3] else (0, 0)
    def term(c, d):
        (r1, p1), (r2_, p2) = f(a, c), f(b, d)
        return (r1 * r2_ - p1 * p2) * sixj(a[2], b[2], 2 * J, d[2], c[2], 2) if r1 or p1 else 0.0
    r = (-1) ** ((b[2] + c[2]) // 2 - J) * term(c, d)
    if c[3] == d[3]: r -= (-1) ** ((c[2] + d[2]) // 2 - J) * (-1) ** ((b[2] + d[2]) // 2 - J) * term(d, c)
    return r / (math.sqrt(2) if a == b else 1) / (math.sqrt(2) if c == d else 1)


# ---------------------------------------------------------------- the interaction
class Hamiltonian:
    def __init__(self, path, mass):
        with open(path, errors='replace') as f:
            rows = [r for r in (l.split('!')[0].split() for l in f) if r]
        np_, nn, zc, nc = map(int, rows[0][:4])
        k = np_ + nn
        self.orb = [tuple(map(int, r[1:5])) for r in rows[1:1 + k]]
        self.core = (zc, nc)
        n1, meth1 = map(int, rows[1 + k][:2])
        if meth1: raise ValueError('one-body format')
        self.e = [0.0] * k
        for r in rows[2 + k:2 + k + n1]:
            a, b = int(r[0]) - 1, int(r[1]) - 1
            if a != b and float(r[2]): raise ValueError('off-diagonal one-body terms')
            self.e[a] = float(r[2])
        h = rows[2 + k + n1]
        if int(h[1]) not in (0, 1): raise ValueError('two-body format')
        self.scale = (mass / float(h[2])) ** float(h[3]) if int(h[1]) else 1.0
        self.v = {}
        for r in rows[3 + k + n1:3 + k + n1 + int(h[0])]:
            a, b, c, d, J = (int(x) for x in r[:5])
            v = float(r[5]) * self.scale
            a, b, s = self.order(a - 1, b - 1, J); c, d, t = self.order(c - 1, d - 1, J)
            self.v[self.key(a, b, c, d, J)] = v * s * t         # like kshell, a repeated element replaces the first
        self.space = list(dict.fromkeys(o[:3] for o in self.orb))          # one list for both species
        self.pos = [self.space.index(o[:3]) for o in self.orb]

    def order(self, a, b, J):
        return (a, b, 1) if a <= b else (b, a, -(-1) ** ((self.orb[a][2] + self.orb[b][2]) // 2 - J))

    @staticmethod
    def key(a, b, c, d, J): return (a, b, c, d, J) if (a, b) <= (c, d) else (c, d, a, b, J)

    def core_orbits(self):
        out = []
        for t, num in ((-1, self.core[0]), (1, self.core[1])):
            tot = N = 0
            while tot < num:
                for n in range(N // 2 + 1):
                    l = N - 2 * n
                    for j in ((2 * l + 1, 2 * l - 1) if l else (1,)):
                        if tot < num and (n, l, j, t) not in self.orb: out.append((n, l, j, t)); tot += j + 1
                N += 1
            if tot != num: raise ValueError('core')
        return out

    def hcm(self):
        """(one-body, two-body) centre-of-mass Hamiltonian for the valence orbits."""
        core, one = self.core_orbits(), []
        for o in self.orb:
            x = 2 * o[0] + o[1]
            for c in core:
                x += sum((2 * J + 1) * hcm2(c, o, c, o, J) for J in range(abs(c[2] - o[2]) // 2, (c[2] + o[2]) // 2 + 1)) / (o[2] + 1)
            one.append(x)
        two, pairs, O = {}, {}, self.orb
        for a in range(len(O)):
            for b in range(a, len(O)):
                for J in range(abs(O[a][2] - O[b][2]) // 2, (O[a][2] + O[b][2]) // 2 + 1):
                    if a == b and J % 2: continue
                    pairs.setdefault((O[a][3] + O[b][3], (O[a][1] + O[b][1]) % 2, J), []).append((a, b))
        for (_, _, J), pp in pairs.items():
            for i, (a, b) in enumerate(pp):
                for c, d in pp[i:]:
                    x = hcm2(O[a], O[b], O[c], O[d], J)
                    if abs(x) > 1e-12: two[self.key(a, b, c, d, J)] = x
        return one, two

    def write_sps(self, path, off, quanta):
        """Orbit list. Orbits in `off` (indices from 0) are switched off (weight 99).
        Weights are oscillator quanta when excitations are limited, else 0: with "no truncation"
        BIGSTICK would forget the 99s if the weights differed."""
        w = [[99, 99] for _ in self.space]
        for i, o in enumerate(self.orb):
            if i not in off: w[self.pos[i]][o[3] > 0] = 2 * o[0] + o[1] if quanta else 0
        with open(path, 'w') as f:
            f.write('pnw\n%d\n' % len(self.space))
            for (n, l, j), (p, q) in zip(self.space, w): f.write('%d.0 %d.0 %.1f %d %d\n' % (n, l, j / 2, p, q))

    def write_int(self, path, one, two):
        N = len(self.space)
        lab = [p + 1 + (N if o[3] > 0 else 0) for p, o in zip(self.pos, self.orb)]
        e = [0.0] * (2 * N)
        for i, x in enumerate(one): e[lab[i] - 1] = x
        with open(path, 'w') as f:
            f.write('! xpn\n%d %s\n' % (len(two), ' '.join('%.7f' % x for x in e)))
            for (a, b, c, d, J), v in two.items():
                f.write('%d %d %d %d %d 1 %.8f\n' % (lab[a], lab[b], lab[c], lab[d], J, v))

    def with_cm(self, beta):
        one, two = self.hcm()
        v = dict(self.v)
        for k, x in two.items(): v[k] = v.get(k, 0.0) + beta * x
        return [e + beta * x for e, x in zip(self.e, one)], v, one, two


# ---------------------------------------------------------------- conversation with the program
def script_solve(out, val, jz, two_parities, parity, maxw, quanta, dim, keep, iters):
    """The answers BIGSTICK asks for, in order: spectrum, occupations and saved wavefunctions."""
    s = ['p', out, 'sp', '%d %d' % tuple(val), str(jz)]
    if two_parities: s.append('+' if parity > 0 else '-')
    if quanta: s += ['y', str(maxw)]
    s += ['xpn', 'h', '1 1 1 0', '1 1 1 1 1', 'end']
    s += ['ex', str(keep)] if dim <= EXACT else ['lc', '%d %d' % (keep, iters), '5', '1', '0.00001']
    return '\n'.join(s) + '\n'


def script_density(wfn, out, n): return 'dxp\n%s\n%s\n1 %d\n1 %d\n' % (wfn, out, n, n)
def script_expect(wfn, out, ham): return 'x\n%s\n%s\nxpn\n%s\n1 1 1 0\n1 1 1 1 1\nend\n' % (wfn, out, ham)


NUM = r'\s+(-?\d+\.\d+)'
STATE = re.compile(r'^\s*(\d+)%s%s%s%s\s+(-?\d+)\s*$' % (NUM, NUM, NUM, NUM))


def parse_levels(path):
    out, cur = [], None
    with open(path, errors='replace') as f:
        for line in f:
            m = STATE.match(line)
            if m: cur = None
            if m and out and int(m[1]) == out[-1]['k']: continue       # printed twice when only one species is active
            if m:
                j, t = float(m[4]), float(m[5])
                jj = round(2 * j)
                out.append(dict(k=int(m[1]), e=float(m[2]), jj=jj, p=int(m[6]), tt=round(2 * t) if abs(t - round(2 * t) / 2) < .02 else -1, pure=abs(j - jj / 2) < .02, occ=[[], []]))
            elif out and re.match(r'\s*[pn][ _]occ:', line):
                s = line.split('occ:'); cur = out[-1]['occ'][s[0].strip()[0] == 'n']
                cur += [float(x) for x in s[1].split()]
            elif cur and re.match(r'[\s\d.-]+$', line) and line.strip(): cur += [float(x) for x in line.split()]    # long lists wrap
    return out


def parse_expect(path):
    """<O> for each state of an 'x' run."""
    out = []
    with open(path, errors='replace') as f:
        for line in f:
            x = line.split()
            if len(x) == 6 and x[0] == str(len(out) + 1):
                try: out.append(float(x[4]))
                except ValueError: pass
    return out


HEAD = re.compile(r'(Initial|Final)\s+state\s+#\s*(\d+)\s+E\s*=\s*(-?[\d.]+)\s+2xJ, 2xT\s*=\s*(-?\d+)')


def parse_densities(path, want):
    """{(i, f): {K: [(a, b, proton, neutron)]}} for the pairs in `want`."""
    out, i, cur, on = {}, 0, None, False
    with open(path, errors='replace') as f:
        for line in f:
            m = HEAD.search(line)
            if m:
                on = False
                if m[1] == 'Initial': i = int(m[2])
                else:
                    k = (i, int(m[2])); cur = out.setdefault(k, {}) if k in want else None
                continue
            if cur is None: continue
            m = re.match(r'\s*Jt\s*=\s*(\d+)', line)
            if m: rows = cur.setdefault(int(m[1]), []); on = True; continue
            if on:
                x = line.split()
                if len(x) == 4 and '=' not in line: rows.append((int(x[0]) - 1, int(x[1]) - 1, float(x[2]), float(x[3])))
                else: on = False
    return out


def oscillator(A, hw_type):
    hw = 41 * A ** (-1 / 3) if int(hw_type) == 1 else 45 * A ** (-1 / 3) - 25 * A ** (-2 / 3)
    return HC / math.sqrt(hw * DMA)


def strength(rows, K, space, two_ji, b, eff, gl, gs):
    """B(E2) or B(M1), initial -> final."""
    s = 0.0
    for a, c, p, n in rows:
        x, y = space[a], space[c]
        if K == 2: m = e2_sp(x, y) * b * b; s += m * (eff[0] * p + eff[1] * n)
        else: s += m1_sp(x, y, gl[0], gs[0]) * p + m1_sp(x, y, gl[1], gs[1]) * n
    return s * s / (two_ji + 1)
