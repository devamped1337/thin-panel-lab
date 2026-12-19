/* Five evaluation points 0, infinity, 1, -1 and 2.
   Recombination rows are six times the inverse interpolation map, transposed. */
#include "exact16.c"

/* Already checked by the Stage 16 snapshot. Two base-2^30 magnitude
   digits give three base-2^20 digits before balancing. k is divisible by 3. */
API int convert18(const Long312 *const *items,int first,int end,int nn,
                  int k,int32_t *a,int32_t *tile) {
    const int radix=1<<20,mask=radix-1;
    for(int start=first;start<end;start+=16) {
        int count=end-start<16?end-start:16;
        for(int j=0;j<count;j++) {
            const Long312 *p=items[start+j];
            int sign=1-(int)(p->tag&3),len=(int)(p->tag>>3),carry=0;
            if(len>2*(k/3)) return 0;
            for(int u=0;u<k/3;u++) {
                Q buf=2*u<len?p->digits[2*u]:0;
                if(2*u+1<len) buf|=(Q)p->digits[2*u+1]<<30;
                for(int q=0;q<3;q++) {
                    int v=sign*(int)(buf&mask)+carry;
                    carry=(v+radix/2)>>20;
                    tile[j*k+3*u+q]=v-carry*radix;
                    buf>>=20;
                }
            }
            if(carry) return 0;
        }
        for(int h=0;h<k;h++) for(int j=0;j<count;j++)
            a[h*nn+start+j]=tile[j*k+h];
    }
    return 1;
}

static const int weights3[5][3]={{1,0,0},{0,0,1},{1,1,1},{1,-1,1},{1,2,4}};
static const int recomb3[5][2*3-1]={{6,-3,-6,3,0},{0,12,-6,-12,6},{0,6,3,-3,0},{0,-2,3,-1,0},{0,-1,0,1,0}};
API void panel3(const U *src,int n,int w,int t,int r,double *b,double *tile) {
    for(int i=0;i<2*n;i++) {
        digits(src+i*w,w,3*t,r,tile,1);
        for(int p=0;p<5;p++) for(int j=0;j<t;j++) {
            int v=0;
            for(int q=0;q<3;q++) v+=weights3[p][q]*(int)tile[q*t+j];
            b[((p*n+i%n)*t+j)*2+i/n]=v;
        }
    }
}
API int rows3(Gemm gemm,const int32_t *mat,const double *b,int n,int first,int rows,
                int t,int r,double *a,double *z,I *acc,U *dst) {
    if(r!=20 || n<1 || n>512 || t<1 || t>69) return 0;
    int k=3*t,pitch=t*n*n,count=rows*n;
    for(int p=0;p<5;p++) {
        int norm=0;
        for(int i=0;i<3;i++) {int v=weights3[p][i];norm+=v<0?-v:v;}
        int step=(1<<15)/(n*norm*norm);
        if(!step) return 0;
        for(int start=0;start<t;start+=step){
            int end=start+step<t?start+step:t;
            for(int j=start;j<end;j++) {
                const int32_t *src=mat+j*n*n+first*n;
                switch(p) {
                case 0: for(int i=0;i<count;i++) a[i]=src[i];break;
                case 1: for(int i=0;i<count;i++) a[i]=src[i+2*pitch];break;
                case 2: for(int i=0;i<count;i++) a[i]=src[i]+src[i+pitch]+src[i+2*pitch];break;
                case 3: for(int i=0;i<count;i++) a[i]=src[i]-src[i+pitch]+src[i+2*pitch];break;
                case 4: for(int i=0;i<count;i++) a[i]=src[i]+2*src[i+pitch]+4*src[i+2*pitch];break;
                }
                gemm(101,111,111,rows,2*t,n,1.0,a,n,b+p*n*2*t,2*t,1.0,z+2*j,4*t);
            }
            for(int i=0;i<rows;i++) {
                double *band=z+i*4*t;
                for(int h=0;h<2*3-1;h++) {
                    I w=recomb3[p][h];
                    if(!w) continue;
                    I *out=acc+i*4*k+2*t*h;
                    for(int j=2*start;j<2*(end+t-1);j++) out[j]+=w*(I)band[j];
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
            if(j<2*k) {
                I value=acc[(i%rows)*4*k+2*j+i/rows];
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
