#!/usr/bin/env python3
"""EXP-0008 — diagnostics POST-HOC (non préenregistrés) et figure.

Ces diagnostics ne modifient ni les seuils ni le verdict préenregistrés.
Ils vérifient : (1) que la cible humanBias est centrée par participant et par durée ;
(2) la corrélation marginale entre le biais des modèles cérébraux des auteurs et humanBias ;
(3) la part de variance de humanBias située entre cellules (participant × durée) ;
(4) un calcul post-hoc de ΔR² avec centrage par cellule (participant × durée), en CV participants.
"""
import csv, json, os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, '..', 'results')
sys.path.insert(0, HERE)
import run_exp0008 as R

data_dir = sys.argv[1]
master = list(csv.DictReader(open(os.path.join(data_dir, 'master_dataset.csv'))))
f = lambda c: np.array([float(r[c]) for r in master])
y = f('humanBias'); d = f('veridicalDuration'); subj = np.array([r['subj'] for r in master])
out = {}
out['humanBias_mean_by_duration'] = {str(int(dd)): float(y[d == dd].mean()) for dd in sorted(set(d))}
out['humanBias_mean_by_subject_max_abs'] = float(max(abs(y[subj == s].mean()) for s in set(subj)))
for c in ['vis_bias_ED', 'vis_bias_SD', 'aud_bias_ED', 'som_bias_ED', 'vis_salientEvents_1_ED']:
    out[f'corr_{c}_humanBias'] = float(np.corrcoef(f(c), y)[0, 1])

# part de variance entre cellules (participant × durée)
cells = np.array([f'{s}_{dd}' for s, dd in zip(subj, d)])
cm = np.array([y[cells == c].mean() for c in cells])
out['share_variance_between_subject_x_duration_cells'] = float(1 - ((y - cm) ** 2).sum() / ((y - y.mean()) ** 2).sum())

# post-hoc : centrage par cellule
trials = R.load_trials(data_dir, 'euclideanDistance')
yb = np.array([t['bias'] for t in trials])
cell_t = np.array([f"{t['subj']}_{t['duration']}" for t in trials])
assert np.allclose(yb, y)
yc = yb - np.array([yb[cell_t == c].mean() for c in cell_t])
for t, v in zip(trials, yc):
    t['bias'] = float(v)
res = R.run_cv(trials, 'subj', R.SEED_CV_SUBJ, 6, controls=False)
ev = R.evaluate(res, trials, 'posthoc_cell_centered_ED_pca6_cv_participants')
out['posthoc_cell_centered'] = dict(r2=ev['r2'], deltas=ev['deltas'])
json.dump(out, open(os.path.join(RES, 'posthoc_diagnostics.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))

# figure
m = json.load(open(os.path.join(RES, 'metrics.json')))
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, cv, title in zip(axes, ('cv_participants', 'cv_stimuli'), ('CV participants (5 plis × 10)', 'CV stimuli / movieID (5 plis × 10)')):
    labels, vals, los, his = [], [], [], []
    for key in ['ED_pca6', 'ED_pca4', 'ED_pca8', 'SD_pca6']:
        for mdl in ['M_area', 'M_third', 'M_both']:
            dd = m[key][cv]['deltas'][mdl]
            labels.append(f'{key}\n{mdl}'); vals.append(dd['delta']); los.append(dd['delta'] - dd['ci_low']); his.append(dd['ci_high'] - dd['delta'])
    xs = np.arange(len(vals))
    ax.errorbar(xs, vals, yerr=[los, his], fmt='o', capsize=3, color='#1f4e79')
    ax.axhline(0, color='k', lw=0.8)
    ax.axhline(0.010, color='r', ls='--', lw=1, label='seuil de succès ΔR² = 0,010')
    ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=6, rotation=90)
    ax.set_title(title, fontsize=10)
axes[0].set_ylabel('ΔR² hors échantillon contre B0 (IC bootstrap 95 %)')
axes[0].legend(fontsize=8)
fig.suptitle('EXP-0008 — apport des signatures d\'ordre 2/3 au-delà de la somme et de la densité (OSF 2zqfu)', fontsize=10)
fig.tight_layout()
fig.savefig(os.path.join(RES, 'delta_r2_forest.png'), dpi=140)
