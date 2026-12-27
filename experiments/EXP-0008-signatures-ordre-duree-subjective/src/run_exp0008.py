#!/usr/bin/env python3
"""EXP-0008 — Signatures non commutatives d'ordre 2/3 vs somme commutative
pour les biais de durée subjective (OSF 2zqfu, Sherman et al.).

Analyse secondaire de données publiques : trajectoires BOLD résumées par
9 régions d'intérêt (Extracted salient events.zip) + master_dataset.csv.
Protocole préenregistré : README.md, section 6 (commit antérieur à l'exécution).

Usage :
  python src/run_exp0008.py --data-dir <dossier contenant 'Extracted salient events/' et master_dataset.csv>
"""
import argparse, csv, glob, json, os, platform, sys, time
import numpy as np
import scipy
import scipy.io as sio
import sklearn
from sklearn.decomposition import PCA

ROIS = ['rV1', 'rLOC', 'rVO', 'rBA41', 'rBA42', 'rBA22', 'rBA3', 'rBA1', 'rBA2']
SEED_CV_SUBJ = 20261227
SEED_CV_STIM = 20261228
SEED_BOOT = 20261229
SEED_C1 = 20261230
SEED_C2 = 20261231
N_REP = 10
N_FOLDS = 5
N_BOOT = 2000
N_CTRL = 20


# ---------------------------------------------------------------- données
def load_trials(data_dir, field):
    master = list(csv.DictReader(open(os.path.join(data_dir, 'master_dataset.csv'))))
    trials = []
    for s in sorted(glob.glob(os.path.join(data_dir, 'Extracted salient events', 'subj_*'))):
        raw = os.path.basename(s)[5:]
        rows = [r for r in master if r['rawSubjID'] == raw]
        mats = {roi: sio.loadmat(os.path.join(s, roi + '.mat'))['subjData'] for roi in ROIS}
        m = mats['rV1']
        k = 0
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                c = m[i, j]
                if c is None or c.size == 0:
                    continue
                r = rows[k]
                k += 1
                dur = float(np.asarray(c['duration'].ravel()[0]).ravel()[0])
                rep = float(np.asarray(c['report'].ravel()[0]).ravel()[0])
                assert abs(dur - float(r['veridicalDuration'])) < 1e-6 and abs(rep - float(r['humanReport'])) < 1e-6
                X = np.stack([np.asarray(mats[roi][i, j][field].ravel()[0], dtype=float).ravel() for roi in ROIS], axis=1)
                trials.append(dict(subj=raw, run=i, X=X, duration=dur, bias=float(r['humanBias']),
                                   movie=r['movieID'], salient=[float(r[f'vis_salientEvents_{l}_ED']) for l in (1, 2, 3)]))
        assert k == len(rows), (raw, k, len(rows))
    # z-score par participant, run et région sur la série concaténée du run
    groups = {}
    for idx, t in enumerate(trials):
        groups.setdefault((t['subj'], t['run']), []).append(idx)
    for g, ids in groups.items():
        cat = np.concatenate([trials[q]['X'] for q in ids], axis=0)
        mu, sd = cat.mean(0), cat.std(0, ddof=1)
        sd[sd == 0] = 1.0
        for q in ids:
            trials[q]['X'] = (trials[q]['X'] - mu) / sd
    return trials


# ---------------------------------------------------------------- signatures
def sig_descriptors(Z):
    """Z : (T, d). Signature tronquée à l'ordre 3 par produit de Chen des segments linéaires.
    Retourne norme de Frobenius de l'aire de Lévy, partie signée, norme ordre 3, somme des pas."""
    dxs = np.diff(Z, axis=0)
    d = Z.shape[1]
    S1 = np.zeros(d); S2 = np.zeros((d, d)); S3 = np.zeros((d, d, d))
    for dx in dxs:
        e2 = np.outer(dx, dx) / 2.0
        e3 = np.einsum('i,j,k->ijk', dx, dx, dx) / 6.0
        S3 = S3 + np.einsum('ij,k->ijk', S2, dx) + np.einsum('i,jk->ijk', S1, e2) + e3
        S2 = S2 + np.outer(S1, dx) + e2
        S1 = S1 + dx
    A = 0.5 * (S2 - S2.T)
    area_norm = float(np.sqrt((A ** 2).sum()))
    area_signed = float(np.triu(A, 1).sum())
    third = float(np.sqrt((S3 ** 2).sum()))
    s = float(np.linalg.norm(dxs, axis=1).sum())
    return area_norm, area_signed, third, s


