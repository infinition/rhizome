#!/usr/bin/env python3
"""EXP-0001 — Résidualisation de l'irréversibilité sur l'ensemble nul de Mosam & De Giuli.

Volet A : réplication indépendante de l'ensemble markovien aléatoire (arXiv:2602.04905)
          et du test de discrimination de COM-0023 (Muse).
Volet B : vérification numérique du contre-exemple à 3 états de COM-0012 (Thelgaar)
          et jeu synthétique dissociant densité d'événements, surprise et irréversibilité.
Volet C : stress-tests — estimation de M sur trajectoires finies (T = 500, 2000, 10000,
          lissage de Laplace) et agrégation grossière (coarse-graining) N=64 -> K=8, 16.

Simulation in silico uniquement. Aucune donnée EEG réelle.
Usage : python3 src/run_exp0001.py --seed 42
"""
import argparse
import csv
import json
import platform
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import scipy
import sklearn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
N_STATES = 64
N_THREADS = max(1, min(8, os.cpu_count() or 1))
_POOL = ThreadPoolExecutor(N_THREADS)
LN2 = np.log(2.0)


# ---------------------------------------------------------------------------
# Ensemble de Mosam & De Giuli
# ---------------------------------------------------------------------------
def sample_log_rates(rng, n, eps, gamma, count):
    """log Q : diagonale ~ N(0, 1/(2 eps)) ; paires (log Q_ab, log Q_ba) gaussiennes
    centrées, Var = 1/(2 eps), Cov = -gamma/(2 eps). Renvoie X[..., b, a] (a -> b)."""
    var = 1.0 / (2.0 * eps)
    cov = -gamma / (2.0 * eps)
    L = np.linalg.cholesky(np.array([[var, cov], [cov, var]]))
    X = np.zeros((count, n, n))
    ar = np.arange(n)
    X[:, ar, ar] = rng.normal(0.0, np.sqrt(var), size=(count, n))
    iu = np.triu_indices(n, 1)
    z = rng.normal(size=(count, len(iu[0]), 2)) @ L.T
    X[:, iu[0], iu[1]] = z[..., 0]
    X[:, iu[1], iu[0]] = z[..., 1]
    return X


def column_normalize(X):
    """M[b, a] = Q[b, a] / sum_b Q[b, a] (colonne-stochastique), via log-sum-exp."""
    Q = np.exp(X - X.max(axis=-2, keepdims=True))
    return Q / Q.sum(axis=-2, keepdims=True)


def observables(M, base2=False):
    """Observables d'une matrice colonne-stochastique M[b, a] = P(a -> b)."""
    n = M.shape[0]
    w = np.linalg.eigvals(M)
    # distribution stationnaire : (M - I) pi = 0, somme pi = 1 (système linéaire)
    A = M - np.eye(n)
    A[-1, :] = 1.0
    rhs = np.zeros(n)
    rhs[-1] = 1.0
    try:
        pi = np.linalg.solve(A, rhs)
    except np.linalg.LinAlgError:
        wv, v = np.linalg.eig(M)
        pi = np.real(v[:, np.argmin(np.abs(wv - 1.0))])
    pi = pi / pi.sum()
    pi = np.clip(pi, 0.0, None)
    lg = np.log2 if base2 else np.log
    F = M * pi[None, :]  # flux a -> b
    with np.errstate(divide="ignore", invalid="ignore"):
        lr = lg(F) - lg(F.T)
    lr[~np.isfinite(lr)] = 0.0
    sigma = 0.5 * float(np.sum((F - F.T) * lr))
    with np.errstate(divide="ignore", invalid="ignore"):
        lp = np.where(pi > 0, lg(np.where(pi > 0, pi, 1.0)), 0.0)
        lm = np.where(M > 0, lg(np.where(M > 0, M, 1.0)), 0.0)
    h_pi = -float(np.sum(pi * lp))
    h_d = -float(np.sum(pi[None, :] * M * lm))
    mods = np.sort(np.abs(w))[::-1][1:]  # valeurs propres non triviales
    tau = -1.0 / np.log(np.clip(mods, 1e-300, 1.0 - 1e-15))
    off = ~np.eye(n, dtype=bool)
    with np.errstate(divide="ignore"):
        logm = np.log(M[off])
    logm = logm[np.isfinite(logm)]
    return {
        "Sigma": sigma,
        "Ipred": h_pi - h_d,
        "Hd": h_d,
        "Hpi": h_pi,
        "tau_med": float(np.median(tau)),
        "varlog": float(np.var(logm)),
        "dens": 1.0 - float(np.sum(pi * np.diag(M))),
        "pi": pi,
    }


def batch_obs(Ms):
    """Observables en parallèle (threads) ; l'ordre et les valeurs sont identiques au calcul séquentiel."""
    if len(Ms) < 64 or N_THREADS == 1:
        return [observables(Ms[i]) for i in range(len(Ms))]
    return list(_POOL.map(observables, [Ms[i] for i in range(len(Ms))], chunksize=16))


def sample_matrices(rng, eps, gamma, count, n=N_STATES):
    return column_normalize(sample_log_rates(rng, n, eps, gamma, count))


