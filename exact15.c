/* Internal, stock Windows x64 CPython 3.12 only. Share the snapshot and
   signed-domain checks with Stage 13. No Python calls on worker threads. */
#include "exact13.c"
typedef unsigned __int128 Wide;
/* Read-only GMP mpz layout. Never clear or mutate borrowed limbs. */
typedef struct { int alloc, size; const Q *data; } Entry;
_Static_assert(sizeof(Entry)==16, "expected x64");

/* Return exact packed capacity in 64-bit limbs, or -1 on overflow. */
static int words(const Long312 *p) {
    int len=(int)(p->tag>>3);
    if(!len) return 0;
    return ((len-1)*30+32-__builtin_clz(p->digits[len-1])+63)/64;
}

API int count15(const Long312 *const *items,int count,int limit) {
    int sum=0;
    for(int i=0;i<count;i++) {
        if(!fits(items[i],limit)) return -1;
        sum+=words(items[i]);
    }
    return sum;
}

/* Originals remain pinned until the copy completes. Use actual top digit
   length, since the last 30-bit chunk can straddle the end of storage. */
API void pack15(const Long312 *const *items,int count,Entry *a,Q *storage) {
    for(int i=0;i<count;i++) {
        const Long312 *p=items[i];
        int len=(int)(p->tag>>3),m=words(p),used=0,j=0;
        static const Q zero=0;
        a[i]=(Entry){0,(p->tag&3)==2?-m:m,m?storage:&zero};
        Q acc=0;
        for(int u=0;u<len;u++) {
            Q digit=p->digits[u];
            acc|=digit<<used;
            used+=30;
            if(used>=64) {
                storage[j++]=acc;
                used-=64;
                acc=digit>>(30-used);
            }
        }
        if(j<m) storage[j]=acc;
        storage+=m;
    }
}

/* Positive and negative partial sums are bounded separately. */
static inline void addmul(Q *dst,const Entry *a,const Entry *b) {
    int na=a->size<0?-a->size:a->size,nb=b->size<0?-b->size:b->size;
    if(!na || !nb) return;
    if(na<nb) {
        int tmp_len=na; na=nb; nb=tmp_len;
        const Entry *tmp=a; a=b; b=tmp;
    }
    for(int i=0;i<nb;i++) {
        Wide carry=0;
        for(int j=0;j<na;j++) {
            carry+=(Wide)b->data[i]*a->data[j]+dst[i+j];
            dst[i+j]=(Q)carry;
            carry>>=64;
        }
        int u=i+na;
        while(carry) {
            carry+=dst[u];
            dst[u++]=(Q)carry;
            carry>>=64;
        }
    }
}

API void rows15(const Entry *a,const Entry *v,Q *out,int n,int lo,int hi,
                int stride,Q *scratch) {
    for(int i=lo;i<hi;i++) {
        for(int u=0;u<4*stride;u++) scratch[u]=0;
        for(int j=0;j<n;j++) {
            const Entry *x=a+i*n+j;
            addmul(scratch+((x->size<0)^(v[j].size<0))*stride,x,v+j);
            addmul(scratch+(2+((x->size<0)^(v[n+j].size<0)))*stride,x,v+n+j);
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
