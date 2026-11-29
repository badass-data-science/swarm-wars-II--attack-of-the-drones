#!/usr/bin/env python3
"""Analyze Swarm Wars II study bundles (starfighter-study-*.json; the file prefix predates the rename).

Standard library only. Produces:
  * trials.csv              one row per participant x trial (tidy/long format)
  * participant_means.csv   one row per participant x condition
and prints per-condition descriptive statistics with 95% CIs, plus
within-subject main effects of the 2x2 factors (autonomy, comms) computed on
participant-level differences (paired t).

Usage:  python3 analysis/analyze_study.py path/to/bundles/*.json [-o outdir]
Replays inside the bundles can be re-simulated in the browser (Load replay file)
to derive new metrics; this script uses the stored per-trial results.
"""

import argparse, csv, json, math, os, statistics as st
from collections import defaultdict

T975 = [
    None,
    12.71,
    4.303,
    3.182,
    2.776,
    2.571,
    2.447,
    2.365,
    2.306,
    2.262,
    2.228,
    2.201,
    2.179,
    2.160,
    2.145,
    2.131,
    2.120,
    2.110,
    2.101,
    2.093,
    2.086,
    2.080,
    2.074,
    2.069,
    2.064,
    2.060,
    2.056,
    2.052,
    2.048,
    2.045,
    2.042,
]


def tcrit(df):
    """Two-sided 95% Student t critical value for df degrees of freedom (1.96 beyond the table)."""
    return float('nan') if df <= 0 else (T975[df] if df < len(T975) else 1.96)


def ci(xs):
    """Mean, 95% t interval and n of the finite values in xs: returns (mean, low, high, n); the interval is NaN for n < 2."""
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    n = len(xs)
    if n == 0:
        return (float('nan'),) * 3 + (0,)
    m = st.fmean(xs)
    if n == 1:
        return m, float('nan'), float('nan'), 1
    h = tcrit(n - 1) * st.stdev(xs) / math.sqrt(n)
    return m, m - h, m + h, n


METRICS = [
    'survived',
    'time',
    'kills',
    'droneKills',
    'damageTaken',
    'hullEnd',
    'accuracy',
    'glocs',
    'commands',
    'commandsPerMin',
    'autoDecisions',
    'dronesLost',
    'wingNearMisses',
    'wingContacts',
]
TLX = ['mental', 'physical', 'temporal', 'performance', 'effort', 'frustration', 'raw']


def load(paths):
    """Read study bundles and flatten them to one row per (participant, trial) with condition, factors, outcome, workload (NASA-TLX) and drone-value fields; non-bundles are skipped with a message."""
    rows = []
    for p in paths:
        with open(p) as f:
            b = json.load(f)
        if b.get('kind') != 'starfighter-study':
            print(f'skip {p}: not a study bundle')
            continue
        for t in b['trials']:
            r = {
                'participant': b['participant'],
                'protocol': b['protocol']['name'],
                'position': t['index'] + 1,
                'condition': t['condition']['id'],
                'autonomy': t['condition']['autonomy'],
                'comms': t['condition']['comms'],
                'seed': t['seed'],
                'simVersion': b.get('simVersion', 'unversioned'),
            }
            for m in METRICS:
                v = t['result'].get(m)
                r[m] = (1 if v else 0) if m == 'survived' else v
            for k in TLX:
                r[f'tlx_{k}'] = (t.get('tlx') or {}).get(k)
            ctl = t['result'].get('control') or {}
            for k in ['activity', 'pitchRms', 'rollRms', 'pitchRevPerMin', 'rollRevPerMin']:
                r[f'ctl_{k}'] = ctl.get(k)
            r['droneValue'] = t.get(
                'droneValue'
            )  # stated λ: pilot damage points one drone is worth (None = not answered)
            r['comment'] = t.get('comment', '')
            rows.append(r)
    return rows


