#!/usr/bin/env python3
"""EXP-0011 — Volet « code réel » de l'issue #16 sur FluidHorizon (decoy).

Audit du descripteur `third` et des boucles parasites de decoy, sur le code public
infinition/fluidhorizon. Simulation MuJoCo (CPU), aucun robot réel.

Usage (depuis la racine du clone fluidhorizon, commit noté dans le README) :
  MUJOCO_GL=glfw FH_ROOT=/workspace/ext/fluidhorizon python run_exp0011.py --out <dossier>
  ... --smoke   (test de fonctionnement : 2 scènes decoy, 2 départs learn, pas de décision)
"""

import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from itertools import permutations
from pathlib import Path

import numpy as np

FH = Path(os.environ.get("FH_ROOT", "/workspace/ext/fluidhorizon")).resolve()
sys.path.insert(0, str(FH))

import mujoco  # noqa: E402
import scipy  # noqa: E402
import torch  # noqa: E402

from fluidhorizon import loops as L  # noqa: E402
from fluidhorizon.effects import Bench, blend  # noqa: E402
from fluidhorizon.env import SCALE  # noqa: E402
from fluidhorizon.transport import DISTINCT, signature, sketch, third  # noqa: E402

SEED = 20261230
TOL_ID = 1e-9          # identité third == niveau 3 de Chen
TOL_CLOSED = 1e-6      # défaut de fermeture « fermé » (unités articulaires mises à l'échelle)
TOL_ORDER = 1e-6       # écart entre ordres « invisible »
PUBLISHED = {("blur", "third"): 176, ("blur", "area"): 28, ("rgb", "third"): 156, ("rgb", "area"): 28}


# ---------------------------------------------------------------- signatures de Chen
def chen_signature(a, level=4):
    """Signature tronquée d'un chemin polygonal, produit tensoriel de Chen (float64)."""
    d = a.shape[1]
    S = [np.ones(1)] + [np.zeros((d,) * k) for k in range(1, level + 1)]
    for v in a:
        E = [np.ones(1)]
        for k in range(1, level + 1):
            t = v
            for _ in range(k - 1):
                t = np.multiply.outer(t, v)
            E.append(t / float(np.math.factorial(k)) if hasattr(np, "math") else t / float(__import__("math").factorial(k)))
        new = []
        for n in range(level + 1):
            acc = np.zeros((d,) * n)
            for i in range(n + 1):
                acc = acc + np.multiply.outer(S[i], E[n - i]).reshape((d,) * n)
            new.append(acc)
        S = new
    return S


def level_features(a, level):
    return chen_signature(a, level)[level].ravel()


# ---------------------------------------------------------------- bandes de commandes
def blocks_of(env, real, fake, first, profile):
    """Reconstruit les 4 morceaux concaténés par loops.plan, avec leurs bornes."""
    parts = []
    for grasp in [first, not first]:
        turn = real if grasp else fake
        lp = L.loop(env, turn, grasp, profile)
        q = np.zeros(6)
        q[0] = turn
        back = (np.diff(np.concatenate([q[None], blend(q, q * 0, 24 + 4 * profile)]), axis=0) / SCALE).astype("f")
        parts.append(dict(kind="carry" if grasp else "decoy", turn=float(turn), loop=lp, back=back))
    tape = L.plan(env, real, fake, first, profile)
    cat = np.concatenate([p[x] for p in parts for x in ("loop", "back")])
    assert np.array_equal(cat, tape), "découpage en blocs différent de plan()"
    return tape, parts


