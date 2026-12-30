#!/usr/bin/env python3
"""EXP-0009 — signatures continues d'ordre 2/3 (area, third) vs production d'entropie discrète (HMM)
sur EEG ouvert OpenNeuro ds005620, éveil yeux fermés vs sédation au propofol, après résidualisation
de l'hétérogénéité. Analyse secondaire de données EEG réelles ouvertes.

Implémente le préenregistrement opérationnel (README section 6, commit antérieur à l'exécution).
Usage :
  python src/fetch_ds005620.py --out <dossier>
  python src/run_exp0009.py --data-dir <dossier> [--out results]
"""
import argparse, csv, hashlib, importlib.util, json, os, platform, subprocess, sys, time
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"
import warnings
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import scipy
from scipy import signal
from scipy.stats import rankdata
import sklearn
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
import hmmlearn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from fast_hmm import make_hmm, library

SUBJECTS = ["1010", "1016", "1017", "1022", "1024", "1033", "1036", "1045", "1046", "1054",
            "1055", "1057", "1060", "1061", "1062", "1064", "1067", "1068", "1071", "1074"]
CONDS = ["awake", "sed"]
FS0, FS = 5000, 250
WIN = 2500            # 10 s à 250 Hz
N_WIN = 12
N_SURR = 5
SEEDS_CV = [20261228, 20261229, 20261230]
SEED_BOOT = 20261231
SEED_SURR = 20261232
SEED_PERM = 20261233
SEED_HMM = 20261228
N_BOOT = 2000
N_PERM = 500
K_MAIN = 4
MEASURES = ["sigma_hmm", "area_norm", "area_signed", "third"]
COVARS = ["eps_hat", "surprise", "ipred", "dens", "log_tau_med", "ac1", "spec_slope", "rel_delta", "rel_alpha", "sum"]
MARKOV = ["sigma_hmm", "eps_hat", "surprise", "ipred", "dens", "log_tau_med"]


# ------------------------------------------------------------------ prétraitement
def filter_resample(x, channels):
    keep = [i for i, c in enumerate(channels) if c not in ("VEOG", "HEOG", "EMG")]
    assert len(keep) == 62, len(keep)
    x = x[:, keep].astype(np.float64)
    sos = signal.butter(4, [0.5, 45.0], btype="bandpass", fs=FS0, output="sos")
    x = signal.sosfiltfilt(sos, x, axis=0)
    x = signal.resample_poly(x, 1, FS0 // FS, axis=0)
    return x


def reference_windows(x, flatmask=None):
    if flatmask is None:
        flatmask = x.std(0) == 0
    x = x - x[:, ~flatmask].mean(1, keepdims=True)
    x = x[:N_WIN * WIN]
    w = x.reshape(N_WIN, WIN, -1)
    return w - w.mean(1, keepdims=True)


def iaaft_multivariate(X, rng, n_iter=20):
    """IAAFT multivarié, Schreiber & Schmitz (2000), section 4.6, équations 18-20.
    Conserve la distribution d'amplitude de chaque canal, son spectre approximatif
    et les différences de phase d'origine entre canaux."""
    T, C = X.shape
    F0 = np.fft.rfft(X, axis=0)
    amp = np.abs(F0)
    unit = np.divide(F0, amp, out=np.ones_like(F0), where=amp > 0)
    srt = np.sort(X, axis=0)
    ph0 = rng.uniform(0, 2 * np.pi, F0.shape[0]); ph0[0] = 0.0
    if T % 2 == 0:
        ph0[-1] = 0.0
    Y = np.fft.irfft(F0 * np.exp(1j * ph0)[:, None], n=T, axis=0)
    out = np.empty_like(Y)
    for _ in range(n_iter):
        F = np.fft.rfft(Y, axis=0)
        af = np.abs(F)
        u = np.divide(F, af, out=np.ones_like(F), where=af > 0)
        common = np.sum(u * np.conj(unit), axis=1, keepdims=True)
        ac = np.abs(common)
        common = np.divide(common, ac, out=np.ones_like(common), where=ac > 1e-15)
        S = amp * unit * common
        S[0] = F0[0].real
        if T % 2 == 0:
            S[-1] = F0[-1].real
        Y = np.fft.irfft(S, n=T, axis=0)
        order = np.argsort(Y, axis=0, kind="stable")
        np.put_along_axis(out, order, srt, axis=0)
        Y, out = out, Y
    return Y


def spectral_covars(w62):
    """w62 : (WIN, 62) après référence moyenne. Spectre de Welch moyen."""
    f, P = signal.welch(w62, fs=FS, nperseg=500, axis=0)
    Pm = P.mean(1)
    band = (f >= 1) & (f <= 40)
    slope = np.polyfit(np.log10(f[band]), np.log10(Pm[band] + 1e-30), 1)[0]
    tot = Pm[(f >= 1) & (f <= 45)].sum()
    rel_delta = Pm[(f >= 1) & (f < 4)].sum() / tot
    rel_alpha = Pm[(f >= 8) & (f <= 13)].sum() / tot
    return float(slope), float(rel_delta), float(rel_alpha)


# ------------------------------------------------------------------ signatures
def sig_descriptors(Z):
    """Z : (T, d). Produit de Chen vectorisé. Retourne area_norm, area_signed, third, sum."""
    dx = np.diff(Z, axis=0)
    x = Z[:-1] - Z[0]
    S2 = x.T @ dx + 0.5 * (dx.T @ dx)
    A = 0.5 * (S2 - S2.T)
    area_norm = float(np.sqrt((A ** 2).sum()))
    area_signed = float(np.triu(A, 1).sum())
    inc2 = x[:, :, None] * dx[:, None, :] + 0.5 * dx[:, :, None] * dx[:, None, :]
    S2b = np.cumsum(inc2, axis=0) - inc2
    d = Z.shape[1]
    S3 = (S2b.reshape(len(dx), d * d).T @ dx).reshape(d, d, d)
    S3 += 0.5 * np.einsum('ti,tj,tk->ijk', x, dx, dx, optimize=True)
    S3 += np.einsum('ti,tj,tk->ijk', dx, dx, dx, optimize=True) / 6.0
    third = float(np.sqrt((S3 ** 2).sum()))
    s = float(np.linalg.norm(dx, axis=1).sum())
    return area_norm, area_signed, third, s


# ------------------------------------------------------------------ HMM et observables markoviennes
def transition_matrix(states_list, K, alpha=0.5):
    C = np.zeros((K, K))   # C[b, a] : a -> b
    for st in states_list:
        st = np.asarray(st, dtype=np.int64)
        C += np.bincount(st[1:] * K + st[:-1], minlength=K * K).reshape(K, K)
    Cp = C + alpha
    return Cp / Cp.sum(axis=0, keepdims=True)


def stationary_flux(M):
    K = len(M)
    A = M - np.eye(K); A[-1, :] = 1.0
    rhs = np.zeros(K); rhs[-1] = 1.0
    pi = np.linalg.solve(A, rhs)
    pi = np.clip(pi / pi.sum(), 0, None)
    return pi, M * pi[None, :]


def markov_observables(states_list, K, alpha=0.5):
    M = transition_matrix(states_list, K, alpha)
    pi, F = stationary_flux(M)
    with np.errstate(divide="ignore", invalid="ignore"):
        lr = np.log(F) - np.log(F.T)
    lr[~np.isfinite(lr)] = 0.0
    sigma = 0.5 * float(np.sum((F - F.T) * lr))
    lp = np.where(pi > 0, np.log(np.where(pi > 0, pi, 1.0)), 0.0)
    lm = np.where(M > 0, np.log(np.where(M > 0, M, 1.0)), 0.0)
    h_pi = -float(np.sum(pi * lp))
    h_d = -float(np.sum(pi[None, :] * M * lm))
    w = np.linalg.eigvals(M)
    mods = np.sort(np.abs(w))[::-1][1:]
    tau = -1.0 / np.log(np.clip(mods, 1e-300, 1.0 - 1e-15))
    off = ~np.eye(K, dtype=bool)
    logm = np.log(M[off]); logm = logm[np.isfinite(logm)]
    return dict(sigma_hmm=sigma, eps_hat=float(np.var(logm)), surprise=h_d, ipred=h_pi - h_d,
                dens=1.0 - float(np.sum(pi * np.diag(M))), log_tau_med=float(np.log(np.median(tau))))


def signed_flow_reversal(states, K):
    """Σ est >= 0 par définition. Pour contrôler le signe, on projette l'asymétrie des flux
    sur la direction des flux d'origine, en renversant la même séquence décodée
    (mêmes états, donc même base)."""
    _, F = stationary_flux(transition_matrix(states, K))
    rev = [st[::-1] for st in states]
    _, R = stationary_flux(transition_matrix(rev, K))
    with np.errstate(divide="ignore", invalid="ignore"):
        L = np.log(F) - np.log(F.T)
    L[~np.isfinite(L)] = 0
    q0 = 0.5 * float(np.sum((F - F.T) * L))
    q1 = 0.5 * float(np.sum((R - R.T) * L))
    return q0, q1


def fit_hmm_states(Zwins, K, seed=SEED_HMM):
    X = np.concatenate(Zwins, axis=0)
    lengths = [len(z) for z in Zwins]
    best = None
    failed = 0
    for i in range(3):
        m = make_hmm(n_components=K, covariance_type="diag", n_iter=100, random_state=seed + i, tol=1e-3)
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=UserWarning, module="hmmlearn.*")
                warnings.filterwarnings("ignore", category=RuntimeWarning, module="hmmlearn.*")
                m.fit(X, lengths)
                ll = m.score(X, lengths)
        except Exception as e:
            failed += 1
            print(f"échec ajustement HMM K={K}, init={i}: {type(e).__name__}: {e}", flush=True)
            continue
        if not np.isfinite(ll):
            failed += 1
            continue
        if best is None or ll > best[0]:
            best = (ll, m)
    if best is None:
        raise RuntimeError(f"Tous les ajustements HMM ont échoué (K={K})")
    m = best[1]
    return [m.predict(z) for z in Zwins], failed, int(m.monitor_.iter)


