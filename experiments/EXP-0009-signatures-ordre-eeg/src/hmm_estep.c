/* Étape E accélérée (avant-arrière mis à l'échelle) pour le HMM gaussien diagonal de hmmlearn.
   Même modèle, mêmes statistiques suffisantes que hmmlearn._AbstractHMM._do_estep. */
#include <math.h>
#include <stdlib.h>
#include <string.h>

int estep(const double *X, const double *X2, int T, int D, int W, int K,
          const double *start, const double *A, const double *means, const double *cov,
          double *out_start, double *out_trans, double *out_post,
          double *out_obs, double *out_obs2, double *out_ll) {
    if (K < 1 || K > 16 || W < 1 || T % W) return -1;
    double *E = malloc(sizeof(double) * (size_t)W * K);
    double *F = malloc(sizeof(double) * (size_t)W * K);
    double *C = malloc(sizeof(double) * (size_t)W);
    if (!E || !F || !C) { free(E); free(F); free(C); return -1; }
    double inv[16*16], cst[16];
    for (int k=0;k<K;k++) {
        double s=0;
        for(int d=0;d<D;d++) {
            double v=cov[k*D+d];
            if(v < 2.2250738585072014e-308) v=2.2250738585072014e-308;
            s += log(v);
            inv[k*8+d] = 1.0/v;
        }
        cst[k] = -0.5*(D*log(2.0*3.14159265358979323846)+s);
    }
    double ll=0;
    for(int off=0;off<T;off+=W) {
        for(int t=0;t<W;t++) {
            const double *x=X+(size_t)(off+t)*D;
            double *e=E+(size_t)t*K;
            double mx=-INFINITY;
            for(int k=0;k<K;k++) {
                double q=0;
                for(int d=0;d<D;d++) {
                    double z=x[d]-means[k*D+d];
                    q += z*z*inv[k*8+d];
                }
                e[k]=cst[k]-0.5*q;
                if(e[k]>mx) mx=e[k];
            }
            double *f=F+(size_t)t*K;
            double s=0;
            for(int k=0;k<K;k++) {
                e[k]=exp(e[k]-mx);
                double p=0;
                if(t==0) p=start[k];
                else {
                    const double *prev=F+(size_t)(t-1)*K;
                    for(int i=0;i<K;i++) p += prev[i]*A[i*K+k];
                }
                f[k]=p*e[k];
                s += f[k];
            }
            if(!(s>0)) { free(E);free(F);free(C);return -2; }
            C[t]=s;
            double is=1.0/s;
            for(int k=0;k<K;k++) f[k]*=is;
            ll += mx+log(s);
        }
        double b[16], nb[16], post[16];
        for(int k=0;k<K;k++) b[k]=1.0;
        for(int t=W-1;t>=0;t--) {
            const double *x=X+(size_t)(off+t)*D;
            const double *x2=X2+(size_t)(off+t)*D;
            const double *f=F+(size_t)t*K;
            double s=0;
            for(int k=0;k<K;k++){post[k]=f[k]*b[k];s+=post[k];}
            for(int k=0;k<K;k++){
                double g=post[k]/s;
                out_post[k]+=g;
                for(int d=0;d<D;d++){
                    out_obs[k*D+d]+=g*x[d];
                    out_obs2[k*D+d]+=g*x2[d];
                }
            }
            if(t==0) {
                for(int k=0;k<K;k++) out_start[k]+=post[k]/s;
                break;
            }
            double eb[16];
            const double *e=E+(size_t)t*K;
            const double *prev=F+(size_t)(t-1)*K;
            double ic=1.0/C[t];
            for(int j=0;j<K;j++) eb[j]=e[j]*b[j]*ic;
            for(int i=0;i<K;i++) {
                double v=0;
                for(int j=0;j<K;j++) {
                    double a=A[i*K+j]*eb[j];
                    v+=a;
                    out_trans[i*K+j]+=prev[i]*a;
                }
                nb[i]=v;
            }
            for(int i=0;i<K;i++) b[i]=nb[i];
        }
    }
    *out_ll=ll;
    free(E);free(F);free(C);
    return 0;
}
