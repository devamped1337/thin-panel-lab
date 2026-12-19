/* Benchmark-only bridge to the pinned Windows x64 FLINT 3.6.0 build.
   Keep all fmpz allocation and destruction inside the owning DLL. */
#include "exact16.c"
typedef struct { I *entries; I r,c,stride; } Mat;
typedef struct {
    void (*set)(I*,const Q*,I);
    void (*neg)(I*,const I*);
    void (*get)(Q*,I,const I*);
    void (*mul)(Mat*,const Mat*,const Mat*);
    int (*threads)(void);
} Flint;

API void load17(const Flint *op,Mat *m,const Entry *a,int panel) {
    for(I i=0;i<m->r;i++) for(I j=0;j<m->c;j++) {
        const Entry *x=a+(panel?j*m->r+i:i*m->c+j);
        I *z=m->entries+i*m->stride+j;
        int words=x->size<0?-x->size:x->size;
        op->set(z,x->data,words?words:1);
        if(x->size<0) op->neg(z,z);
    }
}

API int product17(const Flint *op,Mat *dst,const Mat *a,const Mat *b,
                  Q *out,int stride,int n,int first) {
    if(op->threads()!=1) return 0;
    op->mul(dst,a,b);
    for(I i=0;i<dst->r;i++) for(I j=0;j<2;j++)
        op->get(out+(j*n+first+i)*stride,stride,dst->entries+i*dst->stride+j);
    return 1;
}

/* Only called by PyDLL with the GIL held. The caller owns the two lists.
   Strip redundant high bytes while preserving the two's-complement sign. */
typedef void *(*FromBytes)(const U*,Q,int,int);
typedef int (*SetItem)(void*,I,void*);
typedef Long312 *(*NewLong)(I);
/* Only for the guarded CPython 3.12 layout. Populate freshly allocated,
   unpublished, multi-digit values. Small values use the normal constructor. */
static Long312 *from_words(NewLong alloc,const Q *in,int count,int *used) {
    PyDigit16 digits[280];
    Q mask=(Q)0-(in[count-1]>>63),carry=mask&1;
    int bits=0,len=0;
    Wide pending=0;
    for(int j=0;j<count;j++) {
        Q mag=(in[j]^mask)+carry;
        carry=carry && !mag;
        pending|=(Wide)mag<<bits;
        bits+=64;
        while(bits>=30) {
            digits[len++]=(PyDigit16)pending&0x3fffffff;
            pending>>=30;
            bits-=30;
        }
    }
    if(bits) digits[len++]=(PyDigit16)pending;
    while(len && !digits[len-1]) len--;
    if(len<2) return 0;
    *used=1;
    Long312 *z=alloc(len);
    if(!z) return 0;
    for(int i=0;i<len;i++) z->digits[i]=digits[i];
    z->tag=((Q)len<<3)|(mask&2);
    return z;
}

API int unpack17(FromBytes make,SetItem put,NewLong alloc,void *left,void *right,
                 const U *raw,int n,int bytes) {
    for(int i=0;i<2*n;i++,raw+=bytes) {
        int k=bytes;
        U sign=(raw[k-1]&128)?255:0;
        while(k>1 && raw[k-1]==sign && ((raw[k-2]^sign)&128)==0) k--;
        int used=0;
        void *z=0;
        if(alloc && k>8 && bytes<=1048 && bytes%8==0)
            z=from_words(alloc,(const Q*)raw,bytes/8,&used);
        if(!used) z=make(raw,k,1,1);
        if(!z || put(i<n?left:right,i%n,z)) return 0;
    }
    return 1;
}

/* Split each row into dense signed 58-bit entries and indexed exceptions.
   Under n<=512 two short dot products fit independently in signed 128 bits. */
typedef struct {
    const Entry *entries;
    I *small;
    int *indices;
} Split;
API void split17(Split *s,int rows,int n) {
    for(int i=0;i<rows;i++) {
        int *idx=s->indices+i*(n+1),count=0;
        for(int j=0;j<n;j++) {
            const Entry *x=s->entries+i*n+j;
            I u=0;
            if(x->size) {
                if((x->size==1 || x->size==-1) && x->data[0]<((Q)1<<58))
                    u=(I)x->data[0]*x->size;
                else idx[++count]=j;
            }
            s->small[i*n+j]=u;
        }
        idx[0]=count;
    }
}

