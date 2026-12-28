"""Figures for blog-posts/white-paper.md and report.md (static PNG, light surface, reference palette).

Reads the Swarm Lab and game-run outputs in .smoke/ (git-ignored; regenerate them with the .smoke/sN/queue.sh
scripts) and writes blog-posts/images/fig-*.png.  Usage: python3 blog-posts/make_figures.py [--dpi N]
"""
import argparse, json, math, os, statistics as st
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repository root
OUT = os.path.join(REPO, 'blog-posts', 'images')
BLUE, ORANGE, AQUA = '#257de0', '#f47230', '#00b894'
INK, INK2, GRID, SURF = '#191919', '#666666', '#e6e6e6', '#ffffff'
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': INK, 'axes.labelcolor': INK2,
    'axes.edgecolor': '#bdbdbd', 'xtick.color': INK2, 'ytick.color': INK2, 'axes.facecolor': SURF,
    'figure.facecolor': SURF, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
    'grid.color': GRID, 'grid.linewidth': 0.8, 'axes.axisbelow': True, 'axes.titlesize': 11,
    'axes.titleweight': 'bold', 'axes.titlelocation': 'left', 'savefig.dpi': 200,
})


def rows(d, prefix):
    out = []
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            x = json.load(open(os.path.join(d, f)))
            if isinstance(x, list):
                out += x
    return out


J = lambda r: r['leaderDamage'] + 10 * r['dronesLost']


def ci(x):
    m = st.mean(x); h = 1.96 * st.stdev(x) / math.sqrt(len(x))
    return m, m - h, m + h


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), bbox_inches='tight', facecolor=SURF)
    plt.close(fig)
    print('wrote', name)


def zero(ax, vertical=False):
    (ax.axvline if vertical else ax.axhline)(0, color='#9e9e9e', lw=1, zorder=1)


# 1. Architecture
def architecture(name='fig-architecture.png'):
    """Draw the testbed's architecture diagram and save it as name."""
    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    ax.set_xlim(0, 100); ax.set_ylim(0, 62); ax.axis('off')

    def box(x, y, w, h, title, body, edge):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.4,rounding_size=1.2', fc='#f7f9fc', ec=edge, lw=1.6))
        ax.text(x + w / 2, y + h - 2.2, title, ha='center', va='top', fontsize=10.5, fontweight='bold', color=INK)
        ax.text(x + w / 2, y + h - 6.3, body, ha='center', va='top', fontsize=8.6, color=INK2, linespacing=1.45)

    box(2, 42, 29, 17, 'Cockpit game', 'human pilot in the loop\nG-load, greyout, G-LOC\nHUD, voice, gamepad input', BLUE)
    box(35.5, 42, 29, 17, 'Study mode', 'Williams Latin squares\nNASA-TLX + workload indices\nverified per-trial replays', BLUE)
    box(69, 42, 29, 17, 'Swarm Lab', 'headless, AI pilot proxy\nparameter sweeps, paired seeds\ncounterfactual re-runs', BLUE)
    box(2, 17, 96, 19, 'Deterministic simulation core (60 Hz fixed step)',
        '6-DOF flight model and flight computer  ·  pilot physiology  ·  weapons, flak, proportional navigation\n'
        'locust swarm (boids + terminal homing) and raiders  ·  drone wing: orders, screens, split screens, safety layer\n'
        'automation levels: manual, consent, veto, adaptive  ·  C2 network: range, latency, loss, mesh relay',
        ORANGE)
    box(2, 1, 96, 11, 'Provenance and quality assurance',
        'per-agent random streams  ·  state-hash replay verification  ·  simulation-version fingerprint on every result\n'
        'pre-registration  ·  CI: unit + gameplay tests, determinism checks, linting, full type checking, code scanning', AQUA)
    for x in (16.5, 50, 83.5):
        ax.annotate('', xy=(x, 36.6), xytext=(x, 41.4), arrowprops=dict(arrowstyle='<->', color='#9e9e9e', lw=1.4))
    ax.annotate('', xy=(50, 12.6), xytext=(50, 16.4), arrowprops=dict(arrowstyle='<->', color='#9e9e9e', lw=1.4))
    save(fig, name)