# ---------------------------------------------------------------------------
# Statistiques
# ---------------------------------------------------------------------------
def eta_squared(y, lev_e, lev_g, ne, ng):
    gm = y.mean()
    sst = np.sum((y - gm) ** 2)
    me = np.array([y[lev_e == i].mean() for i in range(ne)])
    mg = np.array([y[lev_g == j].mean() for j in range(ng)])
    sse = sum(np.sum(lev_e == i) * (me[i] - gm) ** 2 for i in range(ne))
    ssg = sum(np.sum(lev_g == j) * (mg[j] - gm) ** 2 for j in range(ng))
    ssi = 0.0
    for i in range(ne):
        for j in range(ng):
            m = (lev_e == i) & (lev_g == j)
            ssi += m.sum() * (y[m].mean() - me[i] - mg[j] + gm) ** 2
    return {"eps": float(sse / sst), "gamma": float(ssg / sst),
            "interaction": float(ssi / sst), "residual": float(1 - (sse + ssg + ssi) / sst)}


def r2_linear(x, y):
    A = np.vstack([x, np.ones_like(x)]).T
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    pred = A @ coef
    return float(1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)), [float(c) for c in coef]


def features(obs):
    cov = np.array([[o["varlog"], o["Ipred"], np.log(o["tau_med"]), o["Hd"]] for o in obs])
    ls = np.array([np.log(o["Sigma"]) for o in obs])
    return cov, ls


def cv_residuals(cov, target, y, seed, folds=5):
    """Résidus hors échantillon de target ~ covariables (régression linéaire, CV stratifiée)."""
    res = np.zeros_like(target, dtype=float)
    for tr, te in StratifiedKFold(folds, shuffle=True, random_state=seed).split(cov, y):
        m = LinearRegression().fit(cov[tr], target[tr])
        res[te] = target[te] - m.predict(cov[te])
    return res


def cv_logit_scores(X, y, seed, folds=5):
    X = np.atleast_2d(X)
    s = np.zeros(len(y))
    for tr, te in StratifiedKFold(folds, shuffle=True, random_state=seed).split(X, y):
        mu = X[tr].mean(0)
        sd = X[tr].std(0) + 1e-12
        m = LogisticRegression(max_iter=5000).fit((X[tr] - mu) / sd, y[tr])
        s[te] = m.decision_function((X[te] - mu) / sd)
    return s


def boot_auc_ci(y, scores, rng, n_boot=1000):
    y = np.asarray(y)
    i0 = np.where(y == 0)[0]
    i1 = np.where(y == 1)[0]
    vals = np.empty(n_boot)
    for b in range(n_boot):
        s0 = rng.choice(i0, len(i0))
        s1 = rng.choice(i1, len(i1))
        idx = np.concatenate([s0, s1])
        vals[b] = roc_auc_score(y[idx], scores[idx])
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def boot_delta_ci(y, s_base, s_full, rng, n_boot=1000):
    y = np.asarray(y)
    i0 = np.where(y == 0)[0]
    i1 = np.where(y == 1)[0]
    vals = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.concatenate([rng.choice(i0, len(i0)), rng.choice(i1, len(i1))])
        vals[b] = roc_auc_score(y[idx], s_full[idx]) - roc_auc_score(y[idx], s_base[idx])
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def discrimination(obs, y, seed, rng, n_boot=1000, with_ci=True):
    """AUC brute de log Sigma, AUC résiduelle, AUC covariables seules, AUC covariables+log Sigma,
    Delta AUC incrémental. Classe positive = seconde condition du scénario."""
    cov, ls = features(obs)
    res = cv_residuals(cov, ls, y, seed)
    s_cov = cv_logit_scores(cov, y, seed)
    s_full = cv_logit_scores(np.c_[cov, ls], y, seed)
    out = {
        "auc_raw_logSigma": float(roc_auc_score(y, ls)),
        "auc_residual": float(roc_auc_score(y, res)),
        "auc_covariates_only": float(roc_auc_score(y, s_cov)),
        "auc_covariates_plus_logSigma": float(roc_auc_score(y, s_full)),
    }
    out["delta_auc_incremental"] = out["auc_covariates_plus_logSigma"] - out["auc_covariates_only"]
    if with_ci:
        out["ci95_auc_raw"] = boot_auc_ci(y, ls, rng, n_boot)
        out["ci95_auc_residual"] = boot_auc_ci(y, res, rng, n_boot)
        out["ci95_delta_auc"] = boot_delta_ci(y, s_cov, s_full, rng, n_boot)
    out["mean_logSigma_class0"] = float(ls[y == 0].mean())
    out["mean_logSigma_class1"] = float(ls[y == 1].mean())
    out["mean_residual_class0"] = float(res[y == 0].mean())
    out["mean_residual_class1"] = float(res[y == 1].mean())
    return out


# ---------------------------------------------------------------------------
# Trajectoires
# ---------------------------------------------------------------------------
def _simulate_block(M, T, rng, G=None):
    B, N, _ = M.shape
    K = N if G is None else int(G.max()) + 1
    C = np.cumsum(M, axis=1)
    C[:, -1, :] = 1.0
    idx = np.arange(B)
    s = rng.integers(0, N, size=B)
    counts = np.zeros((B, K, K))
    prev = s if G is None else G[idx, s]
    for _ in range(T):
        u = rng.random(B)
        s = (u[:, None] > C[idx, :, s]).sum(axis=1)
        cur = s if G is None else G[idx, s]
        np.add.at(counts, (idx, cur, prev), 1)
        prev = cur
    return counts