def main():
    """Command line: summarize study bundles. Prints per-condition means with 95% CIs, the within-subject
    main effects of each factor and paired differences against the baseline condition, and writes trials.csv
    and participant_means.csv to --outdir."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bundles', nargs='+')
    ap.add_argument('-o', '--outdir', default='.')
    a = ap.parse_args()
    rows = load(a.bundles)
    if not rows:
        print('no data')
        return
    versions = sorted({r['simVersion'] for r in rows})
    print('simulation version(s):', ', '.join(versions))
    if len(versions) > 1:
        print(
            'WARNING: bundles come from different simulation versions; the same seed may not have produced the same scenario.'
        )
    os.makedirs(a.outdir, exist_ok=True)
    cols = list(rows[0].keys())
    with open(os.path.join(a.outdir, 'trials.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    outcomes = (
        METRICS
        + ['droneValue']
        + [f'tlx_{k}' for k in TLX]
        + [f'ctl_{k}' for k in ['activity', 'pitchRms', 'rollRms', 'pitchRevPerMin', 'rollRevPerMin']]
    )
    # participant x condition means (each cell normally has one trial)
    pc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for m in outcomes:
            if r[m] is not None:
                pc[(r['participant'], r['condition'])][m].append(r[m])
    pm = []
    for (p, c), d in sorted(pc.items()):
        row = {'participant': p, 'condition': c}
        row.update({m: st.fmean(v) for m, v in d.items()})
        pm.append(row)
    with open(os.path.join(a.outdir, 'participant_means.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['participant', 'condition'] + outcomes)
        w.writeheader()
        w.writerows(pm)

    parts = sorted({r['participant'] for r in rows})
    conds = sorted({r['condition'] for r in rows})
    print(f'{len(parts)} participants, {len(rows)} trials, conditions: {", ".join(conds)}\n')
    show = [
        'survived',
        'kills',
        'damageTaken',
        'commandsPerMin',
        'ctl_pitchRevPerMin',
        'tlx_raw',
        'droneValue',
    ]
    print(f'{"condition":<10}' + ''.join(f'{m:>26}' for m in show))
    for c in conds:
        line = f'{c:<10}'
        for m in show:
            mean, lo, hi, n = ci([r[m] for r in pm if r['condition'] == c and m in r])
            line += f'{mean:>10.2f} [{lo:>6.2f},{hi:>6.2f}]'
        print(line)

    # Within-subject main effects for a 2x2 autonomy x comms design.
    by = {(r['participant'], r['condition']): r for r in pm}
    cond_meta = {r['condition']: (r['autonomy'], r['comms']) for r in rows}

    def effect(metric, factor_index, a_level, b_level):
        """Within-subject effect of one factor on `metric`: for each participant, mean(metric at a_level) − mean(metric at b_level) over the other factors; returns ci() of those differences."""
        diffs = []
        for p in parts:
            A = [
                by[(p, c)][metric]
                for c, meta in cond_meta.items()
                if meta[factor_index] == a_level and (p, c) in by and metric in by[(p, c)]
            ]
            B = [
                by[(p, c)][metric]
                for c, meta in cond_meta.items()
                if meta[factor_index] == b_level and (p, c) in by and metric in by[(p, c)]
            ]
            if A and B:
                diffs.append(st.fmean(B) - st.fmean(A))
        return ci(diffs)

    if len(parts) >= 2 and set(m[0] for m in cond_meta.values()) <= {'manual', 'adaptive'}:
        print('\nWithin-subject main effects (B − A, participant-level paired; 95% t-CI):')
        for metric in show:
            for fi, (a_lv, b_lv, name) in enumerate(
                [('manual', 'adaptive', 'autonomy'), ('ideal', 'contested', 'comms')]
            ):
                m, lo, hi, n = effect(metric, fi, a_lv, b_lv)
                flag = ' *' if not math.isnan(lo) and (lo > 0 or hi < 0) else ''
                print(
                    f'  {metric:<16} {name:<9} {b_lv:>9} − {a_lv:<8} {m:+8.2f} [{lo:+.2f}, {hi:+.2f}] n={n}{flag}'
                )
    if len(parts) >= 2:
        base = sorted(conds)[0]
        print(f'\nPaired differences vs {base} (participant-level, 95% t-CI):')
        for c in conds:
            if c == base:
                continue
            for metric in show:
                d = [
                    by[(p, c)][metric] - by[(p, base)][metric]
                    for p in parts
                    if (p, c) in by and (p, base) in by and metric in by[(p, c)] and metric in by[(p, base)]
                ]
                m, lo, hi, n = ci(d)
                flag = ' *' if not math.isnan(lo) and (lo > 0 or hi < 0) else ''
                print(f'  {c:<6} {metric:<16} {m:+8.2f} [{lo:+.2f}, {hi:+.2f}] n={n}{flag}')
    print(f'\nWrote {os.path.join(a.outdir, "trials.csv")} and participant_means.csv')


if __name__ == '__main__':
    main()
