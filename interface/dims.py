"""Print M-scheme and J-scheme dimensions of a partition file as JSON."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kshell', 'bin'))
import count_dim as c

snt, ptn = sys.argv[1:3]
nj, _, _, lorb, jorb, _ = c.read_snt(snt)
_, prty, pp, pn, pairs = c.read_ptn(ptn)
single = c.set_dim_singlej(jorb)

def species(parts, off):
    out = []
    for p in parts:
        mps = [{(0, 1): 1}] + [{(m, (-1) ** (lorb[off + i] * n)): d for m, d in single[jorb[off + i]][n].items()}
                               for i, n in enumerate(p)]
        out.append(c.mps_product(mps))
    return out

dp, dn, tot = species(pp, 0), species(pn, nj[0]), {}
by_p = {}
for a, b in pairs: by_p.setdefault(a, []).append(b)
for a, bs in by_p.items():          # sum the neutron side first: far fewer products
    s = {}
    for b in bs: c.mp_add(s, dn[b])
    c.mp_add(tot, c.mp_product(dp[a], s))
dim = {m: d for (m, p), d in tot.items() if p == prty and m >= 0}
print(json.dumps({'m': dim.get(min(dim), 0) if dim else 0,
                  'j': {m: dim[m] - dim.get(m + 2, 0) for m in sorted(dim)}}))