def sig_reference(Z, level=3):
    """Référence lente : produit de Chen des exponentielles tensorielles des segments."""
    d = Z.shape[1]
    dxs = np.diff(Z, axis=0)
    S1 = np.zeros(d); S2 = np.zeros((d, d)); S3 = np.zeros((d, d, d))
    for dx in dxs:
        e1 = dx; e2 = np.outer(dx, dx) / 2; e3 = np.einsum('i,j,k->ijk', dx, dx, dx) / 6
        nS1 = S1 + e1
        nS2 = S2 + np.outer(S1, e1) + e2
        nS3 = S3 + np.einsum('ij,k->ijk', S2, e1) + np.einsum('i,jk->ijk', S1, e2) + e3
        S1, S2, S3 = nS1, nS2, nS3
    return S1, S2, S3


def self_test():
    sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]], dtype=float)
    an, asg, th, s = sig_descriptors(sq)
    S1, S2, S3 = sig_reference(sq)
    A = 0.5 * (S2 - S2.T)
    assert abs(abs(A[0, 1]) - 1.0) < 1e-12, A
    assert abs(an - np.sqrt((A ** 2).sum())) < 1e-12
    rng = np.random.default_rng(0)
    maxerr = 0
    for _ in range(20):
        Z = np.cumsum(rng.normal(size=(12, 4)), axis=0)
        an, asg, th, s = sig_descriptors(Z)
        S1, S2, S3 = sig_reference(Z)
        A = 0.5 * (S2 - S2.T)
        maxerr = max(maxerr, abs(an - np.sqrt((A ** 2).sum())), abs(asg - np.triu(A, 1).sum()),
                     abs(th - np.sqrt((S3 ** 2).sum())))
        # invariance de sum par permutation des incréments
        dx = np.diff(Z, axis=0)
        Zp = np.vstack([Z[0], Z[0] + np.cumsum(dx[rng.permutation(len(dx))], axis=0)])
        assert abs(sig_descriptors(Zp)[3] - s) < 1e-10
    assert maxerr < 1e-9, maxerr
    return dict(square_area_signed=float(sig_descriptors(sq)[1]), max_abs_err_vs_chen=float(maxerr))


# ---------------------------------------------------------------- pipeline
def fit_projection(trials, train_idx, n_comp):
    Xtr = np.concatenate([trials[q]['X'] for q in train_idx], axis=0)
    mu, sd = Xtr.mean(0), Xtr.std(0)
    sd[sd == 0] = 1
    p = PCA(n_components=n_comp, svd_solver='full')
    p.fit((Xtr - mu) / sd)
    comp = p.components_.copy()
    for c in comp:
        if c[np.argmax(np.abs(c))] < 0:
            c *= -1
    def proj(X):
        return ((X - mu) / sd - p.mean_) @ comp.T
    return proj


def path_features(Z, q75):
    an, asg, th, s = sig_descriptors(Z)
    steps = np.linalg.norm(np.diff(Z, axis=0), axis=1)
    sum_big = float(np.maximum(steps - q75, 0).sum())
    dens = float((steps > q75).mean())
    return dict(sum=s, sum_big=sum_big, dens=dens, area_norm=an, area_signed=asg, third=th, T=float(len(Z)))


def q75_train(trials, train_idx, proj):
    steps = np.concatenate([np.linalg.norm(np.diff(proj(trials[q]['X']), axis=0), axis=1) for q in train_idx])
    return float(np.quantile(steps, 0.75))


def transform_paths(paths, rng, mode):
    out = []
    for Z in paths:
        dx = np.diff(Z, axis=0)
        if mode == 'c1':
            dxp = dx[rng.permutation(len(dx))]
            out.append(np.vstack([Z[0], Z[0] + np.cumsum(dxp, axis=0)]))
        elif mode == 'c2':
            Zc = np.empty_like(Z)
            T = len(Z)
            for c in range(Z.shape[1]):
                sh = int(rng.integers(1, T))
                Zc[:, c] = np.roll(Z[:, c], sh)
            out.append(Zc)
    return out


MODELS = {
    'B0': ['duration', 'sum', 'dens'],
    'B0+': ['duration', 'sum', 'dens', 'sum_big'],
    'M_area': ['duration', 'sum', 'dens', 'area_norm', 'area_signed'],
    'M_third': ['duration', 'sum', 'dens', 'third'],
    'M_both': ['duration', 'sum', 'dens', 'area_norm', 'area_signed', 'third'],
    'M_both+': ['duration', 'sum', 'dens', 'sum_big', 'area_norm', 'area_signed', 'third'],
}
REF = {'M_area': 'B0', 'M_third': 'B0', 'M_both': 'B0', 'M_both+': 'B0+'}


def lin_fit_predict(F_tr, y_tr, F_te):
    mu, sd = F_tr.mean(0), F_tr.std(0)
    sd[sd == 0] = 1
    A = np.column_stack([np.ones(len(F_tr)), (F_tr - mu) / sd])
    B = np.column_stack([np.ones(len(F_te)), (F_te - mu) / sd])
    beta, *_ = np.linalg.lstsq(A, y_tr, rcond=None)
    return B @ beta


