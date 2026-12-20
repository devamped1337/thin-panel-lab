/* Stage 22 internal ABI. Each row worker owns a contiguous slice of the
   cache. Plane groups hold 32 entries as eight parallel 96-bit words.
   A final partial group stores consecutive little-endian signed triples.
   CHUNK must not split any complete group. */
#include "exact21.c"

_Static_assert(CHUNK%32==0,"cache chunk alignment");

typedef uint32_t U8 __attribute__((vector_size(32), aligned(1), may_alias));
typedef int32_t V8 __attribute__((vector_size(32), aligned(1), may_alias));
typedef double D8 __attribute__((vector_size(64), aligned(1), may_alias));

static inline void pack(U *restrict dst,const int32_t *restrict src,int count) {
    int i=0;
    for(;i+32<=count;i+=32) {
        const V8 *s=(const V8*)(src+i);
        U8 *p=(U8*)(dst+3*i);
        U8 a=(U8)s[0],b=(U8)s[1],c=(U8)s[2],d=(U8)s[3];
        p[0]=(a&0xffffff)|(b<<24);
        p[1]=((b>>8)&0xffff)|(c<<16);
        p[2]=((c>>16)&255)|(d<<8);
    }
    for(;i<count;i++) {
        dst[3*i]=(U)src[i];
        dst[3*i+1]=(U)(src[i]>>8);
        dst[3*i+2]=(U)(src[i]>>16);
    }
}

static inline void unpack(double *restrict dst,const U *restrict src,int count) {
    int i=0;
    for(;i+32<=count;i+=32) {
        const U8 *p=(const U8*)(src+3*i);
        D8 *s=(D8*)(dst+i);
        U8 x=p[0],y=p[1],z=p[2];
        s[0]=__builtin_convertvector((V8)(x<<8)>>8,D8);
        s[1]=__builtin_convertvector((V8)(x>>24)|((V8)(y<<16)>>8),D8);
        s[2]=__builtin_convertvector((V8)(y>>16)|((V8)(z<<24)>>8),D8);
        s[3]=__builtin_convertvector((V8)z>>8,D8);
    }
    for(;i<count;i++) dst[i]=src[3*i]+256*src[3*i+1]+65536*(int8_t)src[3*i+2];
}

/* Eight independent carry chains. Input digits are 30-bit magnitudes. */
static int decode22(const Long312 *const *items,int m,int limit,int k,
                    int32_t *restrict a,int32_t *restrict tile) {
    int i=0;
    int digits=(R*k+29)/30;
    for(;i+8<=m;i+=8) {
        V8 sign;
        for(int lane=0;lane<8;lane++) {
            const Long312 *v=items[i+lane];
            if(!fits(v,limit)) return 0;
            sign[lane]=1-(int)(v->tag&3);
            int len=(int)(v->tag>>3);
            if(len>digits) return 0;
            int j=0;
            for(;j<len;j++) tile[8*j+lane]=v->digits[j];
            for(;j<=digits;j++) tile[8*j+lane]=0;
        }
        const U8 *src=(const U8*)tile;
        V8 carry={0};
        for(int j=0;j<k;j++) {
            int q=j*R/30,shift=j*R%30;
            U8 bits=(src[q]>>shift)|(src[q+1]<<(30-shift));
            V8 v=(V8)(bits&(B-1))*sign+carry;
            carry=(v+HALF)>>R;
            *(V8*)(a+j*m+i)=v-carry*B;
        }
        for(int lane=0;lane<8;lane++) if(carry[lane]) return 0;
    }
    return i==m || convert13(items+i,0,m-i,m,limit,k,R,a+i,tile);
}