# 2. Tempo threshold (T1)
def tempo():
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    for tau, col, lab in ((0, BLUE, 'no re-tasking delay'), (2, ORANGE, 're-tasking delay τ = 2 s')):
        by = defaultdict(dict)
        for r in rows(os.path.join(REPO, '.smoke/ooda'), f't1_tau{tau}_'):
            by[r['seed']][r['dt']] = r
        seeds = [s for s, v in by.items() if None in v and v[None]['t0'] is not None and 0 in v]
        dts = sorted(k for k in by[seeds[0]] if k is not None)
        xs, ms, los, his = [], [], [], []
        for dt in dts:
            ss = [s for s in seeds if dt in by[s]]
            m, lo, hi = ci([J(by[s][dt]) - J(by[s][0]) for s in ss])
            xs.append(dt); ms.append(m); los.append(lo); his.append(hi)
        ax.fill_between(xs, los, his, color=col, alpha=0.13, lw=0)
        ax.plot(xs, ms, color=col, lw=2, marker='o', ms=5, label=lab)
    zero(ax)
    ax.axvspan(0, 1.5, color='#f2f2f2', zorder=0)
    ax.text(0.75, ax.get_ylim()[1] * 0.92 if ax.get_ylim()[1] > 0 else 5, 'slack before\nthe swarm arrives', ha='center', va='top', fontsize=8, color=INK2)
    ax.set_xlabel('Shift of the automation’s first screen order, Δt (s; negative = earlier)')
    ax.set_ylabel('ΔJ(10) vs no shift (higher = worse)')
    ax.set_title('Decision tempo has a threshold: delay costs, advance buys nothing')
    ax.set_xlim(-4.4, 4.4)
    ax.legend(frameon=False, loc='upper left', fontsize=8.8)
    fig.text(0.01, -0.09, 'Late-swarm engagement, seeds 20001–20200 (≈ 195 paired series per curve); bands: 95% intervals.', fontsize=7.8, color=INK2)
    save(fig, 'fig-tempo.png')


def forest(name, title, items, xlabel, note, highlight=None, figsize=(7.2, 3.6)):
    """items: [(label, mean, lo, hi)] top to bottom."""
    fig, ax = plt.subplots(figsize=figsize)
    n = len(items)
    for i, (lab, m, lo, hi) in enumerate(items):
        y = n - 1 - i
        col = ORANGE if highlight and highlight(lab, m) else BLUE
        ax.plot([lo, hi], [y, y], color=col, lw=2, solid_capstyle='round')
        ax.plot([m], [y], 'o', color=col, ms=7, mec=SURF, mew=1.5)
        ax.text(hi + 0.012 * (ax.get_xlim()[1] - ax.get_xlim()[0]) + 1.5, y, f'{m:+.1f}'.replace('-', '−'), va='center', fontsize=8.6, color=INK)
    ax.set_yticks(range(n)); ax.set_yticklabels([it[0] for it in items][::-1], fontsize=9, color=INK)
    ax.grid(axis='y', visible=False)
    zero(ax, vertical=True)
    ax.set_xlabel(xlabel); ax.set_title(title)
    fig.text(0.01, -0.09, note, fontsize=7.8, color=INK2)
    save(fig, name)