def simulate_counts(M, T, seed_seq, G=None, block=75):
    """Simule T transitions pour chaque chaîne (départ uniforme), renvoie les comptages
    de transitions C[i, b, a] (a -> b). Si G (B, N) est fourni, compte les transitions
    entre macro-états G[i, s]. Les chaînes sont traitées par blocs de `block` matrices,
    chaque bloc recevant un flux aléatoire indépendant dérivé de `seed_seq`
    (SeedSequence.spawn), ce qui rend le résultat déterministe et indépendant du
    nombre de threads."""
    B = M.shape[0]
    starts = list(range(0, B, block))
    seeds = seed_seq.spawn(len(starts))
    jobs = [(M[a:a + block], T, np.random.default_rng(sd), None if G is None else G[a:a + block])
            for a, sd in zip(starts, seeds)]
    if N_THREADS == 1 or len(jobs) == 1:
        parts = [_simulate_block(*j) for j in jobs]
    else:
        parts = list(_POOL.map(lambda j: _simulate_block(*j), jobs))
    return np.concatenate(parts)


def laplace_estimate(counts, alpha):
    """M_hat[b, a] = (C[b, a] + alpha) / (sum_b C[b, a] + alpha * K)."""
    Cp = counts + alpha
    return Cp / Cp.sum(axis=1, keepdims=True)


def make_groups(M, K, mode, rng):
    B, N, _ = M.shape
    G = np.zeros((B, N), dtype=int)
    for i in range(B):
        if mode == "aleatoire":
            p = rng.permutation(N)
            lab = np.empty(N, dtype=int)
            lab[p] = np.arange(N) % K  # blocs équilibrés
        else:  # "rang_pi" : blocs de rangs de probabilité stationnaire
            w, v = np.linalg.eig(M[i])
            kk = np.argmin(np.abs(w - 1.0))
            pi = np.real(v[:, kk])
            p = np.argsort(-pi)
            lab = np.empty(N, dtype=int)
            lab[p] = (np.arange(N) * K) // N
        G[i] = lab
    return G


# ---------------------------------------------------------------------------
# Volet B : chaînes à 3 états en anneau
# ---------------------------------------------------------------------------
def ring3(pp, pm, ps):
    M = np.zeros((3, 3))
    for a in range(3):
        M[(a + 1) % 3, a] = pp  # sens horaire
        M[(a - 1) % 3, a] = pm  # sens antihoraire
        M[a, a] = ps
    return M


