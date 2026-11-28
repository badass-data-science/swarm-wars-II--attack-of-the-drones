#!/usr/bin/env python3
"""Pooled trust calibration (stdlib only).

  python3 analysis/trust_pooled.py DIR [LAMBDA]

DIR holds
  train_tau<τ>_op<o>_b<base>.json   override branches (k = −1 factual at 20 s; k ≥ 0 arms
                                    'suppress' and 5), seeds 70001–70400
  test_tau<τ>_op<o>_b<base>.json    direct policy runs (sweep = hold; op 0 = no operator,
                                    which is what "ignore every override" amounts to), seeds 80001–80400

Per operator and τ, the trust record gives, for each arm a ∈ {ignore, 5 s}, the
per-engagement additive advantage over the 20 s default,
  d_a(s) = Σ_e [J(override e at arm a) − J(factual)]   (negative = arm better).
Policies (pre-registered): raw = arm with the lowest mean estimate; shrunk = empirical-Bayes
posterior of each d̄_a toward 0 (the default), switching only if the posterior is
negative; conservative = switch only if the 95% CI of d̄_a lies below 0. Baselines:
always 20 s, 5 s, ignore; hindsight = best arm on the test seeds.
J = pilot damage + λ·drones lost (λ = 10).
"""
import json, math, os, random, statistics as st, sys
from collections import defaultdict

OPS = {1: 'panicky', 2: 'erratic', 3: 'anticipatory'}
ARMS = ('ignore', 5, 20)


def ci(x):
    m = st.mean(x); se = st.stdev(x) / math.sqrt(len(x)); return m, se


def load_rows(d, prefix):
    rows = []
    for f in os.listdir(d):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            rows += json.load(open(os.path.join(d, f)))
    return rows