def criticality():
    R = rows(os.path.join(REPO, '.smoke/s4'), 's4d_')
    fact = {r['seed']: r for r in R if r['k'] == 0}
    by = defaultdict(list)
    for r in R:
        if r['k'] > 0 and r['seed'] in fact:
            by[(r['from'], r['to'])].append(J(r) - J(fact[r['seed']]))
    names = {('formUp', 'defend'): 'Form up → defend (new wave after a lull)', ('defend', 'screen'): 'Defend → screen',
             ('attack', 'screen'): 'Attack → screen', ('screen', 'attack'): 'Screen → attack (swarm over)',
             ('screen', 'defend'): 'Screen → defend', ('attack', 'defend'): 'Attack → defend',
             ('defend', 'attack'): 'Defend → attack (opening decision)'}
    items = []
    for k in names:
        if len(by.get(k, [])) >= 10:
            m, lo, hi = ci(by[k]); items.append((f'{names[k]}  (n {len(by[k])})', m, lo, hi))
    items.sort(key=lambda t: -t[1])
    forest('fig-criticality.png', 'Which decisions reward speed: ΔJ(10) when one decision is held 3 s', items,
           'ΔJ(10) vs the factual engagement (higher = costlier delay)',
           'Late-swarm engagement, seeds 27001–27200; each automation decision held back 3 s in its own re-run; 95% intervals.',
           highlight=lambda lab, m: m > 40, figsize=(7.6, 3.8))


def opening():
    R = rows(os.path.join(REPO, '.smoke/s5'), 's5a_b')
    C = defaultdict(dict)
    for r in R:
        C[r['sweep']][r['seed']] = r
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    xs, ms, los, his = [0], [0], [0], [0]
    for h in sorted(k for k in C if k):
        m, lo, hi = ci([J(C[h][s]) - J(C[0][s]) for s in C[h] if s in C[0]])
        xs.append(h); ms.append(m); los.append(lo); his.append(hi)
    ax.fill_between(xs, los, his, color=BLUE, alpha=0.13, lw=0)
    ax.plot(xs, ms, color=BLUE, lw=2, marker='o', ms=5)
    ax.text(8.15, ms[-1], 'dose–response\n(seeds 28001–28400)', fontsize=8.4, va='center', color=INK)
    S = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s6'), 's6a_b'):
        S[r['sweep']][r['seed']] = r
    m, lo, hi = ci([J(S[6][s]) - J(S[0][s]) for s in S[6] if s in S[0]])
    ax.errorbar([6.25], [m], yerr=[[m - lo], [hi - m]], fmt='D', color=ORANGE, ms=7, lw=2, capsize=0, mec=SURF)
    ax.text(6.45, m - 3, 'pre-registered\nconfirmation ' + f'{m:+.1f}'.replace('-', '−') + '\n(seeds 31001–31400)', fontsize=8.4, color=INK, va='top')
    zero(ax)
    ax.set_xlim(-0.3, 10.2)
    ax.set_xlabel('Hold on the automation’s opening attack order, h (s)')
    ax.set_ylabel('ΔJ(10) vs no hold (lower = better)')
    ax.set_title('Holding the opening attack: gains grow with the hold, confirmed at 6 s')
    fig.text(0.01, -0.09, 'Late-swarm engagement (8 drones, 4 raiders, 32 locusts 25 s in); bands and bars: 95% intervals.', fontsize=7.8, color=INK2)
    save(fig, 'fig-opening-hold.png')


def transfer():
    items = []
    S6 = os.path.join(REPO, '.smoke/s6')
    for prefix, lab in (('s6a_b', 'Swarm Lab: late swarm'), ('s6a_g1_m1_', 'Swarm Lab: raiders only'), ('s6a_g2_m1_', 'Swarm Lab: swarm from the start')):
        C = defaultdict(dict)
        for r in rows(S6, prefix):
            C[r['sweep']][r['seed']] = r
        d = [J(C[6][s]) - J(C[0][s]) for s in C[6] if s in C[0]]
        m, lo, hi = ci(d) if any(d) else (0, 0, 0)
        items.append((lab + ' (6 s, default)', m, lo, hi))
    A = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s7'), 's7a_game_'):
        A[(r['h'], r['mode'])][r['seed']] = r
    none, m1, m2 = A[(0, 0)], A[(6, 1)], A[(6, 2)]
    d1 = [J(m1[s]) - J(none[s]) for s in m1]
    items.append(('Game waves: 6 s, default (never acts)', 0.0, 0.0, 0.0) if not any(d1) else ('Game waves: default', *ci(d1)))
    items.append(('Game waves: 6 s on every wave (mode 2)', *ci([J(m2[s]) - J(none[s]) for s in m2])))
    forest('fig-hold-transfer.png', 'The opening hold helps when the first decision is an attack, not in the game’s waves', items,
           'ΔJ(10) vs no hold (lower = better)',
           'Swarm Lab seeds 31001–31600; game runs (AI pilot, to wave 3 or 300 s) seeds 34001–34400; 95% intervals.',
           highlight=lambda lab, m: m > 0)