static void sparse17(const Split *a,const Split *v,Q *out,int n,int lo,int hi,
                     int stride,Q *scratch,const LimbOps *ops) {
    for(int i=lo;i<hi;i++) {
        const I *row=a->small+i*n;
        const Entry *entries=a->entries+i*n;
        const int *idx=a->indices+i*(n+1);
        __int128 sum[2]={0,0};
        for(int j=0;j<n;j++) {
            sum[0]+=(__int128)row[j]*v->small[j];
            sum[1]+=(__int128)row[j]*v->small[n+j];
        }
        for(int q=0;q<2;q++) {
            const Entry *panel=v->entries+q*n;
            const int *vec=v->indices+q*(n+1);
            Q *neg=scratch+stride;
            for(int j=0;j<2*stride;j++) scratch[j]=0;
            Q *base=sum[q]<0?neg:scratch;
            Wide mag=sum[q]<0?(Wide)-sum[q]:(Wide)sum[q];
            base[0]=(Q)mag; base[1]=(Q)(mag>>64);
            /* Non-short matrix entry times any panel entry. */
            for(int u=1;u<=idx[0];u++) {
                int j=idx[u];
                Q *dst=(entries[j].size<0)^(panel[j].size<0)?neg:scratch;
                accumulate(ops,dst,entries+j,panel+j,scratch+2*stride);
            }
            /* Short, nonzero matrix entry times a non-short panel entry. */
            for(int u=1;u<=vec[0];u++) {
                int j=vec[u];
                if(!row[j]) continue;
                Q *dst=(row[j]<0)^(panel[j].size<0)?neg:scratch;
                accumulate(ops,dst,entries+j,panel+j,scratch+2*stride);
            }
            Q borrow=0;
            for(int j=0;j<stride;j++) {
                Wide d=(Wide)scratch[j]-neg[j]-borrow;
                out[(i+q*n)*stride+j]=(Q)d;
                borrow=(Q)(d>>127);
            }
        }
    }
}

/* Synchronous fork/join on the Windows thread pool. At most three
   callbacks plus the caller. Jobs and all borrowed pointers live through join. */
typedef void (*Callback)(void*,void*,void*);
typedef struct {
    void *(*create)(Callback,void*,void*);
    void (*submit)(void*);
    void (*wait)(void*,int);
    void (*close)(void*);
} Pool;

typedef struct {
    int kind,n,lo,hi,stride,t,r,blocks,ok;
    const void *op,*a,*b;
    void *out,*tmp,*dst;
} Job;

static void execute(void *instance,void *context,void *work) {
    (void)instance; (void)work;
    Job *j=context;
    int n=j->n,lo=j->lo,hi=j->hi,s=j->stride;
    j->ok=1;
    if(j->kind==4) {
        sparse17(j->a,j->b,j->out,n,lo,hi,s,j->tmp,j->op);
    } else if(j->kind==0) {
        compact16(j->a,j->b,j->out,n,lo,hi,s,j->tmp,j->op);
    } else if(j->kind==1) {
        gmp12(j->op,j->a,j->b,j->out,n,lo,hi,8*s);
    } else if(j->kind==2) {
        int m=hi-lo;
        double *a=j->tmp,*z=a+m*n;
        I *acc=(I*)(z+4*j->t*m);
        for(int i=0;i<4*j->t*m;i++) z[i]=0;
        for(int i=0;i<4*j->t*j->blocks*m;i++) acc[i]=0;
        rows16((Gemm)j->op,j->a,j->b,n,lo,m,j->t,j->r,j->blocks,a,z,acc,j->out);
    } else {
        j->ok=product17(j->op,j->dst,j->a,j->b,j->out,s,n,lo);
    }
}

API int launch17(const Pool *pool,int workers,int kind,int n,int stride,
                 int t,int r,int blocks,const void *op,const void *a,const void *b,
                 void *out,Q *scratch,void *const *matrices) {
    if(workers<1 || workers>4 || workers>n) return 0;
    Job jobs[4];
    void *handles[4];
    for(int i=0;i<workers;i++) {
        int lo=i*n/workers,hi=(i+1)*n/workers;
        jobs[i]=(Job){kind,n,lo,hi,stride,t,r,blocks,0,op,
                      kind==3?matrices[2*i]:a,b,out,scratch,
                      kind==3?matrices[2*i+1]:0};
        if(kind==0 || kind==4) scratch+=5*stride;
        if(kind==2) scratch+=(hi-lo)*(n+4*t*(1+blocks));
        handles[i]=(i+1==workers)?0:pool->create(execute,&jobs[i],0);
        if(handles[i]) pool->submit(handles[i]);
        else execute(0,&jobs[i],0);
    }
    int ok=1;
    for(int i=0;i<workers;i++) {
        if(handles[i]) {
            pool->wait(handles[i],0);
            pool->close(handles[i]);
        }
        ok &= jobs[i].ok;
    }
    return ok;
}
