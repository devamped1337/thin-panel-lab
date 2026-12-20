/* Serial audit shim for LP64 CBLAS. The production kernels pass beta=1. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

extern void cblas_dgemm(int,int,int,int,int,int,double,const double*,int,
                        const double*,int,double,double*,int);

static int64_t limit = INT64_C(1)<<53;
static int64_t peak, slots;

static int64_t integer(double x) {
    if (!(x >= -limit && x <= limit) || x != (double)(int64_t)x) abort();
    return (int64_t)x;
}

void checked(int layout,int ta,int tb,int m,int n,int k,double alpha,
             const double *a,int lda,const double *b,int ldb,double beta,
             double *c,int ldc) {
    if (layout!=101 || ta!=111 || tb!=111 || alpha!=1 || beta!=1) abort();
    int64_t *ref=malloc((size_t)m*n*sizeof(*ref));
    if (!ref) abort();
    for (int i=0;i<m;i++) for (int j=0;j<n;j++) {
        __int128 acc=integer(c[i*ldc+j]);
        for (int u=0;u<k;u++) {
            acc+=(__int128)integer(a[i*lda+u])*integer(b[u*ldb+j]);
            if (acc < -limit || acc > limit) abort();
        }
        ref[i*n+j]=(int64_t)acc;
    }
    cblas_dgemm(layout,ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc);
    for (int i=0;i<m;i++) for (int j=0;j<n;j++) {
        int64_t got=integer(c[i*ldc+j]);
        if (got!=ref[i*n+j]) {
            fprintf(stderr,"CBLAS mismatch at %d, %d\n",i,j);
            abort();
        }
        if (llabs(got)>peak) peak=llabs(got);
        slots++;
    }
    free(ref);
}

int64_t slot_count(void) {return slots;}
int64_t take_peak(void) {int64_t p=peak; peak=0; return p;}
