/* Stage 23. Reuse the checked 23-bit input and Stage 22 packed planes. */
#include "exact22.c"

static int valid23(int d,int t) {
    return (d==7 && t>=20 && t<=26) || (d==8 && t>=17 && t<=23);
}

API int prepare23(const Long312 *const *items,int first,int end,int nn,int limit,
                  int d,int t,const int *restrict weights,U *restrict mat,int32_t *restrict scratch) {
    if(!valid23(d,t) || first<0 || first>end || end>nn || nn>512*512 ||
       limit<3079 || limit>4103 || t!=(limit+1)/(d*R)+1) return 0;
    int k=d*t,matrix=end-first,points=2*d-1;
    /* Leading zero planes in the infinity block beyond the signed guard. */
    int skip=k-((limit+1)/R+1);
    mat+=first*(3*(points*t-skip)+2*points-10);
    int32_t *tile=scratch+k*CHUNK,*carry=tile+16*k,*tmp=carry+CHUNK;
    for(int start=first;start<end;start+=CHUNK) {
        int m=end-start<CHUNK?end-start:CHUNK;
        if(!decode22(items+start,m,limit,k,scratch,tile)) return 0;
        for(int p=0;p<points;p++) {
            const int *w=weights+p*d;
            U *dst=mat+3*((p*t-(p>=2?skip:0))*matrix+start-first);
            /* Points zero and infinity just select the two end blocks. */
            if(p<2) {
                const int32_t *src=scratch+p*(d-1)*t*m;
                for(int j=0;j<t-(p==1?skip:0);j++) pack(dst+3*j*matrix,src+j*m,m);
                continue;
            }
            for(int i=0;i<m;i++) carry[i]=0;
            for(int j=0;j<t;j++) {
                const int32_t *src=scratch+j*m;
                if(p<8) {
                    for(int i=0;i<m;i++) {
                        int v=carry[i];
                        #pragma clang loop unroll(full)
                        for(int h=0;h<7;h++) v+=w[h]*src[h*t*m+i];
                        if(d==8) v+=w[7]*src[7*t*m+i];
                        carry[i]=(v+HALF)>>R;
                        tmp[i]=v-carry[i]*B;
                    }
                } else {
                    for(int i=0;i<m;i++) {
                        /* The larger evaluation coefficients require 64 bits. */
                        I v=carry[i];
                        #pragma clang loop unroll(full)
                        for(int h=0;h<7;h++) v+=(I)w[h]*src[h*t*m+i];
                        if(d==8) v+=(I)w[7]*src[7*t*m+i];
                        carry[i]=(int)((v+HALF)>>R);
                        tmp[i]=(int)(v-(I)carry[i]*B);
                    }
                }
                pack(dst+3*j*matrix,tmp,m);
            }
            /* Six narrow carry planes, then little-endian 16-bit
               planes. Points 0 and infinity have an implicit zero carry. */
            U *tail=mat+3*(points*t-skip)*matrix;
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

API int panel23(const U *raw,int n,int width,int d,int t,const int *weights,
                double *b,double *tile) {
    if(!valid23(d,t) || n<192 || n>512 || width<385 || width>513 ||
       t!=8*width/(d*R)+1) return 0;
    int l=t+1;
    for(int i=0;i<2*n;i++) {
        digits(raw+i*width,width,d*t,R,tile,1);
        for(int p=0;p<2*d-1;p++) {
            double *out=b+2*l*(p*n+i%n)+i/n;
            I carry=0;
            for(int j=0;j<t;j++) {
                I v=carry;
                for(int h=0;h<d;h++) v+=(I)weights[p*d+h]*(int)tile[h*t+j];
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
API int rows23(Gemm gemm,const U *mat,const double *b,int n,int first,int m,
               int d,int t,int skip,const I *inverse,double *a,double *z,I *acc,U *dst) {
    if(!valid23(d,t) || skip<0 || skip>=d || n<192 || n>512 || first<0 || m<1 || first+m>n) return 0;
    int l=t+1,points=2*d-1,stride=2*d*t+4,ow=stride*R/8;
    mat+=first*n*(3*(points*t-skip)+2*points-10);
    int entries=n*m;
    const U *tail=mat+3*(points*t-skip)*entries;
    I *band=acc+2*stride*m;
    for(int p=0;p<points;p++) {
        for(int i=0;i<4*l*m;i++) band[i]=0;
        int active=p==0?t:p==1?t-skip:l;
        for(int j=0;j<active;j++) {
            if(j<t) {
                unpack(a,mat+3*(p*t+j-(p>=2?skip:0))*entries,entries);
            } else if(p<8) {
                const U *src=tail+(p-2)*entries;
                for(int i=0;i<entries;i++) a[i]=(int8_t)src[i];
            } else {
                const U *src=tail+(6+2*(p-8))*entries;
                for(int i=0;i<entries;i++) a[i]=src[2*i]+256*(int8_t)src[2*i+1];
            }
            gemm(101,111,111,m,2*active,n,1.0,a,n,b+2*l*p*n,2*l,0.0,z,2*l);
            for(int i=0;i<m;i++) {
                I *out=band+4*l*i+2*j;
                for(int h=0;h<2*active;h++) out[h]+=(I)z[2*l*i+h];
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
                for(int h=0;h<points;h++) {
                    int off=2*stride*i+q+4*l+2*h*t;
                    acc[off]+=carry*inverse[p*points+h];
                    if(d==8) acc[off+2]+=carry*inverse[points*points+p*points+h];
                }
            }
            for(int h=0;h<points;h++) {
                I weight=inverse[p*points+h];
                /* For eight blocks, accumulate the second weight at j+1
                   to avoid multiplying the full coefficient by a digit. */
                I high=d==8?inverse[points*points+p*points+h]:0;
                if(!weight && !high) continue;
                I *out=acc+2*stride*i+2*h*t;
                if(high) {
                    out[0]+=weight*part[0];
                    out[1]+=weight*part[1];
                    for(int j=2;j<4*l;j++) out[j]+=weight*part[j]+high*part[j-2];
                    out[4*l]+=high*part[4*l-2];
                    out[4*l+1]+=high*part[4*l-1];
                } else {
                    for(int j=0;j<4*l;j++) out[j]+=weight*part[j];
                }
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