# ------------------------------------------------------------------ auto-tests
def self_test():
    refpath = os.path.join(HERE, "..", "..", "EXP-0008-signatures-ordre-duree-subjective", "src", "run_exp0008.py")
    spec = importlib.util.spec_from_file_location("exp0008_reference", refpath)
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)
    sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]], dtype=float)
    an, asg, th, s = sig_descriptors(sq)
    assert abs(abs(asg) - 1.0) < 1e-12, asg
    sq_signed = abs(asg)
    rng = np.random.default_rng(0)
    maxerr = 0.0
    for _ in range(10):
        Z = np.cumsum(rng.normal(size=(40, 4)), axis=0)
        an, asg, th, s = sig_descriptors(Z)
        expected = ref.sig_descriptors(Z)
        maxerr = max(maxerr, *[float(abs(a - b)) for a, b in zip((an, asg, th, s), expected)])
        S1, S2, S3 = ref.sig_reference(Z)
        A = 0.5 * (S2 - S2.T)
        maxerr = max(maxerr, abs(an - np.sqrt((A ** 2).sum())), abs(asg - np.triu(A, 1).sum()),
                     abs(th - np.sqrt((S3 ** 2).sum())))
        dx = np.diff(Z, axis=0)
        Zp = np.vstack([Z[0], Z[0] + np.cumsum(dx[rng.permutation(len(dx))], axis=0)])
        assert abs(sig_descriptors(Zp)[3] - s) < 1e-9
        Zr = Z[::-1]
        an_r, asg_r, th_r, s_r = sig_descriptors(Zr)
        assert abs(asg_r + asg) < 1e-9 and abs(an_r - an) < 1e-9
    assert maxerr < 1e-8, maxerr
    T = 200000
    def ring(p_plus, p_minus, p_stay):
        u = rng.random(T); st = np.zeros(T, dtype=int)
        for t in range(1, T):
            if u[t] < p_plus: st[t] = (st[t - 1] + 1) % 3
            elif u[t] < p_plus + p_minus: st[t] = (st[t - 1] - 1) % 3
            else: st[t] = st[t - 1]
        return st
    s_asym = markov_observables([ring(0.8, 0.1, 0.1)], 3, alpha=0.5)["sigma_hmm"]
    s_rev = markov_observables([ring(0.2, 0.2, 0.6)], 3, alpha=0.5)["sigma_hmm"]
    assert s_asym > 0.1 and s_rev < 1e-3, (s_asym, s_rev)

    # équivalence numérique de l'étape E accélérée et de hmmlearn natif
    from hmmlearn.hmm import GaussianHMM
    Zc = rng.normal(size=(1200, 6))
    Zc[600:] += 1.5
    stats = []
    models = []
    for kind in (0, 1):
        kw = dict(n_components=4, covariance_type="diag", n_iter=5, random_state=SEED_HMM, tol=1e-3)
        m = GaussianHMM(**kw) if kind == 0 else make_hmm(**kw)
        m.fit(Zc, [600, 600])
        models.append(m)
    diff_ll = abs(float(models[0].score(Zc, [600, 600]) - models[1].score(Zc, [600, 600])))
    diff_states = int(np.sum(models[0].predict(Zc) != models[1].predict(Zc)))
    assert diff_ll < 1e-5 and diff_states == 0, (diff_ll, diff_states)
    return dict(square_area_abs=float(sq_signed), max_abs_err_vs_chen=float(maxerr),
                reference="EXP-0008 src/run_exp0008.py", sum_increment_permutation_invariant=True,
                sigma_ring_asymmetric=float(s_asym), sigma_ring_reversible=float(s_rev),
                hmm_native_vs_fast_abs_loglik_diff=diff_ll, hmm_native_vs_fast_state_differences=diff_states)