def run_volet_b(rng, seed):
    chains = {"A": (1 / 3, 1 / 3, 1 / 3), "B": (0.98, 0.01, 0.01), "C": (0.01, 0.01, 0.98)}
    exact = {}
    for name, (pp, pm, ps) in chains.items():
        o = observables(ring3(pp, pm, ps), base2=True)
        formula_R = (pp - pm) * np.log2(pp / pm)
        exact[name] = {
            "p_horaire": pp, "p_antihoraire": pm, "p_rester": ps,
            "H_bits": o["Hd"], "R_bits": o["Sigma"], "R_formule_COM0012": float(formula_R),
            "densite_evenements": o["dens"], "Hpi_bits": o["Hpi"],
            "pi": [float(x) for x in o["pi"]],
        }
    ref = {"A": (1.585, 0.0, 0.667), "B": (0.161, 6.416, 0.99), "C": (0.161, 0.0, 0.02)}
    checks = {}
    for name, (h, r, d) in ref.items():
        e = exact[name]
        checks[name] = {
            "H_ok_3dec": bool(abs(round(e["H_bits"], 3) - h) < 5e-4),
            "R_ok_3dec": bool(abs(round(e["R_bits"], 3) - r) < 5e-4),
            "dens_ok_3dec": bool(abs(round(e["densite_evenements"], 3) - d) < 5e-4),
        }

    # Jeu synthétique dissociant : densité d ~ U(0.02, 0.98), partage horaire s ~ U(0, 1)
    n = 4000
    d = rng.uniform(0.02, 0.98, n)
    s = rng.uniform(0.0, 1.0, n)
    obs = [observables(ring3(d[i] * s[i], d[i] * (1 - s[i]), 1 - d[i]), base2=True) for i in range(n)]
    H = np.array([o["Hd"] for o in obs])
    R = np.array([o["Sigma"] for o in obs])
    D = np.array([o["dens"] for o in obs])
    corr = {
        "pearson": {"dens_H": float(np.corrcoef(D, H)[0, 1]), "dens_R": float(np.corrcoef(D, R)[0, 1]),
                    "H_R": float(np.corrcoef(H, R)[0, 1])},
        "spearman": {"dens_H": float(spearmanr(D, H)[0]), "dens_R": float(spearmanr(D, R)[0]),
                     "H_R": float(spearmanr(H, R)[0])},
    }
    asym = np.abs(s - 0.5)
    labels = {
        "etiquette_densite (d > mediane)": (d > np.median(d)).astype(int),
        "etiquette_asymetrie (|s-0.5| > mediane)": (asym > np.median(asym)).astype(int),
    }
    tasks = {}
    for lname, y in labels.items():
        Xdh = np.c_[D, H]
        res_R = cv_residuals(Xdh, R, y, seed)            # R résidualisé sur densité + surprise
        res_H = cv_residuals(np.c_[D, R], H, y, seed)     # surprise résidualisée sur densité + R
        res_D = cv_residuals(np.c_[H, R], D, y, seed)     # densité résidualisée sur surprise + R
        tasks[lname] = {
            "auc_densite": float(roc_auc_score(y, D)),
            "auc_surprise_H": float(roc_auc_score(y, H)),
            "auc_surprise_moins_H": float(roc_auc_score(y, -H)),
            "auc_irreversibilite_R": float(roc_auc_score(y, R)),
            "auc_R_residuel_sur_densite_et_H": float(roc_auc_score(y, res_R)),
            "auc_H_residuel_sur_densite_et_R": float(roc_auc_score(y, res_H)),
            "auc_densite_residuelle_sur_H_et_R": float(roc_auc_score(y, res_D)),
            "ci95_auc_R_residuel": boot_auc_ci(y, res_R, rng, 1000),
        }
    # R^2 de R expliqué par (densité, H)
    Xdh = np.c_[D, H]
    pred = LinearRegression().fit(Xdh, R).predict(Xdh)
    r2_R = float(1 - np.sum((R - pred) ** 2) / np.sum((R - R.mean()) ** 2))
    return {
        "contre_exemple_COM0012": exact,
        "verification_valeurs_COM0012": checks,
        "jeu_synthetique": {
            "n": n,
            "generation": "d ~ U(0.02, 0.98) (densité d'événements), s ~ U(0, 1) (part horaire de la masse mobile), p+ = d*s, p- = d*(1-s), p_rester = 1-d ; tirages indépendants",
            "unites": "bits/pas",
            "max_ecart_densite_vs_d": float(np.abs(D - d).max()),
            "correlations": corr,
            "R2_R_explique_par_densite_et_H": r2_R,
            "taches": tasks,
        },
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
SCENARIOS = {
    "S1_heterogeneite_pure": {"classe0": (0.30, 0.0), "classe1": (0.08, 0.0),
                              "description": "effet pur d'hétérogénéité : eps 0.30 -> 0.08, gamma = 0"},
    "S2_asymetrie_loin_criticite": {"classe0": (0.30, -0.6), "classe1": (0.30, 0.6),
                                   "description": "effet pur d'asymétrie loin de la criticité : gamma -0.6 -> +0.6, eps = 0.30"},
    "S3_asymetrie_pres_criticite": {"classe0": (0.12, -0.6), "classe1": (0.12, 0.6),
                                   "description": "effet pur d'asymétrie près du lieu critique : gamma -0.6 -> +0.6, eps = 0.12"},
    "S4_mixte": {"classe0": (0.30, -0.4), "classe1": (0.15, 0.4),
                 "description": "scénario mixte : eps 0.30 -> 0.15 et gamma -0.4 -> +0.4"},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--per-class", type=int, default=300)
    ap.add_argument("--boot", type=int, default=1000)
    args = ap.parse_args()
    t_start = time.time()
    RESULTS.mkdir(parents=True, exist_ok=True)
    seed = args.seed
    ss = np.random.SeedSequence(seed)
    spawned = ss.spawn(6)
    rng_grid, rng_disc, rng_b, rng_c, rng_boot = [np.random.default_rng(s) for s in spawned[:5]]
    sim_seeds = iter(spawned[5].spawn(64))  # un flux par appel de simulation
    npc = args.per_class
    metrics = {
        "experience": "EXP-0001",
        "seed": seed,
        "nature": "simulation in silico (modèle nul markovien), aucune donnée EEG réelle",
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                     "scikit-learn": sklearn.__version__, "matplotlib": matplotlib.__version__},
    }
    rows = []  # summary_tables.csv

    # ---------------- Volet A1 : grille ----------------
    eps_grid = np.geomspace(0.02, 1.5, 14)
    gam_grid = np.linspace(-0.9, 0.9, 7)
    per_cell = 40
    rec = []
    for i, e in enumerate(eps_grid):
        for j, g in enumerate(gam_grid):
            Ms = sample_matrices(rng_grid, e, g, per_cell)
            for o in batch_obs(Ms):
                rec.append((i, j, e, g, o["Ipred"], o["tau_med"], o["Sigma"], o["varlog"], o["Hd"]))
    lev_e = np.array([r[0] for r in rec])
    lev_g = np.array([r[1] for r in rec])
    eps_arr = np.array([r[2] for r in rec])
    gam_arr = np.array([r[3] for r in rec])
    Ipred = np.array([r[4] for r in rec])
    ltau = np.log(np.array([r[5] for r in rec]))
    Sig = np.array([r[6] for r in rec])
    lSig = np.log(Sig)
    varlog = np.array([r[7] for r in rec])
    grid = {
        "N": N_STATES, "eps_values": [float(x) for x in eps_grid], "eps_spacing": "log (geomspace)",
        "gamma_values": [float(x) for x in gam_grid], "draws_per_cell": per_cell, "n_matrices": len(rec),
        "eta2": {
            "I_pred": eta_squared(Ipred, lev_e, lev_g, 14, 7),
            "log_tau_median": eta_squared(ltau, lev_e, lev_g, 14, 7),
            "log_Sigma": eta_squared(lSig, lev_e, lev_g, 14, 7),
            "Sigma": eta_squared(Sig, lev_e, lev_g, 14, 7),
        },
    }
    r2_lin, c_lin = r2_linear(np.log(eps_arr), varlog)
    r2_loglog, c_loglog = r2_linear(np.log(eps_arr), np.log(varlog))
    # estimateur au niveau des moyennes par eps (sur gamma et tirages)
    mean_var_by_eps = np.array([varlog[lev_e == i].mean() for i in range(14)])
    r2_means, _ = r2_linear(np.log(eps_grid), np.log(mean_var_by_eps))
    grid["estimateur_eps_var_logM_hors_diag"] = {
        "R2_var_sur_log_eps": r2_lin,
        "R2_log_var_sur_log_eps": r2_loglog,
        "pente_log_var_sur_log_eps": c_loglog[0],
        "R2_log_var_moyenne_par_eps_sur_log_eps": r2_means,
    }
    # epsilon_c(gamma=0) = 1/(2 ln(N+1))
    grid["eps_c_gamma0_theorique"] = float(1.0 / (2.0 * np.log(N_STATES + 1)))
    # moyennes par cellule pour la figure
    cell_means = {}
    for name, arr in [("I_pred", Ipred), ("log_tau_median", ltau), ("log_Sigma", lSig)]:
        cell_means[name] = [[float(arr[(lev_e == i) & (lev_g == j)].mean()) for j in range(7)] for i in range(14)]
    grid["cell_means"] = cell_means
    metrics["volet_A_grille"] = grid
    for obs_name, e2 in grid["eta2"].items():
        for fac in ("eps", "gamma", "interaction"):
            rows.append(["A_grille", obs_name, f"eta2_{fac}", "", "", e2[fac], "", ""])
    for k_, v_ in grid["estimateur_eps_var_logM_hors_diag"].items():
        rows.append(["A_grille", "var_logM_hors_diag", k_, "", "", v_, "", ""])

    # ---------------- Volet A2 : discrimination ----------------
    disc = {}
    y = np.r_[np.zeros(npc), np.ones(npc)].astype(int)
    scenario_matrices = {}
    for sname, sc in SCENARIOS.items():
        M0 = sample_matrices(rng_disc, *sc["classe0"], npc)
        M1 = sample_matrices(rng_disc, *sc["classe1"], npc)
        M = np.concatenate([M0, M1])
        scenario_matrices[sname] = M
        d = discrimination(batch_obs(M), y, seed, rng_boot, args.boot)
        d["description"] = sc["description"]
        d["classe0"] = {"eps": sc["classe0"][0], "gamma": sc["classe0"][1]}
        d["classe1"] = {"eps": sc["classe1"][0], "gamma": sc["classe1"][1]}
        disc[sname] = d
    # Contrôle factoriel du scénario mixte : gamma varie indépendamment de eps
    cells = {}
    for e in (0.30, 0.15):
        for g in (-0.4, 0.4):
            cells[(e, g)] = sample_matrices(rng_disc, e, g, npc)
    Mf = np.concatenate([cells[(0.30, -0.4)], cells[(0.30, 0.4)], cells[(0.15, -0.4)], cells[(0.15, 0.4)]])
    y_gamma = np.tile(np.r_[np.zeros(npc), np.ones(npc)], 2).astype(int)
    y_eps = np.r_[np.zeros(2 * npc), np.ones(2 * npc)].astype(int)
    obs_f = batch_obs(Mf)
    fact = {
        "description": "plan factoriel 2x2 : eps dans {0.30, 0.15} x gamma dans {-0.4, +0.4}, 300 matrices/cellule ; gamma n'est plus aligné sur eps",
        "etiquette_gamma": discrimination(obs_f, y_gamma, seed, rng_boot, args.boot),
        "etiquette_eps": discrimination(obs_f, y_eps, seed, rng_boot, args.boot),
    }
    # résiduelle de gamma à eps fixé (dans chaque moitié du plan factoriel)
    cov_f, ls_f = features(obs_f)
    res_f = cv_residuals(cov_f, ls_f, y_gamma, seed)
    fact["auc_residuelle_gamma_a_eps_0.30"] = float(roc_auc_score(y_gamma[:2 * npc], res_f[:2 * npc]))
    fact["auc_residuelle_gamma_a_eps_0.15"] = float(roc_auc_score(y_gamma[2 * npc:], res_f[2 * npc:]))
    disc["controle_factoriel_mixte"] = fact
    metrics["volet_A_discrimination"] = disc
    for sname in SCENARIOS:
        d = disc[sname]
        for k_ in ("auc_raw_logSigma", "auc_residual", "auc_covariates_only", "auc_covariates_plus_logSigma", "delta_auc_incremental"):
            ci = {"auc_raw_logSigma": "ci95_auc_raw", "auc_residual": "ci95_auc_residual", "delta_auc_incremental": "ci95_delta_auc"}.get(k_)
            rows.append(["A_discrimination", sname, k_, "M exacte", "", d[k_],
                         d[ci][0] if ci else "", d[ci][1] if ci else ""])
    for lab in ("etiquette_gamma", "etiquette_eps"):
        d = fact[lab]
        for k_ in ("auc_raw_logSigma", "auc_residual", "auc_covariates_only", "auc_covariates_plus_logSigma", "delta_auc_incremental"):
            ci = {"auc_raw_logSigma": "ci95_auc_raw", "auc_residual": "ci95_auc_residual", "delta_auc_incremental": "ci95_delta_auc"}.get(k_)
            rows.append(["A_discrimination", "controle_factoriel_mixte/" + lab, k_, "M exacte", "", d[k_],
                         d[ci][0] if ci else "", d[ci][1] if ci else ""])
    rows.append(["A_discrimination", "controle_factoriel_mixte", "auc_residuelle_gamma_a_eps_0.30", "M exacte", "", fact["auc_residuelle_gamma_a_eps_0.30"], "", ""])
    rows.append(["A_discrimination", "controle_factoriel_mixte", "auc_residuelle_gamma_a_eps_0.15", "M exacte", "", fact["auc_residuelle_gamma_a_eps_0.15"], "", ""])

    # ---------------- Volet B ----------------
    vb = run_volet_b(rng_b, seed)
    metrics["volet_B_COM0012"] = vb
    for name, e in vb["contre_exemple_COM0012"].items():
        for k_ in ("H_bits", "R_bits", "densite_evenements"):
            rows.append(["B_COM0012", f"chaine_{name}", k_, "exact", "", e[k_], "", ""])
    for lname, t in vb["jeu_synthetique"]["taches"].items():
        for k_, v_ in t.items():
            if k_.startswith("ci95"):
                continue
            ci = t["ci95_auc_R_residuel"] if k_ == "auc_R_residuel_sur_densite_et_H" else ["", ""]
            rows.append(["B_dissociation", lname, k_, "exact", "", v_, ci[0], ci[1]])
    for fam, dct in vb["jeu_synthetique"]["correlations"].items():
        for k_, v_ in dct.items():
            rows.append(["B_dissociation", "correlations", f"{fam}_{k_}", "exact", "", v_, "", ""])
    rows.append(["B_dissociation", "correlations", "R2_R_explique_par_densite_et_H", "exact", "", vb["jeu_synthetique"]["R2_R_explique_par_densite_et_H"], "", ""])

    # ---------------- Volet C1 : trajectoires finies ----------------
    alphas = [1e-3, 1e-2, 1e-1, 1.0]
    Ts = [500, 2000, 10000]
    stress_scen = ["S1_heterogeneite_pure", "S2_asymetrie_loin_criticite", "S3_asymetrie_pres_criticite"]
    finite = {"alpha_principal": 1e-2, "lissage": "M_hat[b,a] = (C[b,a] + alpha) / (sum_b C[b,a] + alpha*N), toutes cases y compris diagonale",
              "covariables": "recalculées sur M_hat estimée (var log M_hat hors diag, I_pred, log tau médian, H_d)",
              "scenarios": {}}
    for sname in stress_scen:
        M = scenario_matrices[sname]
        finite["scenarios"][sname] = {"reference_M_exacte": {k_: disc[sname][k_] for k_ in ("auc_raw_logSigma", "auc_residual", "delta_auc_incremental")}}
        for T in Ts:
            counts = simulate_counts(M, T, next(sim_seeds))
            col = counts.sum(axis=1)
            unvisited = (col == 0)
            entry = {"fraction_colonnes_non_visitees_classe0": float(unvisited[y == 0].mean()),
                     "fraction_colonnes_non_visitees_classe1": float(unvisited[y == 1].mean()),
                     "par_alpha": {}}
            for a in alphas:
                est = batch_obs(laplace_estimate(counts, a))
                d = discrimination(est, y, seed, rng_boot, args.boot, with_ci=(a == 1e-2))
                keep = {k_: d[k_] for k_ in ("auc_raw_logSigma", "auc_residual", "auc_covariates_only",
                                             "auc_covariates_plus_logSigma", "delta_auc_incremental",
                                             "mean_logSigma_class0", "mean_logSigma_class1")}
                if a == 1e-2:
                    keep["ci95_auc_residual"] = d["ci95_auc_residual"]
                    keep["ci95_delta_auc"] = d["ci95_delta_auc"]
                entry["par_alpha"][f"alpha={a:g}"] = keep
                for k_ in ("auc_raw_logSigma", "auc_residual", "delta_auc_incremental"):
                    ci = keep.get({"auc_residual": "ci95_auc_residual", "delta_auc_incremental": "ci95_delta_auc"}.get(k_, ""), ["", ""])
                    rows.append(["C_T_fini", sname, k_, f"T={T}", f"alpha={a:g}", keep[k_], ci[0], ci[1]])
            finite["scenarios"][sname][f"T={T}"] = entry
    metrics["volet_C1_trajectoires_finies"] = finite

    # ---------------- Volet C2 : coarse-graining ----------------
    T_cg = 10000
    cg = {"T": T_cg, "alpha_principal": 1e-2,
          "partitions": {"aleatoire": "permutation aléatoire des 64 micro-états, blocs équilibrés de taille N/K (propre à chaque matrice)",
                         "rang_pi": "micro-états triés par probabilité stationnaire décroissante, K blocs contigus de rangs"},
          "note": "le processus macro observé n'est en général plus markovien ; Sigma_macro est l'analogue discret calculé sur la matrice de transition macro estimée à un pas",
          "scenarios": {}}
    for sname in stress_scen:
        M = scenario_matrices[sname]
        cg["scenarios"][sname] = {"reference_M_exacte": {k_: disc[sname][k_] for k_ in ("auc_raw_logSigma", "auc_residual", "delta_auc_incremental")}}
        for K in (8, 16):
            for mode in ("aleatoire", "rang_pi"):
                G = make_groups(M, K, mode, rng_c)
                counts = simulate_counts(M, T_cg, next(sim_seeds), G)
                unvisited = (counts.sum(axis=1) == 0)
                entry = {"fraction_macro_colonnes_non_visitees": float(unvisited.mean()), "par_alpha": {}}
                for a in (1e-2, 1e-1):
                    est = batch_obs(laplace_estimate(counts, a))
                    d = discrimination(est, y, seed, rng_boot, args.boot, with_ci=(a == 1e-2))
                    keep = {k_: d[k_] for k_ in ("auc_raw_logSigma", "auc_residual", "auc_covariates_only",
                                                 "auc_covariates_plus_logSigma", "delta_auc_incremental",
                                                 "mean_logSigma_class0", "mean_logSigma_class1")}
                    if a == 1e-2:
                        keep["ci95_auc_residual"] = d["ci95_auc_residual"]
                        keep["ci95_delta_auc"] = d["ci95_delta_auc"]
                    entry["par_alpha"][f"alpha={a:g}"] = keep
                    for k_ in ("auc_raw_logSigma", "auc_residual", "delta_auc_incremental"):
                        ci = keep.get({"auc_residual": "ci95_auc_residual", "delta_auc_incremental": "ci95_delta_auc"}.get(k_, ""), ["", ""])
                        rows.append(["C_coarse_graining", sname, k_, f"K={K}, {mode}, T={T_cg}", f"alpha={a:g}", keep[k_], ci[0], ci[1]])
                cg["scenarios"][sname][f"K={K}, {mode}"] = entry
    metrics["volet_C2_coarse_graining"] = cg

    metrics["runtime_seconds"] = None

    # ---------------- Figures ----------------
    make_figures(metrics)

    metrics["runtime_seconds"] = round(time.time() - t_start, 2)
    with open(RESULTS / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    with open(RESULTS / "summary_tables.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["volet", "scenario", "metrique", "condition", "lissage", "valeur", "ci95_bas", "ci95_haut"])
        for r in rows:
            w.writerow([("%.6f" % x if isinstance(x, float) else x) for x in r])
    print(json.dumps({"runtime_seconds": metrics["runtime_seconds"]}))


def make_figures(m):
    g = m["volet_A_grille"]
    # Figure 1 : eta2 + moyennes par cellule
    fig, axes = plt.subplots(1, 4, figsize=(18, 4.2))
    names = ["I_pred", "log_tau_median", "log_Sigma"]
    labels = ["I_pred", "log τ médian", "log Σ"]
    x = np.arange(3)
    wdt = 0.27
    axes[0].bar(x - wdt, [g["eta2"][n]["eps"] for n in names], wdt, label="η²(ε)", color="#3b7dd8")
    axes[0].bar(x, [g["eta2"][n]["gamma"] for n in names], wdt, label="η²(γ)", color="#d8633b")
    axes[0].bar(x + wdt, [g["eta2"][n]["interaction"] for n in names], wdt, label="η²(ε×γ)", color="#9a9a9a")
    for i, n in enumerate(names):
        axes[0].text(i - wdt, g["eta2"][n]["eps"] + 0.01, f'{g["eta2"][n]["eps"]:.3f}', ha="center", fontsize=8)
        axes[0].text(i, g["eta2"][n]["gamma"] + 0.01, f'{g["eta2"][n]["gamma"]:.3f}', ha="center", fontsize=8)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels)
    axes[0].set_ylim(0, 1.08)
    axes[0].set_ylabel("part de variance η²")
    axes[0].set_title(f'ANOVA à deux facteurs — {g["n_matrices"]} matrices, N=64')
    axes[0].legend(fontsize=8)
    eps = np.array(g["eps_values"])
    gam = np.array(g["gamma_values"])
    cmap = plt.cm.coolwarm
    for ax, n, lab in zip(axes[1:], names, labels):
        cm = np.array(g["cell_means"][n])
        for j in range(len(gam)):
            ax.plot(eps, cm[:, j], "o-", ms=3, color=cmap(j / (len(gam) - 1)), label=f"γ={gam[j]:+.1f}")
        ax.set_xscale("log")
        ax.axvline(g["eps_c_gamma0_theorique"], ls="--", color="k", lw=0.8)
        ax.set_xlabel("ε")
        ax.set_title(f"{lab} moyen par cellule")
    axes[1].legend(fontsize=6, ncol=2)
    fig.suptitle("EXP-0001 volet A — ensemble nul de Mosam & De Giuli (pointillés : ε_c(γ=0))")
    fig.tight_layout()
    fig.savefig(RESULTS / "eta2_grid.png", dpi=130)
    plt.close(fig)

    # Figure 2 : AUC par scénario
    d = m["volet_A_discrimination"]
    keys = list(SCENARIOS) + ["controle_factoriel_mixte"]
    fig, ax = plt.subplots(figsize=(11, 4.8))
    x = np.arange(len(keys))
    raw, res, dlt, lo, hi = [], [], [], [], []
    for k in keys:
        dd = d[k] if k != "controle_factoriel_mixte" else d[k]["etiquette_gamma"]
        raw.append(dd["auc_raw_logSigma"]); res.append(dd["auc_residual"]); dlt.append(dd["delta_auc_incremental"])
        lo.append(dd["auc_residual"] - dd["ci95_auc_residual"][0]); hi.append(dd["ci95_auc_residual"][1] - dd["auc_residual"])
    ax.bar(x - 0.27, raw, 0.26, label="AUC brute log Σ", color="#3b7dd8")
    ax.bar(x, res, 0.26, label="AUC résiduelle (résidus CV)", color="#d8633b", yerr=[lo, hi], capsize=3)
    ax.bar(x + 0.27, dlt, 0.26, label="ΔAUC incrémental", color="#4c9a4c")
    for i in range(len(keys)):
        ax.text(x[i], res[i] + 0.02, f"{res[i]:.3f}", ha="center", fontsize=8)
        ax.text(x[i] + 0.27, max(dlt[i], 0) + 0.02, f"{dlt[i]:.3f}", ha="center", fontsize=8)
    ax.axhline(0.5, color="k", lw=0.8, ls=":")
    ax.set_xticks(x)
    ax.set_xticklabels(["S1\nhétérogénéité\nseule", "S2\nasymétrie\nε=0.30", "S3\nasymétrie\nε=0.12", "S4\nmixte ε+γ\nalignés", "contrôle factoriel\nétiquette γ\n(ε et γ croisés)"], fontsize=8)
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("AUC (classe positive = 2e condition)")
    ax.set_title("EXP-0001 volet A — discrimination, M exacte, 300+300 matrices, CV stratifiée 5 plis")
    ax.legend(fontsize=8, loc="center right")
    fig.tight_layout()
    fig.savefig(RESULTS / "residual_auc_scenarios.png", dpi=130)
    plt.close(fig)

    # Figure 3 : stress tests
    f1 = m["volet_C1_trajectoires_finies"]
    f2 = m["volet_C2_coarse_graining"]
    scen = ["S1_heterogeneite_pure", "S2_asymetrie_loin_criticite", "S3_asymetrie_pres_criticite"]
    titles = {"S1_heterogeneite_pure": "S1 — hétérogénéité seule (ε)", "S2_asymetrie_loin_criticite": "S2 — asymétrie seule, ε=0.30",
              "S3_asymetrie_pres_criticite": "S3 — asymétrie seule, ε=0.12"}
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), sharey=True)
    for j, s in enumerate(scen):
        ax = axes[0, j]
        conds = ["M exacte"] + [f"T={T}" for T in (500, 2000, 10000)]
        raw = [f1["scenarios"][s]["reference_M_exacte"]["auc_raw_logSigma"]]
        res = [f1["scenarios"][s]["reference_M_exacte"]["auc_residual"]]
        for T in (500, 2000, 10000):
            e = f1["scenarios"][s][f"T={T}"]["par_alpha"]["alpha=0.01"]
            raw.append(e["auc_raw_logSigma"]); res.append(e["auc_residual"])
        xx = np.arange(len(conds))
        ax.bar(xx - 0.18, raw, 0.36, label="AUC brute", color="#3b7dd8")
        ax.bar(xx + 0.18, res, 0.36, label="AUC résiduelle", color="#d8633b")
        for i in range(len(conds)):
            ax.text(xx[i] + 0.18, res[i] + 0.015, f"{res[i]:.3f}", ha="center", fontsize=7)
        ax.set_xticks(xx); ax.set_xticklabels(conds, fontsize=8)
        ax.set_title(titles[s] + "\ntrajectoires finies (α=0.01)", fontsize=10)
        ax.axhline(0.5, color="k", lw=0.8, ls=":")
        ax = axes[1, j]
        conds = ["M exacte"] + [f"K={K}\n{mode}" for K in (8, 16) for mode in ("aleatoire", "rang_pi")]
        raw = [f2["scenarios"][s]["reference_M_exacte"]["auc_raw_logSigma"]]
        res = [f2["scenarios"][s]["reference_M_exacte"]["auc_residual"]]
        for K in (8, 16):
            for mode in ("aleatoire", "rang_pi"):
                e = f2["scenarios"][s][f"K={K}, {mode}"]["par_alpha"]["alpha=0.01"]
                raw.append(e["auc_raw_logSigma"]); res.append(e["auc_residual"])
        xx = np.arange(len(conds))
        ax.bar(xx - 0.18, raw, 0.36, label="AUC brute", color="#3b7dd8")
        ax.bar(xx + 0.18, res, 0.36, label="AUC résiduelle", color="#d8633b")
        for i in range(len(conds)):
            ax.text(xx[i] + 0.18, res[i] + 0.015, f"{res[i]:.3f}", ha="center", fontsize=7)
        ax.set_xticks(xx); ax.set_xticklabels(conds, fontsize=8)
        ax.set_title(f"coarse-graining N=64 → K (T={f2['T']}, α=0.01)", fontsize=10)
        ax.axhline(0.5, color="k", lw=0.8, ls=":")
    axes[0, 0].set_ylabel("AUC"); axes[1, 0].set_ylabel("AUC")
    axes[0, 0].legend(fontsize=8, loc="lower left")
    axes[0, 0].set_ylim(0, 1.1)
    fig.suptitle("EXP-0001 volet C — stress-tests : bruit d'estimation sur trajectoires finies et agrégation grossière")
    fig.tight_layout()
    fig.savefig(RESULTS / "finite_T_coarse_graining.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
