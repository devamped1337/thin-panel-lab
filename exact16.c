/* Windows x64 internal ABI. Reuse the checked packing and digit layouts. */
#define U PyDigit16
#define I Digit16
#include "exact15.c"
#undef I
#undef U
#include "exact12.c"

/* Exact tuple lengths verified by Python. Called with GIL held. */
API int scan16(Item get,const void *integer,const void *rows,int nr,int n,
               int limit,const Long312 **items) {
    int total=0;
    for(int i=0;i<nr;i++) {
        const void *row=get(rows,i);
        if(!row) return -1;
        for(int j=0;j<n;j++) {
            const Long312 *p=get(row,j);
            if(!p || p->type!=integer) return -1;
            if(!fits(p,limit)) return -2;
            items[i*n+j]=p;
            total+=words(p);
        }
    }
    return total;
}

/* Spill each active band before its absolute sum bound exceeds 2^53.
   A low or high branch has half the digit bound of a difference. */
API void rows16(Gemm gemm,const int32_t *src,const double *b,int n,int first,int rows,
                int t,int r,int blocks,double *a,double *z,I *acc,U *dst) {
    int k=blocks*t,leaves=blocks==2?3:9;
    for(int p=0;p<leaves;p++) {
        int lo=p%3,hi=p/3,diff=(lo==2)+(hi==2);
        int step=(1<<(53-2*(r-1+diff)))/n;
        int sign=diff==1?-1:1;
        for(int start=0;start<t;start+=step) {
            int end=start+step<t?start+step:t;
            for(int j=start;j<end;j++) {
                expand(a,src+j*n*n+first*n,t*n*n,rows*n,p);
                gemm(101,111,111,rows,2*t,n,1.0,a,n,b+p*n*2*t,2*t,1.0,z+2*j,4*t);
            }
            for(int i=0;i<rows;i++) {
                double *band=z+i*4*t;
                for(int h=0;h<(blocks==2 || hi==2?1:2);h++)
                for(int l=0;l<(lo==2?1:2);l++) {
                    int shift=offsets[lo][l]+2*offsets[hi][h];
                    I *out=acc+i*4*k+2*t*shift;
                    for(int j=2*start;j<2*(end+t-1);j++) out[j]+=sign*(I)band[j];
                }
                for(int j=2*start;j<2*(end+t-1);j++) band[j]=0;
            }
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

/* GMP low-level operations on unsigned magnitudes. */
typedef struct {
    Q (*add1)(Q*,const Q*,I,Q);
    Q (*mul)(Q*,const Q*,I,const Q*,I);
    Q (*add)(Q*,const Q*,const Q*,I);
} LimbOps;

static inline void accumulate(const LimbOps *ops,Q *dst,const Entry *a,const Entry *b,Q *tmp) {
    int na=a->size<0?-a->size:a->size,nb=b->size<0?-b->size:b->size;
    if(!na || !nb) return;
    if(na<nb) {
        int size=na; na=nb; nb=size;
        const Entry *x=a; a=b; b=x;
    }
    if(!ops) { addmul(dst,a,b); return; }
    Q carry;
    int u;
    if(nb==1) {
        carry=ops->add1(dst,a->data,na,b->data[0]);
        u=na;
    } else {
        ops->mul(tmp,a->data,na,b->data,nb);
        u=na+nb;
        carry=ops->add(dst,dst,tmp,u);
    }
    while(carry) {
        Wide v=(Wide)dst[u]+carry;
        dst[u++]=(Q)v;
        carry=(Q)(v>>64);
    }
}

API void compact16(const Entry *a,const Entry *v,Q *out,int n,int lo,int hi,
                   int stride,Q *scratch,const LimbOps *ops) {
    for(int i=lo;i<hi;i++) {
        for(int u=0;u<4*stride;u++) scratch[u]=0;
        for(int j=0;j<n;j++) {
            const Entry *x=a+i*n+j;
            for(int q=0;q<2;q++) {
                const Entry *y=v+q*n+j;
                Q *dst=scratch+(2*q+((x->size<0)^(y->size<0)))*stride;
                if((x->size==1 || x->size==-1) && (y->size==1 || y->size==-1)) {
                    Wide z=(Wide)x->data[0]*y->data[0]+dst[0];
                    dst[0]=(Q)z;
                    z=(z>>64)+dst[1];
                    dst[1]=(Q)z;
                    if(z>>64) {
                        int u=2;
                        while(++dst[u]==0) u++;
                    }
                } else accumulate(ops,dst,x,y,scratch+4*stride);
            }
        }
        for(int q=0;q<2;q++) {
            Q *pos=scratch+2*q*stride;
            Q borrow=0;
            for(int u=0;u<stride;u++) {
                Wide d=(Wide)pos[u]-pos[stride+u]-borrow;
                out[(i+q*n)*stride+u]=(Q)d;
                borrow=(Q)(d>>127);
            }
        }
    }
}