# ------------------------------------------------------------------ préparation des enregistrements
RECS = []


def _load_subject(args):
    si, data_dir, entries, want_surr = args
    s = SUBJECTS[si]
    out = []
    for ci, c in enumerate(CONDS):
        r = entries[c]
        x = np.load(os.path.join(data_dir, f"sub-{s}_{c}.npy"))
        assert hashlib.sha256(memoryview(np.ascontiguousarray(x)).cast("B")).hexdigest() == r["sha256_window"]
        xf = filter_resample(x, r["channels"])
        del x
        flatmask = xf.std(0) == 0
        W = reference_windows(xf, flatmask)
        surr = []
        qc = []
        if want_surr:
            idx = 2 * si + ci
            rng = np.random.default_rng(SEED_SURR + idx)
            for k in range(N_SURR):
                Y = iaaft_multivariate(xf, rng)
                same_dist = bool(np.array_equal(np.sort(Y, axis=0), np.sort(xf, axis=0)))
                fx = np.fft.rfft(xf, axis=0); fy = np.fft.rfft(Y, axis=0)
                ax, ay = np.abs(fx), np.abs(fy)
                corr = float(np.corrcoef(np.log(ax[1:] + 1e-12).ravel(), np.log(ay[1:] + 1e-12).ravel())[0, 1])
                cx = np.corrcoef(xf, rowvar=False); cy = np.corrcoef(Y, rowvar=False)
                iu = np.triu_indices(xf.shape[1], 1)
                diff = cx[iu] - cy[iu]
                qc.append(dict(logspectrum_corr=corr, spectral_relative_error=float(np.linalg.norm(ay-ax)/np.linalg.norm(ax)),
                               crosschannel_corr_rmse=float(np.sqrt(np.nanmean(diff**2))),
                               exact_amplitude_distribution=same_dist))
                surr.append(reference_windows(Y, flatmask).astype(np.float32))
        out.append(dict(subject=f"sub-{s}", si=si, cond=c, y=1 if c == "awake" else 0,
                        W=W, SURR=surr, qc=qc,
                        flat=[ch for ch, fl in zip([ch for ch in r["channels"] if ch not in ("VEOG","HEOG","EMG")], flatmask) if fl]))
        del xf
    scale = float(out[0]["W"].std())
    for r in out:
        r["W"] /= scale
    if want_surr:
        for k in range(N_SURR):
            ss = float(out[0]["SURR"][k].astype(np.float64).std())
            for r in out:
                r["SURR"][k] = (r["SURR"][k].astype(np.float64) / ss).astype(np.float32)
    for r in out:
        r["spectral"] = {}
        r["spectral"][-1] = [float(v) for v in np.median([spectral_covars(w) for w in r["W"]], axis=0)]
        r["spectral"][-2] = [float(v) for v in np.median(
            [spectral_covars(w[::-1]) for w in r["W"]], axis=0)]
        for k, Y in enumerate(r["SURR"]):
            r["spectral"][k] = [float(v) for v in np.median([spectral_covars(w.astype(np.float64)) for w in Y], axis=0)]
    return si, out


def load_all(data_dir, workers):
    man = json.load(open(os.path.join(data_dir, "manifest.json")))
    entries = {(r["subject"], r["cond"]): r for r in man["records"]}
    jobs = []
    for si, s in enumerate(SUBJECTS):
        jobs.append((si, data_dir, {c: entries[(f"sub-{s}", c)] for c in CONDS}, True))
    recs = []
    ctx = mp.get_context("fork")
    with ProcessPoolExecutor(workers, mp_context=ctx) as ex:
        for si, out in ex.map(_load_subject, jobs):
            recs.extend(out)
            print("  prétraitement et substituts", SUBJECTS[si], time.strftime("%H:%M:%S"), flush=True)
    return recs, man


# ------------------------------------------------------------------ projection et descripteurs
class Proj:
    def __init__(self, comp, mean):
        self.comp, self.mean = comp, mean
    def __call__(self, W):
        return (np.asarray(W, dtype=np.float64) - self.mean) @ self.comp.T
    def first(self, n):
        return Proj(self.comp[:n], self.mean)


def get_series(i, kind, k=0):
    r = RECS[i]
    if kind == "real":
        return r["W"]
    if kind == "surr":
        return r["SURR"][k]
    if kind == "rev":
        return r["W"][:, ::-1, :]
    raise ValueError(kind)


