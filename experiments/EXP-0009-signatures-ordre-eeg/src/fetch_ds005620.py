#!/usr/bin/env python3
"""Télécharge la fenêtre centrale de 120 s (préenregistrement EXP-0009, section 6.1-6.2)
des enregistrements OpenNeuro ds005620 : task-awake_acq-EC et task-sed_acq-rest_run-1,
pour les 20 participants ayant les deux. Requêtes HTTP par plage d'octets, sans compte.
Sortie : <out>/<sub>_<cond>.npy (échantillons x canaux, float32, 5000 Hz) + <out>/manifest.json
"""
import argparse, hashlib, json, os, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np

BASE = "https://s3.amazonaws.com/openneuro.org/ds005620"
SUBJECTS = ["1010", "1016", "1017", "1022", "1024", "1033", "1036", "1045", "1046", "1054",
            "1055", "1057", "1060", "1061", "1062", "1064", "1067", "1068", "1071", "1074"]
CONDS = {"awake": "task-awake_acq-EC", "sed": "task-sed_acq-rest_run-1"}
FS = 5000
WIN_S = 120


def get(url, rng=None):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url)
            if rng is not None:
                req.add_header("Range", f"bytes={rng[0]}-{rng[1]}")
            with urllib.request.urlopen(req, timeout=300) as r:
                if rng is not None and r.status != 206:
                    raise RuntimeError(f"réponse HTTP {r.status}, 206 attendu pour {url}")
                data = r.read()
                if rng is not None and len(data) != rng[1] - rng[0] + 1:
                    raise RuntimeError(f"longueur inattendue pour {url}")
                return data, dict(r.headers)
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def parse_vhdr(txt):
    chans, n = [], None
    meta = {}
    for line in txt.splitlines():
        for key in ("DataFormat", "DataOrientation", "BinaryFormat", "SamplingInterval"):
            if line.startswith(key + "="):
                meta[key] = line.split("=", 1)[1].strip()
        if line.startswith("NumberOfChannels="):
            n = int(line.split("=")[1])
        elif line.startswith("Ch") and "=" in line and line[2:line.index("=")].isdigit():
            fields = line.split("=", 1)[1].split(",")
            chans.append(fields[0])
    assert n == len(chans), (n, len(chans))
    assert meta.get("DataFormat") == "BINARY", meta
    assert meta.get("DataOrientation") == "MULTIPLEXED", meta
    assert meta.get("BinaryFormat") == "IEEE_FLOAT_32", meta
    assert float(meta["SamplingInterval"]) == 1e6 / FS, meta
    return chans


def fetch_one(out, s, cond):
    stem = f"sub-{s}_{CONDS[cond]}"
    vhdr, _ = get(f"{BASE}/sub-{s}/eeg/{stem}_eeg.vhdr")
    txt = vhdr.decode("utf-8", "ignore")
    chans = parse_vhdr(txt)
    resolutions = set()
    for line in txt.splitlines():
        if line.startswith("Ch") and "=" in line and line[2:line.index("=")].isdigit():
            f = line.split("=", 1)[1].split(",")
            if f[0] not in ("VEOG", "HEOG", "EMG"):
                resolutions.add((f[2], f[3]))
    assert len(resolutions) == 1, (s, cond, resolutions)
    url = f"{BASE}/sub-{s}/eeg/{stem}_eeg.eeg"
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        size = int(r.headers["Content-Length"])
        etag = r.headers.get("ETag")
    nch = len(chans)
    nsamp = size // (4 * nch)
    assert nsamp * 4 * nch == size
    w = WIN_S * FS
    start = (nsamp - w) // 2
    b0 = start * nch * 4
    b1 = (start + w) * nch * 4 - 1
    raw, h = get(url, (b0, b1))
    x = np.frombuffer(raw, dtype="<f4").reshape(w, nch)
    path = os.path.join(out, f"sub-{s}_{cond}.npy")
    # remplacement atomique : ne modifie pas un éventuel lien physique vers une autre copie
    with open(path + ".tmp", "wb") as fh:
        np.save(fh, x)
    os.replace(path + ".tmp", path)
    print(s, cond, nch, nsamp, start, len(raw), flush=True)
    return dict(subject=f"sub-{s}", cond=cond, file=stem + "_eeg.eeg", etag=etag,
                size=size, n_channels=nch, n_samples=nsamp, start_sample=start,
                window_samples=w, channels=chans,
                sha256_window=hashlib.sha256(raw).hexdigest())


def sha256_file_array(path):
    x = np.load(path, mmap_mode="r")
    return hashlib.sha256(memoryview(np.ascontiguousarray(x)).cast("B")).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--reuse", help="répertoire existant : vérifie les SHA-256 et réutilise ses fichiers par lien physique ou copie")
    a = ap.parse_args()
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    out = os.path.abspath(a.out)
    if os.path.commonpath([repo, out]) == repo:
        ap.error("--out doit être hors du dépôt")
    os.makedirs(out, exist_ok=True)
    if a.reuse:
        import shutil
        man = json.load(open(os.path.join(a.reuse, "manifest.json")))
        expected = {(f"sub-{s}", c) for s in SUBJECTS for c in CONDS}
        assert {(r["subject"], r["cond"]) for r in man["records"]} == expected
        for r in man["records"]:
            name = f'{r["subject"]}_{r["cond"]}.npy'
            src = os.path.join(a.reuse, name)
            assert sha256_file_array(src) == r["sha256_window"], src
            assert r["window_samples"] == WIN_S * FS
            assert r["start_sample"] == (r["n_samples"] - WIN_S * FS) // 2
            dst = os.path.join(out, name)
            if os.path.exists(dst):
                assert sha256_file_array(dst) == r["sha256_window"], dst
            else:
                try:
                    os.link(src, dst)
                except OSError:
                    shutil.copy2(src, dst)
        with open(os.path.join(out, "manifest.json"), "w") as fh:
            json.dump(man, fh, indent=1)
        print("données réutilisées et vérifiées :", len(man["records"]), "enregistrements")
        return
    jobs = [(s, c) for s in SUBJECTS for c in CONDS]
    with ThreadPoolExecutor(a.workers) as ex:
        manifest = list(ex.map(lambda j: fetch_one(out, *j), jobs))
    total = sum(r["window_samples"] * r["n_channels"] * 4 for r in manifest)
    with open(os.path.join(out, "manifest.json"), "w") as fh:
        json.dump(dict(total_bytes_downloaded=total, records=manifest), fh, indent=1)
    print("total bytes", total)


if __name__ == "__main__":
    main()
