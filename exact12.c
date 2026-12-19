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

/* Retain only the base digits. Transpose 16 entries at a time. */
API void matrix12(const U *src,int n,int width,int k,int r,int32_t *a,double *tile) {
    int nn=n*n;
    for(int start=0;start<nn;start+=16) {
        int len=nn-start<16?nn-start:16;
        for(int i=0;i<len;i++) digits(src+(start+i)*width,width,k,r,tile+i*k,1);
        for(int j=0;j<k;j++) for(int i=0;i<len;i++)
            a[j*nn+start+i]=(int32_t)tile[i*k+j];
    }
}

/* Each row of signs is one leaf in a depth-two difference tree.
   The depth-one version uses only the first three rows. */
static const int signs[9][4]={
    {1,0,0,0},{0,1,0,0},{1,-1,0,0},
    {0,0,1,0},{0,0,0,1},{0,0,1,-1},
    {1,0,-1,0},{0,1,0,-1},{1,-1,-1,1}
};

API void panel12(const U *src,int n,int width,int t,int r,int blocks,double *b,double *tile) {
    int leaves=blocks==2?3:9;
    for(int i=0;i<2*n;i++) {
        digits(src+i*width,width,blocks*t,r,tile,1);
        for(int p=0;p<leaves;p++) for(int j=0;j<t;j++) {
            double v=0;
            for(int q=0;q<blocks;q++) v+=signs[p][q]*tile[q*t+j];
            b[((p*n+i%n)*t+j)*2+i/n]=v;
        }
    }
}

static void expand(double *restrict a,const int32_t *restrict src,int pitch,int count,int p) {
    int u=p==1 || p==7 ? 1 : (p==3 || p==5 ? 2 : (p==4 ? 3 : 0));
    const int32_t *x=src+u*pitch;
    if(p==8) {
        for(int i=0;i<count;i++) a[i]=x[i]-x[i+pitch]-x[i+2*pitch]+x[i+3*pitch];
    } else if(p==2 || p==5 || p==6 || p==7) {
        int off=p>=6?2*pitch:pitch;
        for(int i=0;i<count;i++) a[i]=x[i]-x[i+off];
    } else {
        for(int i=0;i<count;i++) a[i]=x[i];
    }
}

/* Low, high, and difference contributions to L+z^t(L+H-D)+z^(2t)H. */
static const int offsets[3][2]={{0,1},{1,2},{1,1}};

API void rows12(Gemm gemm,const int32_t *src,const double *b,int n,int first,int rows,
                int t,int r,int blocks,double *a,double *z,I *acc,U *dst) {
    int k=blocks*t,leaves=blocks==2?3:9;
    for(int p=0;p<leaves;p++) {
        for(int j=0;j<t;j++) {
            expand(a,src+j*n*n+first*n,t*n*n,rows*n,p);
            gemm(101,111,111,rows,2*t,n,1.0,a,n,b+p*n*2*t,2*t,1.0,z+2*j,4*t);
        }
        int lo=p%3,hi=p/3;
        int sign=(lo==2?-1:1)*(hi==2?-1:1);
        for(int i=0;i<rows;i++) {
            for(int h=0;h<(blocks==2 || hi==2?1:2);h++)
            for(int l=0;l<(lo==2?1:2);l++) {
                int shift=offsets[lo][l]+2*offsets[hi][h];
                I *out=acc+i*4*k+2*t*shift;
                for(int j=0;j<4*t;j++) out[j]+=sign*(I)z[i*4*t+j];
            }
            for(int j=0;j<4*t;j++) z[i*4*t+j]=0;
        }
    }
    int ow=(2*k+1)*r/8;
    for(int i=0;i<2*rows;i++) {
        U *out=dst+(first+i%rows+(i/rows)*n)*ow;
        I carry=0;
        Q buf=0;
        int used=0;
        for(int j=0;j<=2*k;j++) {
            if(j<2*k) carry+=acc[(i%rows)*4*k+2*j+i/rows];
            buf|=((Q)carry&(((Q)1<<r)-1))<<used;
            used+=r;
            while(used>=8) {
                *out++=(U)buf;
                buf>>=8; used-=8;
            }
            carry>>=r;
        }
    }
}

/* Windows x64 GMP, 64-bit limbs. Use the public mpz structure layout. */
typedef struct { int alloc,size; Q *limbs; } Z;
typedef struct {
    void (*init)(Z*);
    void (*clear)(Z*);
    void (*read)(Z*,Q,int,Q,int,Q,const void*);
    void *(*write)(void*,Q*,int,Q,int,Q,const Z*);
    void (*neg)(Z*,const Z*);
    void (*zero)(Z*,unsigned long);
    void (*addmul)(Z*,const Z*,const Z*);
} Ops;

static void negate(U *p,int width) {
    int carry=1;
    for(int i=0;i<width;i++) {
        int val=255-p[i]+carry;
        p[i]=(U)val; carry=val>>8;
    }
}

API void read12(const Ops *op,Z *a,U *raw,int count,int width) {
    for(int i=0;i<count;i++,raw+=width) {
        int neg=raw[width-1]>>7;
        Q buf[65];
        U *p=(U*)buf;
        int words=(width+7)/8;
        for(int j=0;j<width;j++) p[j]=raw[j];
        for(int j=width;j<8*words;j++) p[j]=neg?255:0;
        if(neg) negate(p,8*words);
        op->init(a+i);
        op->read(a+i,words,-1,8,-1,0,buf);
        if(neg) op->neg(a+i,a+i);
    }
}
API void clear12(const Ops *op,Z *a,int count) {
    for(int i=0;i<count;i++) op->clear(a+i);
}
API void gmp12(const Ops *op,const Z *a,const Z *v,U *out,int n,int first,int last,int ow) {
    Z u,w;
    op->init(&u);op->init(&w);
    for(int i=first;i<last;i++) {
        op->zero(&u,0);op->zero(&w,0);
        for(int j=0;j<n;j++) {
            op->addmul(&u,a+i*n+j,v+j);
            op->addmul(&w,a+i*n+j,v+n+j);
        }
        U *p=out+i*ow,*q=p+n*ow;
        op->write(p,0,-1,8,-1,0,&u);
        op->write(q,0,-1,8,-1,0,&w);
        if(u.size<0) negate(p,ow);
        if(w.size<0) negate(q,ow);
    }
    op->clear(&u);op->clear(&w);
}
