/* Private adapter for stock CPython 3.12 x64, 30-bit digits. */
#include <stdint.h>
#define API __declspec(dllexport)
typedef uint64_t Q;
typedef uint32_t U;
typedef int32_t I;
typedef struct { Q refs; void *type; Q tag; U digits[]; } Long312;
typedef const void *(*Item)(const void *,int64_t);

/* Called via PyDLL with GIL held, validated lengths and immutable tuples.
   Only exact ints. Retain the parent tuple through every native read. */
API int snapshot13(Item get,const void *integer,const void *matrix,int n,const Long312 **items) {
    for(int i=0;i<n;i++) {
        const void *row=get(matrix,i);
        if(!row) return -1;
        for(int j=0;j<n;j++) {
            const Long312 *p=get(row,j);
            if(!p || p->type!=integer) return -1;
            items[i*n+j]=p;
        }
    }
    return 0;
}

/* Signed storage [-2^limit,2^limit). Account for the asymmetric low end. */
static int fits(const Long312 *p,int limit) {
    Q len=p->tag>>3;
    if(len<=(Q)(limit/30)) return 1;
    if(len!=(Q)(1+limit/30)) return 0;
    U cap=1u<<(limit%30),high=p->digits[len-1];
    if(high<cap) return 1;
    if(high>cap || (p->tag&3)!=2) return 0;
    for(Q j=0;j+1<len;j++) if(p->digits[j]) return 0;
    return 1;
}

/* No Python calls here. Only immutable sign and digit fields are read. */
API int convert13(const Long312 *const *items,int first,int end,int nn,
                  int limit,int k,int r,I *a,I *tile) {
    int radix=1<<r;
    for(int start=first;start<end;start+=16) {
        int count=end-start<16?end-start:16;
        for(int j=0;j<count;j++) {
            const Long312 *p=items[start+j];
            if(!fits(p,limit)) return 0;
            int sign=1-(int)(p->tag&3);
            int len=(int)(p->tag>>3),used=0,pos=0,carry=0;
            Q buf=0;
            for(int h=0;h<k;h++) {
                if(used<r) {
                    if(pos<len) buf|=(Q)p->digits[pos++]<<used;
                    used+=30;
                }
                int v=sign*(int)(buf&(radix-1))+carry;
                carry=(v+(radix>>1))>>r;
                tile[j*k+h]=v-carry*radix;
                buf>>=r;used-=r;
            }
            if(carry || buf || pos!=len) return 0;
        }
        for(int h=0;h<k;h++) for(int j=0;j<count;j++)
            a[h*nn+start+j]=tile[j*k+h];
    }
    return 1;
}