def make_folds(groups, n_folds, rng):
    u = np.array(sorted(set(groups)))
    u = u[rng.permutation(len(u))]
    parts = np.array_split(u, n_folds)
    folds = []
    g = np.array(groups)
    for p in parts:
        te = np.where(np.isin(g, p))[0]
        tr = np.where(~np.isin(g, p))[0]
        folds.append((tr, te))
    return folds


def run_cv(trials, group_key, seed, n_comp, controls=False):
    n = len(trials)
    groups = [t[group_key] for t in trials]
    y = np.array([t['bias'] for t in trials])
    preds = {m: np.zeros(n) for m in MODELS}
    fold_r2 = []  # première répétition
    ctrl_preds = {c: [{m: np.zeros(n) for m in MODELS} for _ in range(N_CTRL)] for c in ('c1', 'c2')}
    desc_store = {k: np.zeros(n) for k in ['sum', 'sum_big', 'dens', 'area_norm', 'area_signed', 'third', 'T']}
    desc_count = np.zeros(n)
    rng_master = np.random.default_rng(seed)
    for rep in range(N_REP):
        rng = np.random.default_rng(rng_master.integers(2 ** 32))
        folds = make_folds(groups, N_FOLDS, rng)
        for fi, (tr, te) in enumerate(folds):
            proj = fit_projection(trials, tr, n_comp)
            q75 = q75_train(trials, tr, proj)
            paths = [proj(t['X']) for t in trials]
            feats = [path_features(Z, q75) for Z in paths]
            for q in te:
                for k in desc_store:
                    desc_store[k][q] += feats[q][k]
                desc_count[q] += 1
            def design(fs, ids):
                return {m: np.array([[fs[q][f] if f != 'duration' else trials[q]['duration'] for f in cols] for q in ids])
                        for m, cols in MODELS.items()}
            Dtr = design(feats, tr)
            Dte = design(feats, te)
            fold_pred = {}
            for m in MODELS:
                fold_pred[m] = lin_fit_predict(Dtr[m], y[tr], Dte[m])
                preds[m][te] += fold_pred[m]
            if rep == 0:
                fr = {}
                for m in MODELS:
                    fr[m] = r2(y[te], fold_pred[m])
                fold_r2.append(fr)
            if controls and rep == 0:
                for cname, cseed in (('c1', SEED_C1), ('c2', SEED_C2)):
                    for ci in range(N_CTRL):
                        rng_c = np.random.default_rng([cseed, fi, ci])
                        tp = transform_paths([paths[q] for q in range(n)], rng_c, cname)
                        # seuil q75 recalculé sur les chemins transformés d'apprentissage (même règle)
                        steps = np.concatenate([np.linalg.norm(np.diff(tp[q], axis=0), axis=1) for q in tr])
                        q75c = float(np.quantile(steps, 0.75))
                        fc = [path_features(Z, q75c) for Z in tp]
                        Dtr_c = design(fc, tr); Dte_c = design(fc, te)
                        for m in MODELS:
                            ctrl_preds[cname][ci][m][te] = lin_fit_predict(Dtr_c[m], y[tr], Dte_c[m])
    for m in MODELS:
        preds[m] /= N_REP
    desc = {k: v / np.maximum(desc_count, 1) for k, v in desc_store.items()}
    return dict(y=y, preds=preds, fold_r2=fold_r2, ctrl=ctrl_preds if controls else None, desc=desc)


def r2(y, p):
    return float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def boot_delta(y, pa, pb, subj, rng, n_boot=N_BOOT):
    subs = np.array(sorted(set(subj)))
    subj = np.array(subj)
    idx_by = {s: np.where(subj == s)[0] for s in subs}
    obs = r2(y, pa) - r2(y, pb)
    ds = []
    for _ in range(n_boot):
        pick = subs[rng.integers(0, len(subs), len(subs))]
        ii = np.concatenate([idx_by[s] for s in pick])
        ds.append(r2(y[ii], pa[ii]) - r2(y[ii], pb[ii]))
    ds = np.array(ds)
    return obs, float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5)), float((ds <= 0).mean())


def holm(ps):
    order = np.argsort(ps)
    adj = np.empty(len(ps))
    run = 0
    for rank, i in enumerate(order):
        val = (len(ps) - rank) * ps[i]
        run = max(run, val)
        adj[i] = min(1.0, run)
    return adj


