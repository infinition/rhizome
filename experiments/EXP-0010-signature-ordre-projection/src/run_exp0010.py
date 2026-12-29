#!/usr/bin/env python3
"""EXP-0010 — Signature d'ordre (D1, D2/D1) contre un estimateur explicite de ε
(test discriminant de la Porte 3 de l'Issue #12, COM-0026 / H-0022 proposées).

SIMULATION NUMÉRIQUE / MODÈLE JOUET (ensemble markovien aléatoire de Mosam & De Giuli,
arXiv:2602.04905). Aucune donnée cérébrale.

Réutilise, par import, l'implémentation de l'ensemble et les utilitaires d'EXP-0001
(experiments/EXP-0001-mosam-residualization/src/run_exp0001.py : sample_matrices,
make_groups mode "aleatoire").

Usage :
  python3 src/run_exp0010.py                 # protocole préenregistré complet
  python3 src/run_exp0010.py --smoke --out /tmp/exp0010_smoke   # test de fonctionnement
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import argparse
import csv
import json
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP1_SRC = HERE.parents[1] / "EXP-0001-mosam-residualization" / "src"
sys.path.insert(0, str(EXP1_SRC))
import run_exp0001 as e1  # noqa: E402  (ensemble de Mosam, partitions aléatoires)

import scipy  # noqa: E402
import sklearn  # noqa: E402
from sklearn.cluster import SpectralClustering  # noqa: E402
from sklearn.linear_model import LinearRegression, LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import StratifiedKFold  # noqa: E402

# ---------------------------------------------------------------------------
# Paramètres préenregistrés (29/12/2026, avant toute exécution produisant des AUC)
# ---------------------------------------------------------------------------
PARAMS = dict(
    N=64,
    EPS=[float(v) for v in np.geomspace(0.08, 0.30, 6)],
    GAMMAS=[-0.6, 0.6],
    N_PER_CELL=40,
    T=30000,
    BURN=2000,
    KS=[4, 8, 16],
    PARTS=["aleatoire", "spectrale"],
    ALPHA=0.5,
    R_BIAS=4,
    SEEDS=[20261229 + i for i in range(10)],
    FOLDS=5,
    FLOOR=1e-5,
    N_BOOT=10000,
)
SMOKE = dict(PARAMS, N_PER_CELL=3, T=2000, BURN=200, KS=[4], SEEDS=[1, 2], R_BIAS=2, N_BOOT=200)


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------
def simulate_micro(M, T, burn, rng):
    """M[i, b, a] = P(a -> b) (colonne-stochastique, convention EXP-0001).
    Départ uniforme, burn-in de 'burn' pas, puis T transitions (T+1 états)."""
    B, N, _ = M.shape
    C = np.cumsum(M, axis=1)
    C[:, -1, :] = 1.0
    idx = np.arange(B)
    s = rng.integers(0, N, size=B)
    out = np.empty((B, T + 1), dtype=np.int16)
    for t in range(burn + T + 1):
        if t >= burn:
            out[:, t - burn] = s
        if t == burn + T:
            break
        u = rng.random(B)
        s = np.minimum((u[:, None] > C[idx, :, s]).sum(axis=1), N - 1)
    return out


def simulate_macro(P, pi, T, rng):
    """Chaîne markovienne d'ordre 1 ajustée, P[i, a, b] = P(a -> b) (ligne-stochastique),
    départ tiré dans la loi stationnaire pi (donc stationnaire dès t = 0)."""
    B, K, _ = P.shape
    C = np.cumsum(P, axis=2)
    C[:, :, -1] = 1.0
    idx = np.arange(B)
    cp = np.cumsum(pi, axis=1)
    cp[:, -1] = 1.0
    s = np.minimum((rng.random(B)[:, None] > cp).sum(axis=1), K - 1)
    out = np.empty((B, T + 1), dtype=np.int16)
    out[:, 0] = s
    for t in range(1, T + 1):
        u = rng.random(B)
        s = np.minimum((u[:, None] > C[idx, s, :]).sum(axis=1), K - 1)
        out[:, t] = s
    return out


# ---------------------------------------------------------------------------
# Estimateurs
# ---------------------------------------------------------------------------
def tuple_counts(x, K, k):
    """Comptages des (k+1)-uplets (fenêtre glissante) par ligne : (B, K**(k+1))."""
    B, L = x.shape
    x = x.astype(np.int64)
    code = np.zeros((B, L - k), dtype=np.int64)
    for j in range(k + 1):
        code = code * K + x[:, j:L - k + j]
    D = K ** (k + 1)
    code = code + (np.arange(B, dtype=np.int64) * D)[:, None]
    return np.bincount(code.ravel(), minlength=B * D).reshape(B, D).astype(float)


def reverse_index(K, k):
    digits = np.array(np.unravel_index(np.arange(K ** (k + 1)), (K,) * (k + 1)))
    return np.ravel_multi_index(digits[::-1], (K,) * (k + 1))


def d_k(x, K, k, alpha):
    """D_k = KL(P(uplet de longueur k+1) || P(uplet renversé)) / k, en nats/pas,
    avec pseudo-comptage additif alpha sur chaque uplet (Jeffreys)."""
    n = tuple_counts(x, K, k)
    p = (n + alpha) / (n.sum(axis=1, keepdims=True) + alpha * n.shape[1])
    lp = np.log(p)
    return np.sum(p * (lp - lp[:, reverse_index(K, k)]), axis=1) / k


def stationary(P):
    """Loi stationnaire de P ligne-stochastique (B, K, K)."""
    B, K, _ = P.shape
    A = np.transpose(P, (0, 2, 1)) - np.eye(K)[None]
    A[:, -1, :] = 1.0
    rhs = np.zeros((B, K, 1))
    rhs[:, -1, 0] = 1.0
    pi = np.linalg.solve(A, rhs)[..., 0]
    pi = np.clip(pi, 1e-300, None)
    return pi / pi.sum(axis=1, keepdims=True)


def fit_markov1(x, K, alpha):
    """Chaîne d'ordre 1 ajustée sur les paires (pseudo-comptage alpha => P > 0),
    sa loi stationnaire et sa production d'entropie exacte sigma_fit (= D1 = D2 théoriques)."""
    n2 = tuple_counts(x, K, 1).reshape(-1, K, K)
    P = (n2 + alpha) / (n2 + alpha).sum(axis=2, keepdims=True)
    pi = stationary(P)
    F = pi[:, :, None] * P
    sig = np.sum(F * (np.log(F) - np.log(np.transpose(F, (0, 2, 1)))), axis=(1, 2))
    return P, pi, sig