API int prepare22(const Long312 *const *items,int first,int end,int nn,int limit,
                  int d,int t,const int *restrict weights,U *restrict mat,int32_t *restrict scratch) {
    if(d!=D || t<23 || t>30 || first<0 || first>end || end>nn || nn>512*512 ||
       limit<3079 || limit>4103 || t!=(limit+1)/(D*R)+1) return 0;
    int k=D*t,matrix=end-first;
    mat+=first*(33*t+12);
    int32_t *tile=scratch+k*CHUNK,*carry=tile+16*k,*tmp=carry+CHUNK;
    for(int start=first;start<end;start+=CHUNK) {
        int m=end-start<CHUNK?end-start:CHUNK;
        if(!decode22(items+start,m,limit,k,scratch,tile)) return 0;
        for(int p=0;p<2*D-1;p++) {
            const int *w=weights+p*D;
            U *dst=mat+3*(p*t*matrix+start-first);
            /* Points zero and infinity just select the two end blocks. */
            if(p<2) {
                const int32_t *src=scratch+p*(D-1)*t*m;
                for(int j=0;j<t;j++) pack(dst+3*j*matrix,src+j*m,m);
                continue;
            }
            for(int i=0;i<m;i++) carry[i]=0;
            for(int j=0;j<t;j++) {
                const int32_t *src=scratch+j*m;
                for(int i=0;i<m;i++) {
                    int v=carry[i];
                    #pragma clang loop unroll(full)
                    for(int h=0;h<D;h++) v+=w[h]*src[h*t*m+i];
                    carry[i]=(v+HALF)>>R;
                    tmp[i]=v-carry[i]*B;
                }
                pack(dst+3*j*matrix,tmp,m);
            }
            /* Six narrow carry planes, then three little-endian 16-bit
               planes. Points 0 and infinity have an implicit zero carry. */
            U *tail=mat+33*t*matrix;
            if(p<8) {
                U *out=tail+(p-2)*matrix+start-first;
                for(int i=0;i<m;i++) out[i]=(U)carry[i];
            } else {
                U *out=tail+6*matrix+2*((p-8)*matrix+start-first);
                for(int i=0;i<m;i++) {
                    out[2*i]=(U)carry[i];
                    out[2*i+1]=(U)(carry[i]>>8);
                }
            }
        }
    }
    return 1;
}

/* Each worker receives a zero-initialised accumulator followed by a reusable
   convolution band. One binary64 dot is bounded by 512 * 2^44 = 2^53. */
API int rows22(Gemm gemm,const U *mat,const double *b,int n,int first,int m,
               int d,int t,const int *inverse,double *a,double *z,I *acc,U *dst) {
    if(d!=D || t<23 || t>30 || n<192 || n>512 || first<0 || m<1 || first+m>n) return 0;
    int l=t+1,points=2*d-1,stride=2*d*t+4,ow=stride*R/8;
    mat+=first*n*(33*t+12);
    int entries=n*m;
    const U *tail=mat+33*t*entries;
    I *band=acc+2*stride*m;
    for(int p=0;p<points;p++) {
        for(int i=0;i<4*l*m;i++) band[i]=0;
        for(int j=0;j<(p<2?t:l);j++) {
            if(j<t) {
                unpack(a,mat+3*(p*t+j)*entries,entries);
            } else if(p<8) {
                const U *src=tail+(p-2)*entries;
                for(int i=0;i<entries;i++) a[i]=(int8_t)src[i];
            } else {
                const U *src=tail+(6+2*(p-8))*entries;
                for(int i=0;i<entries;i++) a[i]=src[2*i]+256*(int8_t)src[2*i+1];
            }
            gemm(101,111,111,m,2*l,n,1.0,a,n,b+2*l*p*n,2*l,0.0,z,2*l);
            for(int i=0;i<m;i++) {
                I *out=band+4*l*i+2*j;
                for(int h=0;h<2*l;h++) out[h]+=(I)z[2*l*i+h];
            }
        }
        /* Carry each point product before applying large interpolation weights.
           The extra carry belongs at digit 2*l relative to each output block. */
        for(int i=0;i<m;i++) {
            I *part=band+4*l*i;
            for(int q=0;q<2;q++) {
                I carry=0;
                for(int j=q;j<4*l;j+=2) {
                    I v=part[j]+carry;
                    carry=(v+HALF)>>R;
                    part[j]=v-carry*B;
                }
                for(int h=0;h<points;h++)
                    acc[2*stride*i+q+4*l+2*h*t]+=carry*inverse[p*points+h];
            }
            for(int h=0;h<points;h++) {
                I weight=inverse[p*points+h];
                if(!weight) continue;
                I *out=acc+2*stride*i+2*h*t;
                for(int j=0;j<4*l;j++) out[j]+=weight*part[j];
            }
        }
    }
    for(int i=0;i<2*m;i++) {
        U *out=dst+(first+i%m+(i/m)*n)*ow;
        I carry=0;
        Q buf=0;
        int used=0;
        for(int j=0;j<stride;j++) {
            carry+=acc[(i%m)*2*stride+2*j+i/m];
            buf|=((Q)carry&(B-1))<<used;
            used+=R;
            while(used>=8) {
                *out++=(U)buf;
                buf>>=8; used-=8;
            }
            carry>>=R;
        }
        /* All bits beyond the emitted signed bytes must be sign extension. */
        I sign=(out[-1]&128)?-1:0;
        if(carry!=sign || buf!=((Q)sign&(((Q)1<<used)-1))) return 0;
    }
    return 1;
}