def fit_pca(train, kind="real", k=0, n_comp=8):
    # PCA exacte via la matrice de covariance des participants d'apprentissage.
    count = 0
    total = np.zeros(62)
    for i in train:
        X = get_series(i, kind, k).reshape(-1, 62).astype(np.float64, copy=False)
        count += len(X); total += X.sum(0)
    mean = total / count
    cov = np.zeros((62, 62))
    for i in train:
        X = get_series(i, kind, k).reshape(-1, 62).astype(np.float64, copy=False) - mean
        cov += X.T @ X
    cov /= count - 1
    vals, vecs = np.linalg.eigh(cov)
    order = np.argsort(vals)[::-1][:n_comp]
    comp = vecs[:, order].T.copy()
    for c in comp:
        if c[np.argmax(np.abs(c))] < 0:
            c *= -1
    return Proj(comp, mean)


def window_descriptors(Z):
    an, asg, th, s = sig_descriptors(Z)
    a = Z[:-10] - Z[:-10].mean(0); b = Z[10:] - Z[10:].mean(0)
    ac = np.sum(a * b, 0) / np.sqrt(np.sum(a * a, 0) * np.sum(b * b, 0) + 1e-30)
    return dict(area_norm=an, area_signed=asg, third=th, sum=s, ac1=float(ac.mean()))


def _feat_job(args):
    kind, k, i, proj, Ks = args
    W = get_series(i, kind, k)
    Zw = [proj(W[j]) for j in range(N_WIN)]
    wd = [window_descriptors(Z) for Z in Zw]
    out = {key: float(np.median([d[key] for d in wd])) for key in ["area_norm", "area_signed", "third", "sum", "ac1"]}
    spectral = RECS[i]["spectral"][k if kind == "surr" else (-2 if kind == "rev" else -1)]
    out["spec_slope"], out["rel_delta"], out["rel_alpha"] = spectral
    for K in Ks:
        states, failed, iterations = fit_hmm_states(Zw, K)
        mo = markov_observables(states, K)
        for key, v in mo.items():
            out[f"{key}_K{K}"] = v
        out[f"hmm_failed_K{K}"] = failed
        out[f"hmm_iterations_K{K}"] = iterations
        if kind == "real" and K == K_MAIN and proj.comp.shape[0] == 6:
            q0, q1 = signed_flow_reversal(states, K)
            out["flow_signed_original"] = q0
            out["flow_signed_reversed_sequence"] = q1
    for key in MARKOV:
        out[key] = out[f"{key}_K{K_MAIN}"]
    for key, v in out.items():
        if not np.isfinite(v):
            raise FloatingPointError(f"descripteur non fini {key}, enregistrement {i}, {kind}")
    return out


# ------------------------------------------------------------------ évaluation
_FOLDS = {}


def grouped_folds(subj, y, seed, n_splits=5):
    key = (seed, n_splits, len(y))
    if key not in _FOLDS:
        sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        folds = list(sgkf.split(np.zeros(len(y)), y, groups=subj))
        for tr, te in folds:
            assert not set(subj[tr]) & set(subj[te])
        _FOLDS[key] = folds
    return _FOLDS[key]


def auc(y, s):
    y = np.asarray(y)
    ranks = rankdata(s)
    p = y == 1
    n1 = int(p.sum()); n0 = len(y) - n1
    return float((ranks[p].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def cv_eval(Ff, y, subj, measure, seed, covars=COVARS, base=None):
    """Ff : une table de descripteurs par pli, tous les enregistrements étant projetés
    par la PCA apprise sur les participants d'apprentissage de ce pli."""
    res = np.zeros(len(y)); s_c = np.zeros(len(y)); s_cm = np.zeros(len(y)); s_m = np.zeros(len(y))
    raw = np.zeros(len(y)); unoriented = np.zeros(len(y))
    orientations = []
    for fi, (tr, te) in enumerate(grouped_folds(subj, y, seed)):
        F = Ff[fi]
        m0 = F[measure]
        C = np.column_stack([F[c] for c in covars])
        sgn = 1.0
        if measure == "area_signed":
            d = m0[tr][y[tr] == 1].mean() - m0[tr][y[tr] == 0].mean()
            sgn = 1.0 if d >= 0 else -1.0
        orientations.append(sgn)
        m = sgn * m0
        raw[te] = m[te]
        unoriented[te] = m0[te]
        lr = LinearRegression().fit(C[tr], m[tr])
        res[te] = m[te] - lr.predict(C[te])
        models = [(0, C, s_c), (1, np.column_stack([C, m]), s_cm), (2, m[:, None], s_m)]
        for which, X, store in models:
            if which == 0 and base is not None and fi in base:
                store[te] = base[fi]
                continue
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-12
            lg = LogisticRegression(max_iter=5000).fit((X[tr] - mu) / sd, y[tr])
            store[te] = lg.decision_function((X[te] - mu) / sd)
            if which == 0 and base is not None:
                base[fi] = store[te].copy()
    return dict(res=res, s_c=s_c, s_cm=s_cm, s_m=s_m, raw=raw, raw_unoriented=unoriented,
                orientations=orientations)


def boot_indices(subj, rng):
    us = np.unique(subj)
    pick = rng.choice(us, len(us))
    return np.concatenate([np.where(subj == p)[0] for p in pick])


def bootstrap_draws(subj):
    rng = np.random.default_rng(SEED_BOOT)
    return [boot_indices(subj, rng) for _ in range(N_BOOT)]


BOOT = None


def interval(v):
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 95 + 2.5))]


