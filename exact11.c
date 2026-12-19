/* Windows x64 internal ABI. Inputs are sign-extended little-endian words.
   Calls are batched in C, including the OpenSSL BIGNUM baseline. */
#include <stdint.h>
int _fltused=0;
#define API __declspec(dllexport)
typedef unsigned char U;
typedef int64_t I;
typedef uint64_t Q;
typedef void (*Gemm)(int,int,int,int,int,int,double,const double*,int,
                     const double*,int,double,double*,int);

static void digits(const U *src,int width,int k,int r,double *out,int stride) {
    Q buf=0,mask=((Q)1<<r)-1;
    int used=0,pos=0,carry=0;
    U sign=(src[width-1]&128)?255:0;
    for(int j=0;j<k;j++) {
        while(used<r) {
            buf|=(Q)(pos<width?src[pos]:sign)<<used;
            pos++; used+=8;
        }
        int v=(int)(buf&mask)+carry;
        carry=(v>=(1<<(r-1)));
        out[j*stride]=v-(carry<<r);
        buf>>=r; used-=r;
    }
}

API void slices11(const U *src,int n,int width,int k,int r,double *a,int split,double *tile) {
    int nn=n*n;
    /* Transpose in tiles so a power-of-two side does not force hundreds
       of simultaneous partial cache lines in one set. */
    for(int start=0;start<nn;start+=16) {
        int len=nn-start<16?nn-start:16;
        for(int i=0;i<len;i++)
            digits(src+(start+i)*width,width,k,r,tile+i*k,1);
        for(int j=0;j<k;j++) {
            double *dst=a+j*nn+start;
            for(int i=0;i<len;i++) dst[i]=tile[i*k+j];
            if(split && j<k/2) for(int i=0;i<len;i++)
                dst[k*nn+i]=tile[i*k+j]-tile[i*k+j+k/2];
        }
    }
}

/* Convolution into a staggered output. Each column pair is one digit. */
static void conv(Gemm gemm,const double *a,const double *b,double *out,
                 int n,int t,int ld) {
    for(int j=0;j<t;j++)
        gemm(101,111,111,n,2*t,n,1.0,a+j*n*n,n,b,ld,1.0,out+2*j,4*t);
}

API void solve11(Gemm gemm,const double *a,const U *src,int n,int width,
                 int k,int r,int split,double *b,double *out,U *dst) {
    int t=split?k/2:k,ld=split?3*k:2*k;
    for(int i=0;i<2*n;i++)
        digits(src+i*width,width,k,r,b+(i%n)*ld+i/n,2);
    if(split) for(int i=0;i<n;i++) for(int j=0;j<k;j++)
        b[i*ld+2*k+j]=b[i*ld+j]-b[i*ld+k+j];
    /* Caller supplies zeroed output storage. */
    for(int p=0;p<(split?3:1);p++)
        conv(gemm,a+p*t*n*n,b+p*2*t,out+p*4*t*n,n,t,ld);
    for(int i=0;i<2*n;i++) {
        const double *z=out+(i%n)*4*t+i/n;
        I carry=0;
        Q buf=0;
        int used=0;
        for(int j=0;j<=2*k;j++) {
            I v=0;
            if(j<2*t) v+=(I)z[2*j];
            if(split) {
                int step=4*t*n;
                if(j>=2*t && j<4*t) v+=(I)z[step+2*(j-2*t)];
                if(j>=t && j<3*t) {
                    int c=2*(j-t);
                    v+=(I)z[c]+(I)z[step+c]-(I)z[2*step+c];
                }
            }
            carry+=v;
            buf|=((Q)carry&(((Q)1<<r)-1))<<used;
            used+=r;
            while(used>=8) {
                *dst++=(U)buf;
                buf>>=8;used-=8;
            }
            carry>>=r;
        }
    }
}

/* BIGNUM operations exported by CPython's bundled libcrypto. */
typedef void BN;
typedef struct {
    BN *(*make)(void);
    void (*drop)(BN*);
    BN *(*read)(const U*,int,BN*);
    int (*write)(const BN*,U*,int);
    void (*sign)(BN*,int);
    int (*negative)(const BN*);
    void (*zero)(BN*);
    int (*mul)(BN*,const BN*,const BN*,void*);
    int (*add)(BN*,const BN*,const BN*);
    void *(*ctxnew)(void);
    void (*ctxfree)(void*);
} Ops;

static void negate(U *p,int width) {
    int carry=1;
    for(int i=0;i<width;i++) {
        int val=255-p[i]+carry;
        p[i]=(U)val; carry=val>>8;
    }
}
API void free11(const Ops *op,BN **a,int count) {
    for(int i=0;i<count;i++) if(a[i]) op->drop(a[i]);
}
API int read11(const Ops *op,BN **a,U *raw,int count,int width) {
    for(int i=0;i<count;i++,raw+=width) {
        int neg=raw[width-1]>>7;
        if(neg) negate(raw,width);
        a[i]=op->read(raw,width,0);
        if(!a[i]) return 0;
        if(neg) op->sign(a[i],1);
    }
    return 1;
}
API int bn11(const Ops *op,BN **a,BN **xy,U *raw,U *out,int n,int width,int ow) {
    void *ctx=op->ctxnew();
    BN *tmp=op->make(),*u=op->make(),*v=op->make();
    int ok=0;
    if(!ctx || !tmp || !u || !v || !read11(op,xy,raw,2*n,width)) goto end;
    for(int i=0;i<n;i++) {
        op->zero(u); op->zero(v);
        for(int j=0;j<n;j++) {
            BN *m=a[i*n+j];
            if(!op->mul(tmp,m,xy[j],ctx) || !op->add(u,u,tmp) ||
               !op->mul(tmp,m,xy[n+j],ctx) || !op->add(v,v,tmp)) goto end;
        }
        U *p=out+i*ow,*q=p+n*ow;
        if(op->write(u,p,ow)!=ow || op->write(v,q,ow)!=ow) goto end;
        if(op->negative(u)) negate(p,ow);
        if(op->negative(v)) negate(q,ow);
    }
    ok=1;
end:
    free11(op,xy,2*n);
    op->drop(tmp);op->drop(u);op->drop(v);op->ctxfree(ctx);
    return ok;
}