def adversary():
    items = [('Re-route through the weakest disk', -20.0, -25.4, -14.5),
             ('Re-route through the gap between disks', -18.4, -25.5, -11.3),
             ('Retarget from the pilot to the drones', -4.8, -10.6, 0.9)]
    S = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s7'), 's7b_'):
        S[r['sweep']][r['seed']] = r
    items.append(('Split half a group before the wing sees it', *ci([J(S[0][s]) - J(S[-1][s]) for s in S[0] if s in S[-1]])))
    forest('fig-adversary.png', 'An adversary that orients: re-planning mid-course helps the defender', items,
           'ΔJ(10) for the defending wing vs no adaptation (negative = the adaptation backfires)',
           'Three-direction attack, 12 drones, 48 locusts; pooled over decision delays; 95% intervals.',
           highlight=lambda lab, m: m > 0)


def early_split():
    pts = [('No split: last group (16)', 19.36, 17.55, 16, BLUE), ('Split: first group (16)', 8.07, 12.26, 16, '#9e9e9e'),
           ('Split: second group (16)', 18.12, 21.09, 16, '#9e9e9e'), ('Split: half that stayed (8)', 18.56, 9.28, 8, BLUE),
           ('Split: half that re-routed (8)', 32.08, 13.61, 8, ORANGE)]
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    for lab, x, y, n, col in pts:
        ax.scatter([x], [y], s=n * 9, color=col, edgecolor=SURF, linewidth=1.5, zorder=3)
        ax.annotate(lab, (x, y), xytext=(8, 6), textcoords='offset points', fontsize=8.4, color=INK)
    ax.set_xlim(4, 40); ax.set_ylim(5, 25)
    ax.set_xlabel('Arrival of the group’s first locust (s after start)')
    ax.set_ylabel('Pilot damage from the group (points)')
    ax.set_title('The early split hurts by timing: the re-routed half arrives last and uncovered')
    fig.text(0.01, -0.09, 'Means over 320 fights (seeds 30001–30160, 32001–32160); marker area ∝ locusts in the group.', fontsize=7.8, color=INK2)
    save(fig, 'fig-early-split.png')


def flak():
    data = [('Defend', 70, 0), ('Adaptive (screen vs swarms)', 45, 5), ('Screen', 5, 0)]
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for i, (lab, a, b) in enumerate(data):
        y = len(data) - 1 - i
        ax.plot([b, a], [y, y], color='#c8c8c8', lw=2, zorder=1)
        ax.scatter([a], [y], s=60, color=ORANGE, zorder=3, edgecolor=SURF, linewidth=1.5)
        ax.scatter([b], [y], s=60, color=BLUE, zorder=3, edgecolor=SURF, linewidth=1.5)
        ax.text(a + 2, y, f'{a}% lasers only', va='center', fontsize=8.4)
        if b != a:
            ax.text(b - 2, y, f'{b}% with flak', va='center', ha='right', fontsize=8.4)
    ax.set_yticks(range(len(data))); ax.set_yticklabels([d[0] for d in data][::-1], color=INK)
    ax.grid(axis='y', visible=False)
    ax.set_xlim(-22, 100); ax.set_xticks([0, 20, 40, 60, 80, 100]); ax.set_xlabel('Pilot lost (% of engagements)')
    ax.set_title('Weapon–threat match: drone flak against a locust swarm')
    fig.text(0.01, -0.09, '12 drones vs 2 raiders and 32 locusts, 20 paired seeds per order.', fontsize=7.8, color=INK2)
    save(fig, 'fig-flak.png')


