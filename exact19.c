/* Stage 19 internal ABI. Same signed inputs and point order as Stage 18. */
#include "exact18.c"

/* scan16 has checked the immutable objects. Eleven full 30-bit source
   digits yield fifteen 22-bit digits with only a signed carry between groups. */
API int convert19(const Long312 *const *items,int first,int end,int nn,
                  int k,int32_t *a,int32_t *tile) {
    const int radix=1<<22,mask=radix-1;
    for(int start=first;start<end;start+=16) {
        int count=end-start<16?end-start:16;
        for(int j=0;j<count;j++) {
            const Long312 *p=items[start+j];
            int sign=1-(int)(p->tag&3),len=(int)(p->tag>>3),carry=0;
            int pos=0,h=0;
            for(;h+15<=k && pos+11<=len;h+=15,pos+=11) {
                #pragma clang loop unroll(full)
                for(int u=0;u<15;u++) {
                    int off=22*u/30,shift=22*u%30;
                    Q v=p->digits[pos+off];
                    if(shift>8) v|=(Q)p->digits[pos+off+1]<<30;
                    int d=sign*(int)((v>>shift)&mask)+carry;
                    carry=(d+radix/2)>>22;
                    tile[j*k+h+u]=d-carry*radix;
                }
            }
            Q buf=0;
            int used=0;
            for(;h<k;h++) {
                if(used<22) {
                    if(pos<len) buf|=(Q)p->digits[pos++]<<used;
                    used+=30;
                }
                int d=sign*(int)(buf&mask)+carry;
                carry=(d+radix/2)>>22;
                tile[j*k+h]=d-carry*radix;
                buf>>=22;
                used-=22;
            }
            if(buf || carry || pos!=len) return 0;
        }
        for(int h=0;h<k;h++) for(int j=0;j<count;j++)
            a[h*nn+start+j]=tile[j*k+h];
    }
    return 1;
}

/* One partition per point, shared by all workers and all left planes.
   norm * 2^21 times each panel column's partial L1 sum must fit 2^53. */
API int cuts19(const double *b,int n,int t,int *cuts) {
    if(n<1 || n>512 || t<1 || t>63) return 0;
    for(int p=0;p<5;p++) {
        Q norm=0;
        for(int h=0;h<3;h++) {
            int x=weights3[p][h];
            norm+=x<0?-x:x;
        }
        Q limit=((Q)1<<32)/norm;
        const double *right=b+p*n*2*t;
        int *cut=cuts+16*p,pieces=0;
        cut[0]=0;
        while(cut[pieces]<n) {
            Q total[126];
            for(int h=0;h<2*t;h++) total[h]=0;
            int end=cut[pieces];
            for(;end<n;end++){
                Q peak=0;
                for(int h=0;h<2*t;h++){
                    I x=(I)right[end*2*t+h];
                    total[h]+=(Q)(x<0?-x:x);
                    if(total[h]>peak) peak=total[h];
                }
                if(peak>limit) break;
            }
            if(end==cut[pieces] || pieces==15) return 0;
            cut[++pieces]=end;
        }
    }
    return 1;
}

/* Each worker owns its scratch and output rows. Overwrite z with each GEMM,
   sum exact pieces modulo 2^64 and interpolate only once per point. */
API int rows19(Gemm gemm,const int32_t *mat,const double *b,int n,int first,int rows,
               int t,const int *cuts,double *a,double *z,Q *acc,U *dst) {
    if(n<1 || n>512 || t<1 || t>63 || first<0 || rows<1 || first+rows>n) return 0;
    const int k=3*t,pitch=t*n*n,count=rows*n,r=22;
    Q *sums=acc+4*k*rows;
    for(int p=0;p<5;p++) {
        const double *right=b+p*n*2*t;
        const int *cut=cuts+16*p;
        for(int j=0;j<t;j++) {
            const int32_t *src=mat+j*n*n+first*n;
            switch(p) {
            case 0: for(int i=0;i<count;i++) a[i]=src[i];break;
            case 1: for(int i=0;i<count;i++) a[i]=src[i+2*pitch];break;
            case 2: for(int i=0;i<count;i++) a[i]=src[i]+src[i+pitch]+src[i+2*pitch];break;
            case 3: for(int i=0;i<count;i++) a[i]=src[i]-src[i+pitch]+src[i+2*pitch];break;
            case 4: for(int i=0;i<count;i++) a[i]=src[i]+2*src[i+pitch]+4*src[i+2*pitch];break;
            }

            for(int q=0;cut[q]<n;q++){
                int off=cut[q],len=cut[q+1]-off;
                gemm(101,111,111,rows,2*t,len,1.0,a+off,n,right+off*2*t,2*t,0.0,z,2*t);
                for(int i=0;i<rows;i++) {
                    const double *src=z+2*t*i;
                    Q *out=sums+i*4*t+2*j;
                    for(int h=0;h<2*t;h++) out[h]+=(Q)(I)src[h];
                }
            }
        }
        for(int i=0;i<rows;i++) {
            Q *band=sums+i*4*t;
            for(int h=0;h<5;h++) {
                Q w=(Q)recomb3[p][h];
                if(!w) continue;
                Q *out=acc+i*4*k+2*t*h;
                for(int j=0;j<4*t;j++) out[j]+=w*band[j];
            }
            for(int j=0;j<4*t;j++) band[j]=0;
        }
    }
    int ow=(2*k+1)*r/8;
    for(int i=0;i<2*rows;i++) {
        U *out=dst+(first+i%rows+(i/rows)*n)*ow;
        I carry=0;
        Q buf=0;
        int used=0;
        for(int j=0;j<=2*k;j++) {
            if(j<2*k) {
                /* The signed numerator after cancellation fits in 64 bits. */
                I value=(I)acc[(i%rows)*4*k+2*j+i/rows];
                if(value%6) return 0;
                carry+=value/6;
            }
            buf|=((Q)carry&(((Q)1<<r)-1))<<used;
            used+=r;
            while(used>=8) {
                *out++=(U)buf;
                buf>>=8; used-=8;
            }
            carry>>=r;
        }
    }
    return 1;
}