def summarize(y, subj, ev, measure, with_ci=True):
    out = dict(auc_raw=auc(y, ev["raw"]),
               auc_raw_unoriented=auc(y, ev["raw_unoriented"]),
               auc_residual=auc(y, ev["res"]),
               auc_covariates_only=auc(y, ev["s_c"]),
               auc_covariates_plus_measure=auc(y, ev["s_cm"]),
               auc_measure_logistic=auc(y, ev["s_m"]))
    out["delta_auc_incremental"] = out["auc_covariates_plus_measure"] - out["auc_covariates_only"]
    if measure == "area_signed":
        out["auc_raw_max_unoriented"] = max(out["auc_raw_unoriented"], 1 - out["auc_raw_unoriented"])
    if with_ci:
        global BOOT
        if BOOT is None:
            BOOT = bootstrap_draws(subj)
        B = {k: [] for k in ["raw", "unoriented", "res", "delta", "c", "cm"]}
        for ii in BOOT:
            yy = y[ii]
            c = auc(yy, ev["s_c"][ii]); cm = auc(yy, ev["s_cm"][ii])
            B["raw"].append(auc(yy, ev["raw"][ii]))
            B["unoriented"].append(auc(yy, ev["raw_unoriented"][ii]))
            B["res"].append(auc(yy, ev["res"][ii]))
            B["c"].append(c); B["cm"].append(cm); B["delta"].append(cm-c)
        out.update(ci95_auc_raw=interval(B["raw"]), ci95_auc_raw_unoriented=interval(B["unoriented"]),
                   ci95_auc_residual=interval(B["res"]), ci95_auc_covariates_only=interval(B["c"]),
                   ci95_auc_covariates_plus_measure=interval(B["cm"]), ci95_delta_auc=interval(B["delta"]))
    return out


def verdict_measure(s):
    d = s["delta_auc_incremental"]
    if d < 0.03:
        return "hétérogénéité d'abord"
    if d >= 0.10 and s["n_repetitions_delta_ge_0.10"] >= 2 and s["ci95_delta_auc"][0] > 0:
        return "asymétrie propre"
    return "non concluant"


def evaluate_all(feats, recs, measures=MEASURES, with_ci=True):
    subj = np.array([r["si"] for r in recs]); y = np.array([r["y"] for r in recs])
    out, store = {}, {}
    bases = {seed: {} for seed in SEEDS_CV}
    for meas in measures:
        evs = []
        for seed in SEEDS_CV:
            evs.append(cv_eval(feats[seed], y, subj, meas, seed, base=bases[seed]))
        keys = ["res", "s_c", "s_cm", "s_m", "raw", "raw_unoriented"]
        avg = {k: np.mean([e[k] for e in evs], axis=0) for k in keys}
        s = summarize(y, subj, avg, meas, with_ci=with_ci)
        reps = [float(auc(y, e["s_cm"]) - auc(y, e["s_c"])) for e in evs]
        s["delta_auc_by_repetition"] = reps
        s["auc_residual_by_repetition"] = [auc(y, e["res"]) for e in evs]
        s["auc_raw_by_repetition"] = [auc(y, e["raw"]) for e in evs]
        s["n_repetitions_delta_ge_0.10"] = int(sum(r >= 0.10 for r in reps))
        s["verdict"] = verdict_measure(s) if with_ci else None
        if meas == "area_signed":
            s["training_orientations"] = {str(seed): e["orientations"] for seed, e in zip(SEEDS_CV, evs)}
        out[meas] = s
        store[meas] = avg
    return out, store


def select_k(feats, K):
    out = {}
    for seed in SEEDS_CV:
        out[seed] = []
        for F in feats[seed]:
            G = dict(F)
            for key in MARKOV:
                G[key] = F[f"{key}_K{K}"]
            out[seed].append(G)
    return out


PERM_DATA = None


def _perm_job(yp):
    Ff, subj, _ = PERM_DATA
    sc = {m: [] for m in MEASURES}
    scm = {m: [] for m in MEASURES}
    for seed in SEEDS_CV:
        base = {}
        for m in MEASURES:
            ev = cv_eval(Ff[seed], yp, subj, m, seed, base=base)
            sc[m].append(ev["s_c"]); scm[m].append(ev["s_cm"])
    return {m: auc(yp, np.mean(scm[m], axis=0)) - auc(yp, np.mean(sc[m], axis=0)) for m in MEASURES}