def merge():
    A = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s8'), 's8a_game_'):
        A[r['h']][r['seed']] = r
    ref = A[6]
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    T = list(range(0, 20))
    for h, col, lab in ((0, BLUE, 'no hold'), (2, ORANGE, '2 s hold'), (6, AQUA, '6 s hold')):
        frac = []
        for k in T:
            n = hit = 0
            for s, r in A[h].items():
                i = int(ref[s]['holdLog'][0]['t0']) + k
                S = r['samples']
                if i + 1 < len(S):
                    n += 1; hit += S[i + 1][0] > S[i][0]
            frac.append(100 * hit / n)
        ax.plot(T, frac, color=col, lw=2)
    ax.text(7.35, 18.5, '6 s hold', color=INK, fontsize=8.6)
    ax.text(6.75, 9, '2 s hold', color=INK, fontsize=8.6, ha='right')
    ax.text(6.2, 4.8, 'no hold', color=INK, fontsize=8.6)
    ax.axvspan(5, 9, color='#9e9e9e', alpha=0.12, lw=0)
    ax.text(9.3, 30, '← raiders reach the pilot\n   (nearest 0.55 → 0.17 km)', ha='left', va='center', fontsize=8.2, color=INK2)
    ax.set_xlim(0, 19)
    ax.set_xlabel('Seconds after the automation first recommends attacking wave 1')
    ax.set_ylabel('Runs with pilot damage in that second (%)')
    ax.set_title('A per-wave hold puts the drones behind the merge')
    fig.text(0.01, -0.09, 'Game waves flown by the AI pilot, 400 seeds per arm (34001–34400); the raiders’ approach is the same in every arm.', fontsize=7.8, color=INK2)
    save(fig, 'fig-merge.png')


def dead_time():
    C = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s8'), 's8c_'):
        C[r['sweep']][r['seed']] = r
    xs, ms, los, his = [0], [0], [0], [0]
    for v in sorted(k for k in C if k):
        m, lo, hi = ci([J(C[v][s]) - J(C[0][s]) for s in C[v] if s in C[0]])
        xs.append(2 * v); ms.append(m); los.append(lo); his.append(hi)
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    ax.fill_between(xs, los, his, color=BLUE, alpha=0.13, lw=0)
    ax.plot(xs, ms, color=BLUE, lw=2, marker='o', ms=5)
    ax.text(560, -80, 'trigger raised at every order\n(dead-time compensation)', fontsize=8.4, va='bottom', ha='center', color=INK)
    T = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s7'), 's7c_trig_'):
        T[r['sweep']][r['seed']] = r
    N = defaultdict(dict)
    for r in rows(os.path.join(REPO, '.smoke/s7'), 's7c_fwd_'):
        N[r['sweep']][r['seed']] = r
    m, lo, hi = ci([J(T[700][s]) - J(N[0][s]) for s in T[700] if s in N[0]])
    ax.errorbar([700], [m], yerr=[[m - lo], [hi - m]], fmt='D', color=ORANGE, ms=7, lw=2, capsize=0, mec=SURF)
    ax.text(690, m - 6, 'raised only while defending:\nthe wing chatters (earlier seed set)', fontsize=8.4, color=INK, va='top', ha='right')
    zero(ax)
    ax.set_xlim(-20, 760); ax.set_ylim(-110, 12)
    ax.set_xlabel('Screen trigger moved out by (m): v·τ with τ = 2 s and v = 0, 115, 230, 350 m/s')
    ax.set_ylabel('ΔJ(10) vs no compensation (lower = better)')
    ax.set_title('A late wing: an earlier screen trigger halves the cost, if it is consistent')
    fig.text(0.01, -0.09, 'Swarm only, degraded comms, 2 s re-tasking delay; seeds 37001–37400 (400 paired); 95% intervals.', fontsize=7.8, color=INK2)
    save(fig, 'fig-dead-time.png')