def main(d, lam=10.0):
    J = lambda r: r['leaderDamage'] + lam * r['dronesLost']
    taus = sorted({int(f.split('_tau')[1].split('_')[0]) for f in os.listdir(d) if f.startswith('train_tau')})
    cells = {}
    for tau in taus:
        none = {r['seed']: r for r in load_rows(d, f'test_tau{tau}_op0_')}
        for op in OPS:
            tr = load_rows(d, f'train_tau{tau}_op{op}_')
            te = defaultdict(dict)
            for r in load_rows(d, f'test_tau{tau}_op{op}_'): te[r['sweep']][r['seed']] = r
            if not tr or not te or not none: continue
            fact = {r['seed']: r for r in tr if r['k'] == -1}
            br = defaultdict(dict)
            for r in tr:
                if r['k'] >= 0: br[(r['seed'], r['k'])][r['arm']] = r
            adv = {'ignore': [], 5: []}; events = []
            for s, f in fact.items():
                for a, key in (('ignore', 'suppress'), (5, 5)):
                    adv[a].append(sum(J(br[(s, e['k'])][key]) - J(f) for e in f['log'] if key in br.get((s, e['k']), {})))
                for e in f['log']:
                    b = br.get((s, e['k']), {})
                    if 'suppress' in b: events.append((e.get('orderAfter') or '?', e['locustsNear'] >= 4, J(b['suppress']) - J(f)))
            test_seeds = sorted(set(none) & set(te[20]) & set(te[5]))
            tj = {'ignore': st.mean(J(none[s]) for s in test_seeds), 5: st.mean(J(te[5][s]) for s in test_seeds), 20: st.mean(J(te[20][s]) for s in test_seeds)}
            tdiff = {a: ci([J((none if a == 'ignore' else te[a])[s]) - J(te[20][s]) for s in test_seeds]) for a in ('ignore', 5)}
            cells[(tau, op)] = dict(adv=adv, events=events, tj=tj, tdiff=tdiff, ntrain=len(fact), ntest=len(test_seeds),
                                    jtrain20=st.mean(J(f) for f in fact.values()))
    if not cells: print('no complete cells yet'); return
    # Empirical-Bayes prior variance of the true advantages, across all (τ, operator, arm) estimates.
    est = [(k, a, *ci(c['adv'][a])) for k, c in cells.items() for a in ('ignore', 5)]
    A2 = max(0.0, st.variance([m for *_, m, se in est]) - st.mean([se * se for *_, m, se in est]))
    print(f'J = pilot damage + {lam:g} × drones lost. Advantage d = J(arm) − J(default 20 s hold); negative = the arm is better.')
    print(f'Empirical-Bayes prior SD of true advantages across {len(est)} cell-arms: {math.sqrt(A2):.1f} J')

    def choose(c, rule, idx=None):
        best, bestv = 20, 0.0
        for a in ('ignore', 5):
            x = c['adv'][a] if idx is None else [c['adv'][a][i] for i in idx]
            m, se = ci(x)
            if rule == 'raw': v = m
            elif rule == 'shrunk': v = m * A2 / (A2 + se * se) if A2 + se * se > 0 else 0.0
            else: v = m if m + 1.96 * se < 0 else 0.0
            if v < bestv: best, bestv = a, v
        return best

    calib = []
    for (tau, op), c in sorted(cells.items()):
        print(f"\n== τ = {tau} s, {OPS[op]}: {c['ntrain']} training engagements, {len(c['events'])} overrides; {c['ntest']} test engagements")
        for a in ('ignore', 5):
            m, se = ci(c['adv'][a]); tm, tse = c['tdiff'][a]
            post = m * A2 / (A2 + se * se) if A2 + se * se else 0
            calib.append((m, tm, se, tse))
            print(f"   {str(a) + (' s' if a == 5 else ''):<7} training estimate {m:+6.1f} [{m - 1.96 * se:+6.1f}, {m + 1.96 * se:+6.1f}] (shrunk {post:+6.1f});   measured on test {tm:+6.1f} [{tm - 1.96 * tse:+6.1f}, {tm + 1.96 * tse:+6.1f}]")
        byo = defaultdict(list)
        for o, near, a in c['events']: byo[o].append(a)
        print('   value of trusting one override (ignored − held), by order: ' + '; '.join(f"{o} {st.mean(v):+.1f} (n={len(v)})" for o, v in sorted(byo.items(), key=lambda x: -len(x[1])) if len(v) >= 5))
        picks = {r: choose(c, r) for r in ('raw', 'shrunk', 'conservative')}
        best = min(ARMS, key=c['tj'].get)
        print('   test J by arm: ' + '  '.join(f"{a}: {c['tj'][a]:6.1f}" for a in ARMS) + f";  best: {best};  picks: " + ', '.join(f"{r} → {p}" for r, p in picks.items()))
        c['picks'] = picks; c['best'] = best
    # Calibration of the trust record: regress test effect on training estimate.
    xs = [m for m, *_ in calib]; ys = [t for _, t, *_ in calib]
    mx, my = st.mean(xs), st.mean(ys); sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else float('nan')
    print(f"\nCalibration: test effect vs training estimate over {len(xs)} cell-arms: slope {slope:.2f}, intercept {my - slope * mx:+.1f}, correlation {st.correlation(xs, ys):+.2f}")
    print('\nPolicies on the test engagements (mean J over operators):')
    for tau in taus:
        cs = [cells[(tau, op)] for op in OPS if (tau, op) in cells]
        if len(cs) < 3: continue
        f = lambda pick: st.mean(c['tj'][pick(c)] for c in cs)
        print(f"   τ = {tau}: raw {f(lambda c: c['picks']['raw']):6.1f}   shrunk {f(lambda c: c['picks']['shrunk']):6.1f}   conservative {f(lambda c: c['picks']['conservative']):6.1f}   "
              f"always 20 s {f(lambda c: 20):6.1f}   always 5 s {f(lambda c: 5):6.1f}   always ignore {f(lambda c: 'ignore'):6.1f}   hindsight {f(lambda c: c['best']):6.1f}")
    allc = list(cells.values())
    g = lambda pick: st.mean(c['tj'][pick(c)] for c in allc)
    print(f"   all: raw {g(lambda c: c['picks']['raw']):6.1f}   shrunk {g(lambda c: c['picks']['shrunk']):6.1f}   conservative {g(lambda c: c['picks']['conservative']):6.1f}   "
          f"always 20 s {g(lambda c: 20):6.1f}   always 5 s {g(lambda c: 5):6.1f}   always ignore {g(lambda c: 'ignore'):6.1f}   hindsight {g(lambda c: c['best']):6.1f}")
    # Learning curves: regret vs number of training engagements (300 resamples without replacement).
    rng = random.Random(11)
    print('\nLearning curve: mean regret on test (J above the hindsight-best arm), averaged over cells')
    for n in (20, 50, 100, 200, 400):
        out = {}
        for rule in ('raw', 'shrunk', 'conservative'):
            regs = []
            for c in allc:
                N = len(c['adv']['ignore'])
                if n > N: continue
                for _ in range(100 if n < N else 1):
                    idx = rng.sample(range(N), n)
                    regs.append(c['tj'][choose(c, rule, idx)] - c['tj'][c['best']])
            out[rule] = st.mean(regs) if regs else float('nan')
        print(f"   n = {n:>3}: " + '   '.join(f"{r} {v:+5.1f}" for r, v in out.items()))


if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