def write_csv(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    global RECS, PERM_DATA, BOOT
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "results"))
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--resume", action="store_true", help="reprendre les descripteurs intermédiaires hors dépôt")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    library()
    st = self_test()
    print("auto-tests", st, flush=True)

    src_hashes = {fn: hashlib.sha256(open(os.path.join(HERE, fn), "rb").read()).hexdigest()
                  for fn in sorted(os.listdir(HERE)) if fn.endswith((".py", ".c"))}
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    except Exception:
        commit = None

    recs, man = load_all(a.data_dir, a.workers)
    RECS = recs
    n = len(recs)
    subj = np.array([r["si"] for r in recs]); y = np.array([r["y"] for r in recs])
    flats = [dict(subject=r["subject"], condition=r["cond"], channels=r["flat"]) for r in recs if r["flat"]]
    print(f"{n} enregistrements, canaux plats : {flats} ({time.time()-t0:.0f} s)", flush=True)

    ckdir = os.path.join(a.data_dir, "checkpoints_exp0009")
    os.makedirs(ckdir, exist_ok=True)
    import pickle
    ctx = mp.get_context("fork")

    def run_pipeline(pool, name, kind, ks, n_comp, Ks, pca_cache=None):
        path = os.path.join(ckdir, name + ".pkl")
        fingerprint = dict(src=src_hashes, data=[r["sha256_window"] for r in man["records"]])
        if a.resume and os.path.exists(path):
            with open(path, "rb") as fh:
                saved = pickle.load(fh)
            if saved["fingerprint"] == fingerprint:
                print("reprise", name, flush=True)
                return saved["feats"]
            raise RuntimeError(f"point de reprise incompatible : {path}")
        print("pipeline", name, f"({time.time()-t0:.0f} s)", flush=True)
        feats = {seed: [] for seed in SEEDS_CV}
        pkind = "real" if kind == "rev" else kind
        for seed in SEEDS_CV:
            folds = grouped_folds(subj, y, seed)
            for k in ks:
                perfold = []
                for fi, (tr, te) in enumerate(folds):
                    key = (seed, fi, pkind, k)
                    if pca_cache is not None and key in pca_cache:
                        proj = pca_cache[key]
                    else:
                        proj = fit_pca(tr, pkind, k, 8 if pkind == "real" else 6)
                        if pca_cache is not None:
                            pca_cache[key] = proj
                    proj = proj.first(n_comp)
                    jobs = [(kind, k, i, proj, Ks) for i in range(n)]
                    res = list(pool.map(_feat_job, jobs, chunksize=1))
                    perfold.append({key2: np.array([f[key2] for f in res], dtype=float) for key2 in res[0]})
                feats[seed].append(perfold)
            print(f"  {name} répétition {seed} terminée ({time.time()-t0:.0f} s)", flush=True)
        with open(path + ".tmp", "wb") as fh:
            pickle.dump(dict(fingerprint=fingerprint, feats=feats), fh)
        os.replace(path + ".tmp", path)
        return feats

    pca_cache = {}
    with ProcessPoolExecutor(a.workers, mp_context=ctx) as pool:
        main_all = run_pipeline(pool, "main", "real", [0], 6, (3, 4, 6), pca_cache)
        rev_all = run_pipeline(pool, "reversal", "rev", [0], 6, (4,), pca_cache)
        p4_all = run_pipeline(pool, "pca4", "real", [0], 4, (4,), pca_cache)
        p8_all = run_pipeline(pool, "pca8", "real", [0], 8, (4,), pca_cache)
        su_all = run_pipeline(pool, "surrogates", "surr", list(range(N_SURR)), 6, (4,), pca_cache)

    first = lambda ff, k=0: {seed: ff[seed][k] for seed in SEEDS_CV}
    feats = first(main_all)
    feat_r = first(rev_all)

    import importlib.metadata
    versions = {"python": platform.python_version()}
    for pkg in ["numpy", "scipy", "scikit-learn", "hmmlearn", "joblib", "threadpoolctl", "matplotlib"]:
        versions[pkg] = importlib.metadata.version(pkg)
    results = dict(
        data_nature="données EEG réelles ouvertes, analyse secondaire",
        dataset="OpenNeuro ds005620 v1.0.0",
        git_commit_at_run=commit, source_sha256=src_hashes,
        self_test=st, flat_channels=flats, n_records=n, n_participants=len(SUBJECTS),
        versions=versions,
        hmm_engine="hmmlearn GaussianHMM, étape E accélérée (C)" if library() is not None else "hmmlearn GaussianHMM natif",
        seeds=dict(cv=SEEDS_CV, boot=SEED_BOOT, surrogate=SEED_SURR, perm=SEED_PERM, hmm=SEED_HMM),
        n_bootstrap=N_BOOT, n_permutations=N_PERM, n_surrogates=N_SURR)

    print("évaluation", flush=True)
    main_res, store = evaluate_all(feats, recs)
    results["main"] = main_res
    vs = [main_res[m]["verdict"] for m in MEASURES]
    results["global_verdict"] = ("asymétrie propre" if "asymétrie propre" in vs else
                                 "hétérogénéité d'abord" if all(v == "hétérogénéité d'abord" for v in vs) else "non concluant")
    print(json.dumps(main_res, ensure_ascii=False), flush=True)

    results["sensitivity_sigma_K"] = {}
    results["sensitivity_K_all_measures"] = {}
    for K in (3, 6):
        rr, _ = evaluate_all(select_k(feats, K), recs)
        results["sensitivity_sigma_K"][f"K{K}"] = rr["sigma_hmm"]
        results["sensitivity_K_all_measures"][f"K{K}"] = rr
    results["sensitivity_pca"] = {}
    for nc, ff in ((4, p4_all), (8, p8_all)):
        rr, _ = evaluate_all(first(ff), recs)
        results["sensitivity_pca"][f"pca{nc}"] = rr

    print("contrôles N1 N2", f"({time.time()-t0:.0f} s)", flush=True)
    surr = {m: dict(auc_raw=[], auc_raw_unoriented=[], auc_residual=[], auc_covariates_only=[], delta=[]) for m in MEASURES}
    for k in range(N_SURR):
        rr, _ = evaluate_all(first(su_all, k), recs, with_ci=False)
        for m in MEASURES:
            for key, src in [("auc_raw","auc_raw"),("auc_raw_unoriented","auc_raw_unoriented"),
                             ("auc_residual","auc_residual"),("auc_covariates_only","auc_covariates_only"),
                             ("delta","delta_auc_incremental")]:
                surr[m][key].append(float(rr[m][src]))
    results["surrogates_iaaft"] = {
        m: {kk: dict(values=vv, mean=float(np.mean(vv)), min=float(np.min(vv)), max=float(np.max(vv)))
            for kk, vv in d.items()} for m, d in surr.items()}
    qrows = []
    for r in recs:
        for k, q in enumerate(r["qc"]):
            qrows.append(dict(subject=r["subject"], condition=r["cond"], surrogate=k+1, **q))
    results["surrogate_quality"] = dict(
        logspectrum_corr_median=float(np.median([q["logspectrum_corr"] for q in qrows])),
        spectral_relative_error_median=float(np.median([q["spectral_relative_error"] for q in qrows])),
        spectral_relative_error_max=float(np.max([q["spectral_relative_error"] for q in qrows])),
        crosschannel_corr_rmse_median=float(np.median([q["crosschannel_corr_rmse"] for q in qrows])),
        crosschannel_corr_rmse_max=float(np.max([q["crosschannel_corr_rmse"] for q in qrows])),
        exact_amplitude_distributions=int(sum(q["exact_amplitude_distribution"] for q in qrows)),
        n_surrogate_recordings=len(qrows))

    rr, store_r = evaluate_all(feat_r, recs)
    results["time_reversal"] = rr

    def heldout(ff, seed):
        F = ff[seed]
        out = {key: np.zeros(n) for key in F[0]}
        for fi, (tr, te) in enumerate(grouped_folds(subj, y, seed)):
            for key in F[fi]:
                out[key][te] = F[fi][key][te]
        return out

    H = {seed: heldout(feats, seed) for seed in SEEDS_CV}
    HR = {seed: heldout(feat_r, seed) for seed in SEEDS_CV}
    checks = {}
    for seed in SEEDS_CV:
        F0, F1 = H[seed], HR[seed]
        d = dict(
            corr_area_signed_original_vs_reversed=float(np.corrcoef(F0["area_signed"], F1["area_signed"])[0, 1]),
            n_area_signed_sign_flipped=int(np.sum(F0["area_signed"] * F1["area_signed"] < 0)),
            max_area_signed_antisymmetry_error_over_area_norm=float(np.max(
                np.abs(F0["area_signed"] + F1["area_signed"]) / np.maximum(F0["area_norm"], 1e-30))),
            max_rel_change_area_norm=float(np.max(np.abs(F0["area_norm"]-F1["area_norm"]) / np.maximum(np.abs(F0["area_norm"]),1e-30))),
            median_rel_change_area_norm=float(np.median(np.abs(F0["area_norm"]-F1["area_norm"]) / np.maximum(np.abs(F0["area_norm"]),1e-30))),
            max_rel_change_third=float(np.max(np.abs(F0["third"]-F1["third"]) / np.maximum(np.abs(F0["third"]),1e-30))),
            median_rel_change_third=float(np.median(np.abs(F0["third"]-F1["third"]) / np.maximum(np.abs(F0["third"]),1e-30))),
            n_flow_signed_reversed_negative=int(np.sum(F0["flow_signed_reversed_sequence"] < 0)),
            median_flow_signed_original=float(np.median(F0["flow_signed_original"])),
            median_flow_signed_reversed_sequence=float(np.median(F0["flow_signed_reversed_sequence"])),
            corr_sigma_original_vs_reversed_eeg=float(np.corrcoef(F0["sigma_hmm"], F1["sigma_hmm"])[0, 1]),
            median_abs_diff_sigma_original_vs_reversed_eeg=float(np.median(np.abs(F0["sigma_hmm"]-F1["sigma_hmm"]))))
        checks[str(seed)] = d
    results["time_reversal_checks"] = checks

    print("permutations N3", f"({time.time()-t0:.0f} s)", flush=True)
    rng = np.random.default_rng(SEED_PERM)
    labels = []
    for p in range(N_PERM):
        flip = rng.random(len(SUBJECTS)) < 0.5
        yp = y.copy()
        yp[flip[subj]] = 1 - yp[flip[subj]]
        labels.append(yp)
    PERM_DATA = (feats, subj, y)
    # libère la mémoire des signaux avant de créer les processus de permutation
    for r in recs:
        r["W"] = None
        r["SURR"] = None
        perm = {m: [] for m in MEASURES}
    with ProcessPoolExecutor(a.workers, mp_context=ctx) as pool:
        for p, values in enumerate(pool.map(_perm_job, labels, chunksize=2)):
            for m in MEASURES:
                perm[m].append(values[m])
            if (p+1) % 50 == 0:
                print(f"  permutations {p+1}/{N_PERM} ({time.time()-t0:.0f} s)", flush=True)
    results["label_permutations"] = {}
    for m in MEASURES:
        count = int(np.sum(np.array(perm[m]) >= main_res[m]["delta_auc_incremental"]))
        results["label_permutations"][m] = dict(
            p_value=float(count / N_PERM), count_ge_observed=count,
            p_value_plus_one_supplementary=float((count + 1) / (N_PERM + 1)),
            perm_mean=float(np.mean(perm[m])), perm_p95=float(np.percentile(perm[m], 95)))

    if BOOT is None:
        BOOT = bootstrap_draws(subj)
    comps = {}
    pairs = [("area_norm", "sigma_hmm"), ("third", "sigma_hmm"), ("third", "area_norm"),
             ("area_signed", "sigma_hmm"), ("area_signed", "area_norm"), ("third", "area_signed")]
    for a_, b_ in pairs:
        bd, br = [], []
        for ii in BOOT:
            yy = y[ii]
            sa, sb = store[a_], store[b_]
            da = auc(yy, sa["s_cm"][ii]) - auc(yy, sa["s_c"][ii])
            db = auc(yy, sb["s_cm"][ii]) - auc(yy, sb["s_c"][ii])
            bd.append(da-db)
            br.append(auc(yy, sa["res"][ii]) - auc(yy, sb["res"][ii]))
        comps[f"{a_}_minus_{b_}"] = dict(
            diff_delta_auc=float(main_res[a_]["delta_auc_incremental"] - main_res[b_]["delta_auc_incremental"]),
            ci95_diff_delta_auc=interval(bd),
            diff_auc_residual=float(main_res[a_]["auc_residual"] - main_res[b_]["auc_residual"]),
            ci95_diff_auc_residual=interval(br))
    results["comparisons"] = comps

    F0 = H[SEEDS_CV[0]]
    results["descriptor_summary_rep1"] = {
        k: dict(median_awake=float(np.median(F0[k][y == 1])), median_sed=float(np.median(F0[k][y == 0])),
                auc_raw_unoriented=auc(y, F0[k])) for k in MEASURES + COVARS}

    # diagnostics HMM sur tous les ajustements
    diag = {}
    for name, ff in [("main",main_all),("reversal",rev_all),("pca4",p4_all),("pca8",p8_all),("surrogates",su_all)]:
        dd = {}
        for K in (3,4,6):
            key=f"hmm_iterations_K{K}"
            vals=[]; failed=0
            for seed in SEEDS_CV:
                for series in ff[seed]:
                    for F in series:
                        if key in F:
                            vals.extend(F[key].tolist()); failed += int(F[f"hmm_failed_K{K}"].sum())
            if vals:
                dd[f"K{K}"]=dict(n_selected_models=len(vals), median_iterations=float(np.median(vals)),
                                  n_reached_100_iterations=int(sum(v>=100 for v in vals)), failed_initializations=failed)
        diag[name]=dd
    results["hmm_diagnostics"] = diag
    results["runtime_s"] = time.time() - t0

    # ---- sorties ----
    rows=[]
    for dataset, ff in [("real",main_all),("reversed",rev_all),("pca4",p4_all),("pca8",p8_all),("surrogate",su_all)]:
        for seed in SEEDS_CV:
            for k, series in enumerate(ff[seed]):
                for fi,(tr,te) in enumerate(grouped_folds(subj,y,seed)):
                    F=series[fi]
                    for i in range(n):
                        rows.append(dict(dataset=dataset, surrogate=(k+1 if dataset=="surrogate" else 0),
                                         cv_seed=seed, fold=fi+1, subject=recs[i]["subject"],condition=recs[i]["cond"],
                                         split="test" if i in te else "train", **{key:float(F[key][i]) for key in F}))
    # colonnes différentes selon le pipeline : écrire des fichiers séparés
    grouped = {}
    for row in rows:
        grouped.setdefault(row["dataset"], []).append(row)
    for dataset, dsrows in grouped.items():
        fn = {"real":"descriptors_folds.csv","reversed":"descriptors_reversed_folds.csv",
              "pca4":"descriptors_pca4_folds.csv","pca8":"descriptors_pca8_folds.csv",
              "surrogate":"descriptors_surrogates_folds.csv"}[dataset]
        write_csv(os.path.join(a.out,fn),dsrows)

    held=[]
    for seed in SEEDS_CV:
        for i,r in enumerate(recs):
            held.append(dict(cv_seed=seed,subject=r["subject"],condition=r["cond"],
                             **{key:float(H[seed][key][i]) for key in H[seed]}))
    write_csv(os.path.join(a.out,"descriptors.csv"),held)

    oof=[]
    for m in MEASURES:
        for i,r in enumerate(recs):
            oof.append(dict(measure=m,subject=r["subject"],condition=r["cond"],y_awake=int(y[i]),
                            **{key:float(store[m][key][i]) for key in store[m]}))
    write_csv(os.path.join(a.out,"out_of_fold_scores.csv"),oof)
    write_csv(os.path.join(a.out,"permutations.csv"),
              [dict(permutation=p+1,**{m:perm[m][p] for m in MEASURES}) for p in range(N_PERM)])
    write_csv(os.path.join(a.out,"surrogate_quality.csv"),qrows)

    summary=[]
    analyses=[("principal",main_res),("PCA4",results["sensitivity_pca"]["pca4"]),
              ("PCA8",results["sensitivity_pca"]["pca8"]),
              ("K3",results["sensitivity_K_all_measures"]["K3"]),("K6",results["sensitivity_K_all_measures"]["K6"]),
              ("N2_reversal",results["time_reversal"])]
    for name, anres in analyses:
        for m in MEASURES:
            s=anres[m]
            summary.append(dict(analysis=name,measure=m,auc_raw=s["auc_raw"],
                auc_raw_ci_low=s["ci95_auc_raw"][0],auc_raw_ci_high=s["ci95_auc_raw"][1],
                auc_raw_unoriented=s["auc_raw_unoriented"],
                auc_residual=s["auc_residual"],auc_residual_ci_low=s["ci95_auc_residual"][0],
                auc_residual_ci_high=s["ci95_auc_residual"][1],
                auc_covariates_only=s["auc_covariates_only"],
                auc_covariates_plus_measure=s["auc_covariates_plus_measure"],
                delta_auc=s["delta_auc_incremental"],delta_ci_low=s["ci95_delta_auc"][0],
                delta_ci_high=s["ci95_delta_auc"][1],
                **{f"delta_rep_{seed}":s["delta_auc_by_repetition"][j] for j,seed in enumerate(SEEDS_CV)},
                verdict=s["verdict"],
                p_permutation=results["label_permutations"][m]["p_value"] if name=="principal" else ""))
    write_csv(os.path.join(a.out,"summary_table.csv"),summary)

    with open(os.path.join(a.out,"data_manifest.json"),"w") as fh:
        json.dump(man,fh,indent=1,ensure_ascii=False); fh.write("\n")
    freeze=subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True)
    wanted={"numpy","scipy","scikit-learn","hmmlearn","joblib","threadpoolctl","matplotlib","narwhals"}
    with open(os.path.join(a.out,"requirements.txt"),"w") as fh:
        fh.write(f"# Python {platform.python_version()}\n")
        for line in freeze.splitlines():
            if line.split("==")[0].lower() in wanted:
                fh.write(line+"\n")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4.5))
    for j,m in enumerate(MEASURES):
        s=main_res[m]; d=s["delta_auc_incremental"]; lo,hi=s["ci95_delta_auc"]
        ax.errorbar(d,j,xerr=[[d-lo],[hi-d]],fmt="o",color="black",capsize=4,label="EEG réel, IC 95 %" if j==0 else None)
        sv=results["surrogates_iaaft"][m]["delta"]["values"]
        ax.scatter(sv,[j+0.18]*len(sv),color="tab:orange",s=22,label="N1 : substituts IAAFT" if j==0 else None)
    ax.axvline(0.03,color="tab:gray",ls="--",label="seuils 0,03 et 0,10")
    ax.axvline(0.10,color="tab:gray",ls="--")
    ax.set_yticks(range(len(MEASURES)),MEASURES); ax.invert_yaxis()
    ax.set_xlabel("ΔAUC incrémental (C + mesure − C)")
    ax.set_title("EXP-0009 — EEG réel ouvert (ds005620), analyse secondaire")
    ax.legend(loc="best",fontsize=8); ax.grid(axis="x",alpha=.25)
    fig.tight_layout(); fig.savefig(os.path.join(a.out,"delta_auc.png"),dpi=150); plt.close(fig)

    with open(os.path.join(a.out,"metrics.json"),"w") as fh:
        json.dump(results,fh,indent=1,ensure_ascii=False,allow_nan=False); fh.write("\n")
    print(json.dumps({m:{k:main_res[m][k] for k in ["auc_raw","auc_residual","delta_auc_incremental","ci95_delta_auc","verdict"]}
                      for m in MEASURES},indent=1,ensure_ascii=False))
    print("global",results["global_verdict"],"runtime",results["runtime_s"])


if __name__ == "__main__":
    main()