def hold_posture():
    S9 = os.path.join(REPO, '.smoke/s9')
    items = []
    for R, K, lab in ((3, '0.37', 'Lab: 3 raiders, skill 0.37 (as game wave 1)'), (3, '0.6', 'Lab: 3 raiders, skill 0.6'),
                      (6, '0.37', 'Lab: 6 raiders, skill 0.37'), (6, '0.6', 'Lab: 6 raiders, skill 0.6')):
        C = defaultdict(dict)
        for r in rows(S9, f's9a_bridge_r{R}_k{K}_'):
            C[r['sweep']][r['seed']] = r
        items.append((lab, *ci([J(C[6][s]) - J(C[0][s]) for s in C[6] if s in C[0]])))
    G = defaultdict(dict)
    for r in rows(S9, 's9e_game_'):
        G[(r['h'], r['mode'])][r['seed']] = r
    none = G[(0, 0)]
    items.append(('Game: per-wave hold, wing in formation', *ci([J(G[(6, 2)][s]) - J(none[s]) for s in G[(6, 2)]])))
    items.append(('Game: per-wave hold, wing escorting', *ci([J(G[(6, 4)][s]) - J(none[s]) for s in G[(6, 4)]])))
    items.append(('Game: hold only with a raider within 1 km', 0.0, 0.0, 0.0))
    forest('fig-hold-posture.png', 'The hold helps in the lab at any raider strength; in the game the wing’s posture matters', items,
           'ΔJ(10) of a 6 s hold vs no hold (lower = better)',
           'Lab: raiders only, 8 drones, 200 seeds per cell (39001–39200). Game: AI pilot to wave 3, 400 seeds (43001–43400; range-keyed 42001–42400). 95% intervals.',
           highlight=lambda lab, m: m > 0, figsize=(7.8, 3.9))


def chatter():
    S9 = os.path.join(REPO, '.smoke/s9')

    def chat(rs):
        n = 0
        for r in rs:
            d = r.get('decisions') or []
            ff = sum(1 for x, y in zip(d, d[1:]) if y['from'] == x['to'] and y['to'] == x['from'] and y['t'] - x['t'] <= 5)
            n += ff >= 3
        return 100 * n / len(rs)
    data = []
    for k, lab in (('stag', 'Three directions, staggered'), ('axes', 'Three directions, simultaneous'), ('swarm', 'Swarm only'), ('late', 'Late swarm with raiders')):
        C = defaultdict(list)
        for r in rows(S9, f's9f_{k}_'):
            C[r['sweep']].append(r)
        data.append((lab, chat(C[0]), chat(C[300])))
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for i, (lab, a, b) in enumerate(data):
        y = len(data) - 1 - i
        ax.plot([b, a], [y, y], color='#c8c8c8', lw=2, zorder=1)
        ax.scatter([a], [y], s=60, color=ORANGE, zorder=3, edgecolor=SURF, linewidth=1.5)
        ax.scatter([b], [y], s=60, color=BLUE, zorder=3, edgecolor=SURF, linewidth=1.5)
        ax.text(a + 0.25, y, f'{a:.1f}% no hysteresis', va='center', fontsize=8.4)
        ax.text(b - 0.25, y, f'{b:.0f}% with', va='center', ha='right', fontsize=8.4)
    ax.set_yticks(range(len(data))); ax.set_yticklabels([d[0] for d in data][::-1], color=INK)
    ax.grid(axis='y', visible=False)
    ax.set_xlim(-3, 12); ax.set_xticks([0, 2, 4, 6, 8, 10]); ax.set_xlabel('Fights that chatter (≥ 3 order reversals within 5 s), %')
    ax.set_title('Hysteresis on the swarm trigger removes the chatter')
    fig.text(0.01, -0.12, '200 paired fights per scenario (seeds 44001–44200); hysteresis: keep screening while any locust is within the trigger + 300 m.', fontsize=7.8, color=INK2)
    save(fig, 'fig-chatter.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Draw the figures of the white paper and report.')
    parser.add_argument('--dpi', type=int, default=200, help='resolution of the PNG files (default %(default)s)')
    plt.rcParams['savefig.dpi'] = parser.parse_args().dpi
    architecture(); tempo(); criticality(); opening(); transfer(); adversary(); early_split(); flak(); merge(); dead_time(); hold_posture(); chatter()