def evaluate(res, trials, label, controls=False):
    y = res['y']
    subj = [t['subj'] for t in trials]
    out = dict(label=label, r2={m: r2(y, res['preds'][m]) for m in MODELS}, deltas={})
    rng = np.random.default_rng(SEED_BOOT)
    for m, ref in REF.items():
        obs, lo, hi, p = boot_delta(y, res['preds'][m], res['preds'][ref], subj, rng)
        out['deltas'][m] = dict(ref=ref, delta=obs, ci_low=lo, ci_high=hi, p_boot=p)
    three = ['M_area', 'M_third', 'M_both']
    adj = holm([out['deltas'][m]['p_boot'] for m in three])
    for m, a in zip(three, adj):
        out['deltas'][m]['p_holm'] = float(a)
    # réplication par pli
    rep = {}
    for m, ref in REF.items():
        d = [f[m] - f[ref] for f in res['fold_r2']]
        rep[m] = dict(fold_deltas=[float(v) for v in d], n_positive=int(sum(v > 0 for v in d)))
    out['fold_replication'] = rep
    if controls:
        ctrl = {}
        for cname in ('c1', 'c2'):
            ctrl[cname] = {}
            for m, ref in REF.items():
                ds = [r2(y, cp[m]) - r2(y, cp[ref]) for cp in res['ctrl'][cname]]
                ctrl[cname][m] = dict(mean=float(np.mean(ds)), p95=float(np.percentile(ds, 95)),
                                      values=[float(v) for v in ds],
                                      r2_ref_mean=float(np.mean([r2(y, cp[ref]) for cp in res['ctrl'][cname]])))
        out['controls'] = ctrl
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results'))
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    st = self_test()
    results = dict(self_test=st, versions=dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                                                sklearn=sklearn.__version__, platform=platform.platform()),
                   seeds=dict(cv_subj=SEED_CV_SUBJ, cv_stim=SEED_CV_STIM, boot=SEED_BOOT, c1=SEED_C1, c2=SEED_C2))
    rows_csv = []
    for field, tag in (('euclideanDistance', 'ED'), ('signedDifference', 'SD')):
        trials = load_trials(a.data_dir, field)
        results[f'n_trials_{tag}'] = len(trials)
        results[f'n_subj_{tag}'] = len(set(t['subj'] for t in trials))
        comps = [6] if tag == 'SD' else [6, 4, 8]
        for n_comp in comps:
            key = f'{tag}_pca{n_comp}'
            primary = (tag == 'ED' and n_comp == 6)
            rs = run_cv(trials, 'subj', SEED_CV_SUBJ, n_comp, controls=primary)
            rm = run_cv(trials, 'movie', SEED_CV_STIM, n_comp, controls=False)
            es = evaluate(rs, trials, key + '_cv_participants', controls=primary)
            em = evaluate(rm, trials, key + '_cv_stimuli', controls=False)
            results[key] = dict(cv_participants=es, cv_stimuli=em)
            if primary:
                desc = rs['desc']
                with open(os.path.join(a.out, 'descriptors_ED_pca6.csv'), 'w', newline='') as f:
                    w = csv.writer(f)
                    w.writerow(['subj', 'movieID', 'duration', 'humanBias'] + list(desc.keys()) +
                               ['authors_vis_salient_ED_sum3layers'])
                    for q, t in enumerate(trials):
                        w.writerow([t['subj'], t['movie'], t['duration'], t['bias']] + [desc[k][q] for k in desc] +
                                   [sum(t['salient'])])
                corr = {}
                for k in desc:
                    corr[k] = dict(T=float(np.corrcoef(desc[k], desc['T'])[0, 1]),
                                   bias=float(np.corrcoef(desc[k], [t['bias'] for t in trials])[0, 1]),
                                   authors_salient=float(np.corrcoef(desc[k], [sum(t['salient']) for t in trials])[0, 1]))
                results['descriptor_correlations_ED_pca6'] = corr
            for cvname, ev in (('cv_participants', es), ('cv_stimuli', em)):
                for m in MODELS:
                    rows_csv.append([key, cvname, m, ev['r2'][m], '', '', '', ''])
                for m, dd in ev['deltas'].items():
                    rows_csv.append([key, cvname, 'delta_' + m + '_vs_' + dd['ref'], dd['delta'], dd['ci_low'],
                                     dd['ci_high'], dd['p_boot'], dd.get('p_holm', '')])
    with open(os.path.join(a.out, 'summary_tables.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['analyse', 'validation', 'modele_ou_contraste', 'R2_ou_deltaR2', 'ic95_bas', 'ic95_haut', 'p_boot', 'p_holm'])
        w.writerows(rows_csv)
    results['elapsed_s'] = time.time() - t0
    json.dump(results, open(os.path.join(a.out, 'metrics.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in results.items() if k.startswith('ED_pca6') or k == 'self_test'}, indent=1, ensure_ascii=False))
    print('elapsed', results['elapsed_s'])


if __name__ == '__main__':
    main()