def decoy_specs(part, n_scenes=None):
    if part == "learn":
        starts = np.linspace(-0.97, 0.97, 37)
        arms = [(0.16, -0.16), (-0.16, 0.16), (0, 0), (0.16, 0), (0, 0.16), (-0.16, 0), (0, -0.16)]
    else:
        starts = np.random.default_rng(65819).uniform(-0.36, 0.36, 32)
        arms = [(u, -u) for u in (-0.72, -0.48, -0.24, 0, 0.24, 0.48, 0.72)]
    specs = []
    for i, x in enumerate(starts):
        if n_scenes is not None and i >= n_scenes:
            break
        for j, (real, fake) in enumerate(arms):
            rng = np.random.default_rng(i * 100 + j + 177)
            first = bool(i % 2) if part == "decoy" else bool(rng.integers(2))
            profile = 3 + (i // 2) % 2 if part == "decoy" else int(rng.integers(3))
            specs.append(dict(part=part, scene=i, cand=j, start=float(x), real=float(real), fake=float(fake),
                              first=first, profile=int(profile)))
    return specs


def closure(seg):
    s = (seg.astype(float) * SCALE).sum(0)
    length = float(np.linalg.norm(seg.astype(float) * SCALE, axis=1).sum())
    return float(np.linalg.norm(s)), float(np.abs(s).max()), length


def sha(arr):
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


# ---------------------------------------------------------------- (a) identité du descripteur
def audit_descriptor():
    rng = np.random.default_rng(SEED)
    out = {}
    worst = 0.0
    worst_lvl = {1: 0.0, 2: 0.0}
    for _ in range(50):
        a = rng.normal(size=(int(rng.integers(3, 40)), 6)) * 0.2
        S = chen_signature(a, 3)
        worst = max(worst, float(np.abs(third(a) - S[3]).max()))
        d, area = signature(a)
        worst_lvl[1] = max(worst_lvl[1], float(np.abs(d - S[1]).max()))
        # niveau 2 : aire signée = partie antisymétrique ; S2 symétrique = d d^T / 2
        worst_lvl[2] = max(worst_lvl[2], float(np.abs(area + 0.5 * np.outer(d, d) - S[2]).max()))
    out["n_random_paths"] = 50
    out["max_abs_third_minus_chen_level3"] = worst
    out["max_abs_level1_diff"] = worst_lvl[1]
    out["max_abs_level2_diff"] = worst_lvl[2]
    out["third_is_chen_level3_tensor"] = bool(worst <= TOL_ID)
    # témoin COM-0027 : deux carrés unitaires
    ex = np.eye(3)
    A = [ex[0], ex[1], -ex[0], -ex[1]]
    B = [ex[0], ex[2], -ex[0], -ex[2]]
    Z = [ex[2]]
    INV = [-ex[1], -ex[0], ex[1], ex[0]]
    wit = {}
    for name, (P, Q) in {"AB_vs_BA_carres": (A + B, B + A), "AA_vs_AA": (A + A, A + A),
                         "A_invA_vs_invA_A": (A + INV, INV + A),
                         "A_puis_z_vs_z_puis_A": (A + Z, Z + A)}.items():
        P = np.hstack([np.array(P, float), np.zeros((len(P), 3))])  # third() suppose 6 axes
        Q = np.hstack([np.array(Q, float), np.zeros((len(Q), 3))])
        SP, SQ = chen_signature(P, 4), chen_signature(Q, 4)
        dif = [int(np.sum(np.abs(SP[k] - SQ[k]) > 1e-12)) for k in range(1, 5)]
        wit[name] = dict(
            chen_diff_counts_by_level=dif,
            chen_xyxz_level4=float(SP[4][0, 1, 0, 2] - SQ[4][0, 1, 0, 2]),
            third_fn_max_abs_diff=float(np.abs(third(P) - third(Q)).max()),
            norm_level3_P=float(np.linalg.norm(SP[3])),
            norm_level3_Q=float(np.linalg.norm(SQ[3])),
        )
    out["witness_com0027"] = wit
    # structure du vecteur sketch
    a = rng.normal(size=(12, 6)) * 0.1
    st, sa = sketch(a, "third"), sketch(a, "area")
    out["sketch_dims"] = dict(third=int(st.size), area=int(sa.size), sum=int(sketch(a, "sum").size),
                              distinct_level3=int(len(DISTINCT[0])), full_level3=216)
    out["sketch_third_is_norm"] = bool(st.size == 1)
    out["distinct_index_set_size_check"] = int(len(set(map(tuple, np.array(DISTINCT).T.tolist()))))
    out["scale"] = SCALE.tolist()
    return out


# ---------------------------------------------------------------- (b) fermeture
def audit_closure(env, specs):
    rows = []
    for sp in specs:
        tape, parts = blocks_of(env, sp["real"], sp["fake"], sp["first"], sp["profile"])
        row = dict(sp)
        row["tape_len"] = int(len(tape))
        row["tape_sha256"] = sha(tape)
        n, m, ln = closure(tape)
        row["whole_tape_defect_l2"], row["whole_tape_defect_max"], row["whole_tape_length"] = n, m, ln
        off = 0
        for b, p in enumerate(parts):
            blk = np.concatenate([p["loop"], p["back"]])
            for name, seg in (("loop", p["loop"]), ("loop_plus_back", blk)):
                n, m, ln = closure(seg)
                row[f"block{b+1}_{p['kind']}_{name}_defect_l2"] = n
                row[f"block{b+1}_{p['kind']}_{name}_defect_max"] = m
                row[f"block{b+1}_{p['kind']}_{name}_length"] = ln
            off += len(blk)
        rows.append(row)
    return rows


# ---------------------------------------------------------------- (c) ordre, forme, normes
def order_analysis(env, specs):
    rows = []
    for sp in specs:
        tape, parts = blocks_of(env, sp["real"], sp["fake"], sp["first"], sp["profile"])
        b1 = np.concatenate([parts[0]["loop"], parts[0]["back"]]).astype(float) * SCALE
        b2 = np.concatenate([parts[1]["loop"], parts[1]["back"]]).astype(float) * SCALE
        orig = np.vstack([b1, b2])
        swap = np.vstack([b2, b1])
        # contrôle : bandes stockées float32 remises à l'échelle, comme sketch()
        assert np.allclose(orig, tape.astype(float) * SCALE)
        So, Ss = chen_signature(orig, 4), chen_signature(swap, 4)
        r = dict(sp)
        for k in range(1, 5):
            r[f"swap_level{k}_max_abs_diff"] = float(np.abs(So[k] - Ss[k]).max())
            r[f"swap_level{k}_l2_diff"] = float(np.linalg.norm(So[k] - Ss[k]))
        r["swap_third_fn_max_abs_diff"] = float(np.abs(third(orig) - third(swap)).max())
        sk_o, sk_s = sketch(tape, "third"), sketch(np.vstack([b2, b1]) / SCALE, "third")
        r["swap_sketch_third_max_abs_diff"] = float(np.abs(sk_o - sk_s).max())
        r["swap_sketch_area_max_abs_diff"] = float(np.abs(sketch(tape, "area") - sketch(np.vstack([b2, b1]) / SCALE, "area")).max())
        # normes
        r["norm_level3_orig"] = float(np.linalg.norm(So[3]))
        r["norm_level3_swap"] = float(np.linalg.norm(Ss[3]))
        r["norm_sketch_third_orig"] = float(np.linalg.norm(sk_o))
        r["norm_sketch_third_swap"] = float(np.linalg.norm(sk_s))
        # temps ajouté : canal t = indice de pas / longueur totale, même vitesse
        def with_time(p):
            t = (np.arange(1, len(p) + 1) / len(orig))[:, None]
            return np.hstack([p, t])
        To, Ts = chen_signature(with_time(orig), 3), chen_signature(with_time(swap), 3)
        for k in range(1, 4):
            r[f"time_swap_level{k}_max_abs_diff"] = float(np.abs(To[k] - Ts[k]).max())
        r["time_norm_level3_orig"] = float(np.linalg.norm(To[3]))
        r["time_norm_level3_swap"] = float(np.linalg.norm(Ts[3]))
        # formes des blocs : signature propre de chaque bloc
        for b, blk in ((1, b1), (2, b2)):
            Sb = chen_signature(blk, 3)
            r[f"block{b}_kind"] = parts[b - 1]["kind"]
            r[f"block{b}_level1_norm"] = float(np.linalg.norm(Sb[1]))
            r[f"block{b}_level2_norm"] = float(np.linalg.norm(Sb[2]))
            r[f"block{b}_level3_norm"] = float(np.linalg.norm(Sb[3]))
        # contrôle positif : retirer le retour du 2e bloc -> bloc ouvert, puis échanger
        b2o = parts[1]["loop"].astype(float) * SCALE
        Po, Ps = np.vstack([b1, b2o]), np.vstack([b2o, b1])
        Qo, Qs = chen_signature(Po, 3), chen_signature(Ps, 3)
        for k in range(1, 4):
            r[f"open_control_level{k}_max_abs_diff"] = float(np.abs(Qo[k] - Qs[k]).max())
        n, _, _ = closure(parts[1]["loop"])
        r["open_control_block2_loop_defect_l2"] = n
        rows.append(r)
    return rows


def candidate_separation(env, specs):
    """Dans chaque scène, les 7 candidats diffèrent-ils pour area / third (tenseur, normes) ?"""
    by_scene = {}
    for sp in specs:
        tape, parts = blocks_of(env, sp["real"], sp["fake"], sp["first"], sp["profile"])
        a = tape.astype(float) * SCALE
        S = chen_signature(a, 3)
        by_scene.setdefault(sp["scene"], []).append(dict(
            cand=sp["cand"], real=sp["real"], first=sp["first"],
            area=sketch(tape, "area"), third=sketch(tape, "third"),
            norm_level3=float(np.linalg.norm(S[3])), norm_sketch_third=float(np.linalg.norm(sketch(tape, "third"))),
            level3=S[3].ravel(),
        ))
    rows = []
    for scene, cs in sorted(by_scene.items()):
        r = dict(scene=scene, first=cs[0]["first"], n_cand=len(cs))
        for key in ("area", "third", "level3"):
            M = np.stack([c[key] for c in cs])
            uniq = np.unique(np.round(M, 6), axis=0)
            r[f"n_distinct_{key}"] = int(len(uniq))
            dmax = max(float(np.abs(M[i] - M[j]).max()) for i in range(len(M)) for j in range(i + 1, len(M)))
            r[f"max_pairwise_{key}"] = dmax
        for key in ("norm_level3", "norm_sketch_third"):
            v = np.array([c[key] for c in cs])
            r[f"n_distinct_{key}"] = int(len(np.unique(np.round(v, 6))))
        rows.append(r)
    return rows


# ---------------------------------------------------------------- reproduction du score
def reproduce_scores(fh_python, out, smoke):
    if smoke:
        return {"skipped": "smoke"}
    envp = dict(os.environ, MUJOCO_GL=os.environ.get("MUJOCO_GL", "glfw"), PYTHONPATH=str(FH))
    logs = {}
    for part in ("learn", "decoy"):
        t0 = time.time()
        p = subprocess.run([fh_python, "-m", "fluidhorizon.loops", part], cwd=FH, env=envp, capture_output=True, text=True)
        logs[part] = dict(returncode=p.returncode, seconds=round(time.time() - t0, 1), tail=p.stdout[-500:] + p.stderr[-1500:])
        if p.returncode != 0:
            return {"generation_failed": logs}
    # les bandes stockées doivent être celles reconstruites par blocks_of
    check = []
    env = Bench()
    try:
        for sp in decoy_specs("decoy"):
            pass
        for part in ("learn", "decoy"):
            folder = FH / "work/effects" / part
            for f in sorted(folder.glob("*.npz")):
                i = int(f.stem)
                with np.load(f) as z:
                    stored = L.tapes(z)
                sps = [s for s in decoy_specs(part) if s["scene"] == i]
                for s, t in zip(sps, stored):
                    rec, _ = blocks_of(env, s["real"], s["fake"], s["first"], s["profile"])
                    check.append(bool(np.array_equal(rec, t)))
    finally:
        env.close()
    # évaluation : blur et rgb ne nécessitent pas de poids ; fluid/stem/random exigent cube-pde.pt et MPS
    code = r'''
import csv, sys, json
import numpy as np
from fluidhorizon import matched
from fluidhorizon.transport import Vision
matched.VIEWS = ("rgb", "blur")
matched.evaluate("decoy")
'''
    t0 = time.time()
    p = subprocess.run([fh_python, "-c", code], cwd=FH, env=envp, capture_output=True, text=True)
    logs["matched"] = dict(returncode=p.returncode, seconds=round(time.time() - t0, 1), tail=p.stdout[-1500:] + p.stderr[-1500:])
    res = dict(logs=logs, stored_tapes_equal_reconstructed=dict(n=len(check), n_equal=int(sum(check))))
    src = FH / "work/effects/decoy.csv"
    if p.returncode == 0 and src.exists():
        rows = list(csv.DictReader(open(src)))
        with open(out / "decoy_reproduced_rgb_blur.csv", "w", newline="") as f:
            f.write(src.read_text())
        counts = {}
        for r in rows:
            k = (r["view"], r["method"])
            c = counts.setdefault(k, [0, 0])
            c[1] += 1
            c[0] += r["success"] == "True"
        res["counts"] = {f"{v}|{m}": dict(success=c[0], n=c[1]) for (v, m), c in sorted(counts.items())}
        pub = list(csv.DictReader(open(FH / "docs/results/decoy.csv")))
        agree = {}
        idx = {(r["view"], r["method"], r["scene"], r["delta"]): r for r in pub}
        for (v, m) in PUBLISHED:
            same = tot = 0
            for r in rows:
                if (r["view"], r["method"]) == (v, m):
                    q = idx.get((v, m, r["scene"], r["delta"]))
                    tot += 1
                    same += q is not None and q["pred"] == r["pred"] and q["success"] == r["success"]
            agree[f"{v}|{m}"] = dict(identical_rows=same, n=tot)
        res["row_agreement_with_published"] = agree
        res["published_counts"] = {f"{v}|{m}": n for (v, m), n in PUBLISHED.items()}
    return res


# ---------------------------------------------------------------- décision
def decide(desc, clo, order, sep, repro):
    a_tensor = desc["third_is_chen_level3_tensor"] and not desc["sketch_third_is_norm"]
    dec_keys = [k for k in clo[0] if k.endswith("loop_plus_back_defect_l2")]
    max_block = max(r[k] for r in clo for k in dec_keys)
    max_whole = max(r["whole_tape_defect_l2"] for r in clo)
    closed = max_block <= TOL_CLOSED and max_whole <= TOL_CLOSED
    swap13 = max(max(r[f"swap_level{k}_max_abs_diff"] for k in (1, 2, 3)) for r in order)
    swap_sketch = max(r["swap_sketch_third_max_abs_diff"] for r in order)
    order_invisible = swap13 <= TOL_ORDER and swap_sketch <= TOL_ORDER
    open_ctrl = min(r["open_control_level3_max_abs_diff"] for r in order)
    control_ok = open_ctrl > TOL_ORDER
    counts = repro.get("counts", {})
    repro_ok = all(counts.get(f"{v}|{m}", {}).get("success") == n for (v, m), n in PUBLISHED.items())
    if not repro_ok:
        verdict = "NON CONCLUANT"
    elif a_tensor and closed and order_invisible and control_ok:
        verdict = "COMPATIBLE"
    elif (not closed) or (not order_invisible) or (not a_tensor):
        verdict = "INCOMPATIBLE"
    else:
        verdict = "NON CONCLUANT"
    return dict(verdict=verdict, a_third_is_level3_tensor_not_norm=bool(a_tensor),
                b_max_block_defect_l2=max_block, b_max_whole_tape_defect_l2=max_whole, b_closed=bool(closed),
                c_max_swap_level1to3_diff=swap13, c_max_swap_sketch_third_diff=swap_sketch,
                c_order_invisible=bool(order_invisible), c_min_open_control_level3_diff=open_ctrl,
                c_positive_control_ok=bool(control_ok), reproduction_ok=bool(repro_ok),
                reproduced_counts=counts)


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--python", default=sys.executable)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    desc = audit_descriptor()
    env = Bench()
    try:
        specs = decoy_specs("decoy", 2 if args.smoke else None)
        clo = audit_closure(env, specs)
        order = order_analysis(env, specs)
        sep = candidate_separation(env, specs)
        learn_specs = decoy_specs("learn", 2 if args.smoke else None)
        clo_learn = audit_closure(env, learn_specs)
    finally:
        env.close()
    write_csv(out / "closure_decoy.csv", clo)
    write_csv(out / "closure_learn.csv", clo_learn)
    write_csv(out / "order_swap_decoy.csv", order)
    write_csv(out / "candidate_separation_decoy.csv", sep)
    repro = reproduce_scores(args.python, out, args.smoke)
    decision = None if args.smoke else decide(desc, clo, order, sep, repro)
    try:
        fh_sha = subprocess.check_output(["git", "-C", str(FH), "rev-parse", "HEAD"], text=True).strip()
    except Exception as e:  # noqa
        fh_sha = repr(e)
    meta = dict(seed=SEED, smoke=args.smoke, fluidhorizon_commit=fh_sha, python=platform.python_version(),
                numpy=np.__version__, scipy=scipy.__version__, torch=torch.__version__, mujoco=mujoco.__version__,
                platform=platform.platform(), mujoco_gl=os.environ.get("MUJOCO_GL"),
                thresholds=dict(TOL_ID=TOL_ID, TOL_CLOSED=TOL_CLOSED, TOL_ORDER=TOL_ORDER),
                descriptor=desc, reproduction=repro, decision=decision, seconds=round(time.time() - t0, 1))
    (out / "metrics.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=float) + "\n")
    print(json.dumps(dict(decision=decision, descriptor={k: desc[k] for k in desc if k != "witness_com0027"},
                          witness=desc["witness_com0027"], reproduction=repro), indent=1, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
