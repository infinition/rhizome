"""Sous-classe de hmmlearn.GaussianHMM accélérant seulement le calcul de l'étape E.
Initialisation, étape M, convergence, sélection et décodage Viterbi restent ceux de hmmlearn.
Sans compilateur C, on utilise GaussianHMM natif."""
import ctypes, hashlib, os, shutil, subprocess, tempfile
import numpy as np
from hmmlearn.hmm import GaussianHMM

HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = None
_LOADED = False


def library():
    global _LIB, _LOADED
    if _LOADED:
        return _LIB
    _LOADED = True
    if os.environ.get("EXP0009_NATIVE_HMM") == "1" or shutil.which("cc") is None:
        return None
    src = os.path.join(HERE, "hmm_estep.c")
    h = hashlib.sha256(open(src, "rb").read()).hexdigest()[:16]
    path = os.path.join(tempfile.gettempdir(), f"exp0009_hmm_{os.getuid()}_{h}.so")
    if not os.path.exists(path):
        tmp = path + f".{os.getpid()}.tmp"
        subprocess.run(["cc", "-O3", "-std=c99", "-fPIC", "-shared", src, "-lm", "-o", tmp], check=True)
        os.replace(tmp, path)
    lib = ctypes.CDLL(path)
    p = ctypes.c_void_p
    i = ctypes.c_int
    lib.estep.argtypes = [p, p, i, i, i, i, p, p, p, p, p, p, p, p, p, p]
    lib.estep.restype = i
    _LIB = lib
    return lib


def ptr(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def arr(a):
    return np.ascontiguousarray(a, dtype=np.float64)


class FastGaussianHMM(GaussianHMM):
    def _prepare(self, X):
        cached = self.__dict__.get("_xcache")
        if cached is None or cached[0] is not X:
            Xc = arr(X)
            cached = (X, Xc, np.ascontiguousarray(Xc ** 2))
            self.__dict__["_xcache"] = cached
        return cached[1], cached[2]

    def _do_estep(self, X, lengths):
        lib = library()
        if lib is None or len(X.shape) != 2 or X.shape[1] > 8:
            return super()._do_estep(X, lengths)
        if lengths is None:
            lengths = [len(X)]
        if len(set(lengths)) != 1:
            return super()._do_estep(X, lengths)
        Xc, X2 = self._prepare(X)
        T, D = Xc.shape
        K = self.n_components
        stats = self._initialize_sufficient_statistics()
        self._estep_begin()
        start, A = arr(self.startprob_), arr(self.transmat_)
        means, cov = arr(self.means_), arr(self._covars_)
        ll = np.zeros(1)
        rc = lib.estep(ptr(Xc), ptr(X2), T, D, int(lengths[0]), K,
                       ptr(start), ptr(A), ptr(means), ptr(cov),
                       ptr(stats["start"]), ptr(stats["trans"]), ptr(stats["post"]),
                       ptr(stats["obs"]), ptr(stats["obs**2"]), ptr(ll))
        if rc != 0:
            return super()._do_estep(X, lengths)
        stats["nobs"] = len(lengths)
        return stats, float(ll[0])


def make_hmm(**kwargs):
    cls = FastGaussianHMM if library() is not None else GaussianHMM
    return cls(**kwargs)