def macro_covariates(x, K, P):
    """Covariables explicites d'hétérogénéité (candidats ε̂ de la Porte 3) :
    H_occ (entropie d'occupation), log tau2 (indicateur spectral), I_pred macro."""
    occ = tuple_counts(x, K, 0)
    q = occ / occ.sum(axis=1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        h_occ = -np.sum(np.where(q > 0, q * np.log(np.where(q > 0, q, 1.0)), 0.0), axis=1)
    h_cond = -np.sum(q[:, :, None] * P * np.log(P), axis=(1, 2))
    ipred = h_occ - h_cond
    w = np.sort(np.abs(np.linalg.eigvals(P)), axis=1)[:, ::-1]
    lam2 = np.clip(w[:, 1], 1e-12, 1 - 1e-12)
    log_tau2 = np.log(-1.0 / np.log(lam2))
    return h_occ, log_tau2, ipred


# ---------------------------------------------------------------------------
# Partitions
# ---------------------------------------------------------------------------
def spectral_groups(M, K, seed):
    """Partition structurée : clustering spectral sur l'affinité de flux stationnaire
    symétrisée W = F + F^T (diagonale nulle), F[a, b] = pi_a P(a -> b), matrice micro exacte."""
    B, N, _ = M.shape
    G = np.zeros((B, N), dtype=int)
    sizes = []
    for i in range(B):
        P = M[i].T  # ligne-stochastique
        pi = stationary(P[None])[0]
        F = pi[:, None] * P
        W = F + F.T
        np.fill_diagonal(W, 0.0)
        W = W / W.max()
        lab = SpectralClustering(n_clusters=K, affinity="precomputed", assign_labels="cluster_qr",
                                 random_state=seed).fit_predict(W)
        G[i] = lab
        sizes.append(np.bincount(lab, minlength=K))
    return G, np.array(sizes)


# ---------------------------------------------------------------------------
# Modèles en validation croisée
# ---------------------------------------------------------------------------
def cv_models(feat, Z, logeps, y, seed, folds):
    """Scores hors échantillon. ε̂ = régression linéaire de log ε sur Z (H_occ, log tau2,
    I_pred) ajustée sur les plis d'apprentissage uniquement (validation croisée)."""
    n = len(y)
    specs = {
        "a": lambda f: [f["logD1"], f["eh"]],
        "b": lambda f: [f["logD1"], f["eh"], f["logR"]],
        "c": lambda f: [f["logD1"], f["logR"]],
        "d_logD1": lambda f: [f["logD1"]],
        "e_eh": lambda f: [f["eh"]],
        "f_logR": lambda f: [f["logR"]],
        "a_oracle": lambda f: [f["logD1"], f["logeps"]],
        "b_oracle": lambda f: [f["logD1"], f["logeps"], f["logR"]],
        "a_hocc": lambda f: [f["logD1"], f["hocc"]],
        "b_hocc": lambda f: [f["logD1"], f["hocc"], f["logR"]],
        "a_int": lambda f: [f["logD1"], f["eh"], f["logD1"] * f["eh"]],
        "b_int": lambda f: [f["logD1"], f["eh"], f["logD1"] * f["eh"], f["logR"], f["logR"] * f["eh"]],
        "a_plugin": lambda f: [f["logD1p"], f["eh"]],
        "b_plugin": lambda f: [f["logD1p"], f["eh"], f["logRp"]],
        "c_plugin": lambda f: [f["logD1p"], f["logRp"]],
    }
    scores = {k: np.zeros(n) for k in specs}
    for tr, te in StratifiedKFold(folds, shuffle=True, random_state=seed).split(Z, y):
        reg = LinearRegression().fit(Z[tr], logeps[tr])
        eh = reg.predict(Z)  # appliqué au pli de test avec les coefficients appris sur tr
        f = dict(feat, eh=eh)
        for name, sp in specs.items():
            X = np.column_stack(sp(f))
            mu = X[tr].mean(0)
            sd = X[tr].std(0) + 1e-12
            m = LogisticRegression(max_iter=5000).fit((X[tr] - mu) / sd, y[tr])
            scores[name][te] = m.decision_function((X[te] - mu) / sd)
    return {k: float(roc_auc_score(y, s)) for k, s in scores.items()}


# ---------------------------------------------------------------------------
# Une graine = un factoriel complet
# ---------------------------------------------------------------------------
def run_seed(args):
    seed, P_ = args
    t0 = time.time()
    rng = np.random.default_rng(seed)
    Ms, eps_l, gam_l = [], [], []
    for eps in P_["EPS"]:
        for g in P_["GAMMAS"]:
            Ms.append(e1.sample_matrices(rng, eps, g, P_["N_PER_CELL"], n=P_["N"]))
            eps_l += [eps] * P_["N_PER_CELL"]
            gam_l += [g] * P_["N_PER_CELL"]
    M = np.concatenate(Ms)
    eps_a = np.array(eps_l)
    gam_a = np.array(gam_l)
    y = (gam_a > 0).astype(int)
    B = len(y)
    micro = simulate_micro(M, P_["T"], P_["BURN"], np.random.default_rng([seed, 1]))
    rows_auc, rows_samp = [], []
    for K in P_["KS"]:
        for part in P_["PARTS"]:
            prng = np.random.default_rng([seed, 2, K, 0 if part == "aleatoire" else 1])
            if part == "aleatoire":
                G = e1.make_groups(M, K, "aleatoire", prng)
                k_eff = np.full(B, K)
                min_size = np.full(B, P_["N"] // K)
            else:
                G, sizes = spectral_groups(M, K, seed)
                k_eff = (sizes > 0).sum(1)
                min_size = np.where(sizes > 0, sizes, 10 ** 6).min(1)
            x = G[np.arange(B)[:, None], micro]
            a = P_["ALPHA"]
            D1p, D2p = d_k(x, K, 1, a), d_k(x, K, 2, a)
            Pf, pif, sig = fit_markov1(x, K, a)
            srng = np.random.default_rng([seed, 3, K, 0 if part == "aleatoire" else 1])
            b1, b2 = np.zeros(B), np.zeros(B)
            for _ in range(P_["R_BIAS"]):
                s = simulate_macro(Pf, pif, P_["T"], srng)
                b1 += d_k(s, K, 1, a) - sig
                b2 += d_k(s, K, 2, a) - sig
            b1 /= P_["R_BIAS"]
            b2 /= P_["R_BIAS"]
            D1c, D2c = D1p - b1, D2p - b2
            s = simulate_macro(Pf, pif, P_["T"], srng)  # surrogat nul indépendant
            N1p, N2p = d_k(s, K, 1, a), d_k(s, K, 2, a)
            N1c, N2c = N1p - b1, N2p - b2
            fl = P_["FLOOR"]
            hocc, ltau, ipred = macro_covariates(x, K, Pf)
            Z = np.column_stack([hocc, ltau, ipred])
            feat = dict(
                logD1=np.log(np.maximum(D1c, fl)),
                logR=np.log(np.maximum(D2c, fl)) - np.log(np.maximum(D1c, fl)),
                logD1p=np.log(np.maximum(D1p, fl)),
                logRp=np.log(np.maximum(D2p, fl)) - np.log(np.maximum(D1p, fl)),
                logeps=np.log(eps_a), hocc=hocc,
            )
            aucs = cv_models(feat, Z, np.log(eps_a), y, seed, P_["FOLDS"])
            yp = np.random.default_rng([seed, 4, K]).permutation(y)
            aucs_perm = cv_models(feat, Z, np.log(eps_a), yp, seed, P_["FOLDS"])
            row = dict(seed=seed, K=K, partition=part, n=B,
                       n_floor_D1c=int(np.sum(D1c < fl)), n_floor_D2c=int(np.sum(D2c < fl)),
                       k_eff_min=int(k_eff.min()), min_cluster_size_median=float(np.median(min_size)))
            row.update({f"auc_{k}": v for k, v in aucs.items()})
            row.update({f"perm_auc_{k}": aucs_perm[k] for k in ("a", "b", "c")})
            rows_auc.append(row)
            with np.errstate(divide="ignore", invalid="ignore"):
                for i in range(B):
                    rows_samp.append(dict(
                        seed=seed, K=K, partition=part, eps=eps_a[i], gamma=gam_a[i],
                        D1p=D1p[i], D2p=D2p[i], D1c=D1c[i], D2c=D2c[i], sigma_fit=sig[i],
                        bias1=b1[i], bias2=b2[i],
                        R_plugin=D2p[i] / D1p[i], R_corr=D2c[i] / D1c[i],
                        null_R_plugin=N2p[i] / N1p[i], null_R_corr=N2c[i] / N1c[i],
                        null_D1c=N1c[i], hocc=hocc[i], log_tau2=ltau[i], ipred=ipred[i]))
    return rows_auc, rows_samp, time.time() - t0


# ---------------------------------------------------------------------------
# Agrégation et décision préenregistrée
# ---------------------------------------------------------------------------
def boot_mean_ci(v, rng, nb):
    v = np.asarray(v, float)
    m = rng.choice(v, size=(nb, len(v))).mean(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def boot_median_ci(v, rng, nb):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    nb = min(nb, 2000)
    m = np.array([np.median(rng.choice(v, len(v))) for _ in range(nb)])
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def decide(delta_pooled, per_conf, surr_ok):
    """Règles préenregistrées (README §1)."""
    n_ge10 = [c for c, d in per_conf.items() if d >= 0.10]
    parts_ge10 = {c.split("|")[1] for c in n_ge10}
    if (delta_pooled >= 0.10 and len(n_ge10) >= 4 and parts_ge10 == {"aleatoire", "spectrale"}
            and all(surr_ok[c] for c in n_ge10)):
        return "SURVIE (etape:retenu)"
    if delta_pooled < 0.05 and not n_ge10:
        return "ECARTE dans le cadre teste (etape:ecarte)"
    return "NON CONCLUANT (etape:test maintenu)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default=str(HERE.parent / "results"))
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    args = ap.parse_args()
    P_ = SMOKE if args.smoke else PARAMS
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with ProcessPoolExecutor(args.workers) as ex:
        res = list(ex.map(run_seed, [(s, P_) for s in P_["SEEDS"]]))
    rows_auc = [r for ra, _, _ in res for r in ra]
    rows_samp = [r for _, rs, _ in res for r in rs]
    cpu_s = [t for _, _, t in res]

    with open(out / "auc_by_seed_config.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_auc[0].keys()))
        w.writeheader()
        w.writerows(rows_auc)

    rng = np.random.default_rng(20261229)
    confs = [f"{K}|{p}" for K in P_["KS"] for p in P_["PARTS"]]
    model_names = [k[4:] for k in rows_auc[0] if k.startswith("auc_")]
    summary = {}
    per_conf_delta, surr_ok = {}, {}
    for c in confs:
        K, p = c.split("|")
        ra = [r for r in rows_auc if r["K"] == int(K) and r["partition"] == p]
        rs = [r for r in rows_samp if r["K"] == int(K) and r["partition"] == p]
        d = {m: float(np.mean([r[f"auc_{m}"] for r in ra])) for m in model_names}
        dba = [r["auc_b"] - r["auc_a"] for r in ra]
        nullR = np.array([r["null_R_corr"] for r in rs])
        nullRp = np.array([r["null_R_plugin"] for r in rs])
        med = float(np.nanmedian(nullR))
        surr_ok[c] = abs(med - 1.0) <= 0.05
        per_conf_delta[c] = float(np.mean(dba))
        summary[c] = dict(
            mean_auc=d,
            delta_b_minus_a=per_conf_delta[c],
            delta_b_minus_a_ci95_seeds=boot_mean_ci(dba, rng, P_["N_BOOT"]),
            delta_b_minus_a_min_seed=float(np.min(dba)), delta_b_minus_a_max_seed=float(np.max(dba)),
            delta_c_minus_d=float(np.mean([r["auc_c"] - r["auc_d_logD1"] for r in ra])),
            delta_oracle_b_minus_a=float(np.mean([r["auc_b_oracle"] - r["auc_a_oracle"] for r in ra])),
            delta_hocc_b_minus_a=float(np.mean([r["auc_b_hocc"] - r["auc_a_hocc"] for r in ra])),
            delta_int_b_minus_a=float(np.mean([r["auc_b_int"] - r["auc_a_int"] for r in ra])),
            delta_plugin_b_minus_a=float(np.mean([r["auc_b_plugin"] - r["auc_a_plugin"] for r in ra])),
            perm_delta_b_minus_a=float(np.mean([r["perm_auc_b"] - r["perm_auc_a"] for r in ra])),
            null_ratio_corr_median=med,
            null_ratio_corr_median_ci95=boot_median_ci(nullR, rng, P_["N_BOOT"]),
            null_ratio_plugin_median=float(np.nanmedian(nullRp)),
            null_ratio_corr_ok=bool(surr_ok[c]),
            n_floor_D1c=int(sum(r["n_floor_D1c"] for r in ra)),
            n_floor_D2c=int(sum(r["n_floor_D2c"] for r in ra)),
            data_ratio_corr_median=float(np.nanmedian([r["R_corr"] for r in rs])),
            data_ratio_plugin_median=float(np.nanmedian([r["R_plugin"] for r in rs])),
            k_eff_min=int(min(r["k_eff_min"] for r in ra)),
        )
    all_d = [r["auc_b"] - r["auc_a"] for r in rows_auc]
    pooled = float(np.mean(all_d))
    verdict = decide(pooled, per_conf_delta, surr_ok)

    # médianes du ratio par cellule (ε, γ) et configuration
    cell_rows = []
    for c in confs:
        K, p = c.split("|")
        for eps in P_["EPS"]:
            for g in P_["GAMMAS"]:
                rs = [r for r in rows_samp if r["K"] == int(K) and r["partition"] == p
                      and r["eps"] == eps and r["gamma"] == g]
                cell_rows.append(dict(
                    K=K, partition=p, eps=round(eps, 5), gamma=g, n=len(rs),
                    D1c_median=float(np.median([r["D1c"] for r in rs])),
                    sigma_fit_median=float(np.median([r["sigma_fit"] for r in rs])),
                    R_corr_median=float(np.nanmedian([r["R_corr"] for r in rs])),
                    R_plugin_median=float(np.nanmedian([r["R_plugin"] for r in rs])),
                    null_R_corr_median=float(np.nanmedian([r["null_R_corr"] for r in rs])),
                    null_R_plugin_median=float(np.nanmedian([r["null_R_plugin"] for r in rs])),
                    hocc_median=float(np.median([r["hocc"] for r in rs]))))
    with open(out / "ratio_by_cell.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cell_rows[0].keys()))
        w.writeheader()
        w.writerows(cell_rows)

    # Spearman log R_corr vs log ε, à γ fixé (le ratio code-t-il ε ?)
    from scipy.stats import spearmanr
    spear = {}
    for c in confs:
        K, p = c.split("|")
        for g in P_["GAMMAS"]:
            rs = [r for r in rows_samp if r["K"] == int(K) and r["partition"] == p and r["gamma"] == g
                  and np.isfinite(r["R_corr"])]
            rho = spearmanr([r["eps"] for r in rs], [r["R_corr"] for r in rs]).statistic
            spear[f"{c}|gamma={g}"] = float(rho)

    metrics = dict(
        experiment="EXP-0010",
        label="simulation numérique / modèle jouet (ensemble de Mosam & De Giuli, arXiv:2602.04905)",
        smoke=bool(args.smoke), params=P_,
        pooled_delta_b_minus_a=pooled,
        pooled_delta_b_minus_a_ci95_units=boot_mean_ci(all_d, rng, P_["N_BOOT"]),
        per_config=summary, spearman_Rcorr_vs_eps=spear,
        verdict=verdict,
        wall_s=time.time() - t0, cpu_s_per_seed=cpu_s, cpu_s_total_seeds=float(np.sum(cpu_s)),
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                      sklearn=sklearn.__version__, platform=platform.platform()),
    )
    with open(out / "metrics.json", "w") as fh:
        json.dump(metrics, fh, indent=2, ensure_ascii=False)

    if not args.smoke:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(8, 4))
            xs = np.arange(len(confs))
            for j, (m, lab) in enumerate([("a", "(a) log D1 + ε̂"), ("b", "(b) (a) + log D2/D1"),
                                          ("c", "(c) log D1 + log D2/D1"), ("d_logD1", "log D1 seul")]):
                ax.bar(xs + (j - 1.5) * 0.2, [summary[c]["mean_auc"][m] for c in confs], 0.2, label=lab)
            ax.set_xticks(xs)
            ax.set_xticklabels([c.replace("|", "\n") for c in confs])
            ax.set_ylim(0.4, 1.0)
            ax.set_ylabel("AUC CV (moyenne sur 10 graines)")
            ax.set_title("EXP-0010 — simulation (ensemble de Mosam) : classification de γ à travers ε")
            ax.legend(fontsize=7)
            fig.tight_layout()
            fig.savefig(out / "auc_models.png", dpi=120)
        except Exception as exc:  # figure facultative
            print("figure non produite :", exc)

    print(json.dumps(dict(verdict=verdict, pooled=pooled,
                          per_conf={c: (round(summary[c]["mean_auc"]["a"], 4), round(summary[c]["mean_auc"]["b"], 4),
                                        round(summary[c]["mean_auc"]["c"], 4), round(per_conf_delta[c], 4),
                                        round(summary[c]["null_ratio_corr_median"], 4)) for c in confs},
                          wall_s=round(time.time() - t0, 1)), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
