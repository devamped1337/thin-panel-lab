/* Stage 21 private Windows x64 ABI. Inputs are checked by the Stage 16
   snapshot. Evaluation and scaled inverse tables come from select21.py. */
#include "exact16.c"

enum { R=23, B=1<<R, HALF=B/2, CHUNK=256, D=6 };

API int prepare21(const Long312 *const *items,int first,int end,int nn,int limit,
                  int d,int t,const int *restrict weights,int32_t *restrict mat,int32_t *restrict scratch) {
    if(d!=D || t<23 || t>30 || first<0 || first>end || end>nn) return 0;
    int k=D*t,l=t+1;
    int32_t *tile=scratch+k*CHUNK,*carry=tile+16*k;
    for(int start=first;start<end;start+=CHUNK) {
        int m=end-start<CHUNK?end-start:CHUNK;
        if(!convert13(items+start,0,m,m,limit,k,R,scratch,tile)) return 0;
        for(int p=0;p<2*D-1;p++) {
            const int *w=weights+p*D;
            int32_t *dst=mat+p*l*nn+start;
            /* Points zero and infinity just select the two end blocks. */
            if(p<2) {
                const int32_t *src=scratch+p*(D-1)*t*m;
                for(int j=0;j<t;j++) for(int i=0;i<m;i++) dst[j*nn+i]=src[j*m+i];
                for(int i=0;i<m;i++) dst[t*nn+i]=0;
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
                    dst[j*nn+i]=v-carry[i]*B;
                }
            }
            for(int i=0;i<m;i++) dst[t*nn+i]=carry[i];
        }
    }
    return 1;
}

API int panel21(const U *raw,int n,int width,int d,int t,const int *weights,
                 double *b,double *tile) {
    if(d!=D || t<23 || t>30 || n<192 || n>512 || width<385 || width>513) return 0;
    int l=t+1;
    for(int i=0;i<2*n;i++) {
        digits(raw+i*width,width,d*t,R,tile,1);
        for(int p=0;p<2*d-1;p++) {
            double *out=b+2*l*(p*n+i%n)+i/n;
            int carry=0;
            for(int j=0;j<t;j++) {
                int v=carry;
                for(int h=0;h<d;h++) v+=weights[p*d+h]*(int)tile[h*t+j];
                carry=(v+HALF)>>R;
                out[2*j]=v-carry*B;
            }
            out[2*t]=carry;
        }
    }
    return 1;
}

/* Each worker receives a zero-initialised accumulator followed by a reusable
   convolution band. One binary64 dot is bounded by 512 * 2^44 = 2^53. */
API int rows21(Gemm gemm,const int32_t *mat,const double *b,int n,int first,int m,
               int d,int t,const int *inverse,double *a,double *z,I *acc,U *dst) {
    if(d!=D || t<23 || t>30 || n<192 || n>512 || first<0 || m<1 || first+m>n) return 0;
    int l=t+1,points=2*d-1,stride=2*d*t+4,ow=stride*R/8;
    I *band=acc+2*stride*m;
    for(int p=0;p<points;p++) {
        for(int i=0;i<4*l*m;i++) band[i]=0;
        for(int j=0;j<l;j++) {
            const int32_t *src=mat+(p*l+j)*n*n+first*n;
            for(int i=0;i<m*n;i++) a[i]=src[i];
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
