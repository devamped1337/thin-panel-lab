/* Exact two-column integer multiplication. Internal ABI for exact10.py only.
   Signed top digit, radix 2^48, 2^52 or 2^54. Coefficientwise convolution, one carry pass. */
#include <stdint.h>
#define memcpy __builtin_memcpy
void *memset(void *ptr,int byte,__SIZE_TYPE__ size) {
    unsigned char *p=ptr;
    for(__SIZE_TYPE__ i=0;i<size;i++) p[i]=(unsigned char)byte;
    return ptr;
}
typedef int64_t I;
/* Build with -fwrapv. Intermediate coefficients may wrap. Stage 9
   cancels them modulo 2^128 before signed carry propagation. */
typedef __int128 W;
#define API __declspec(dllexport)
#define KMAX 86

static void unpack(I *a,const unsigned char *p,int count,int k,int bits) {
    const int width=k*bits/8;
    const uint64_t mask=((uint64_t)1<<bits)-1;
    for(int i=0;i<count;i++,p+=width) {
        for(int j=0;j<k;j++) {
            int shift=j*bits, off=shift/8;
            uint64_t v=0;
            if(off+8<=width) memcpy(&v,p+off,8);
            else {
                for(int u=0;u<width-off;u++) v|=(uint64_t)p[off+u]<<(8*u);
                if(p[width-1]&128) v|=~(uint64_t)0<<(8*(width-off));
            }
            *a++ = (I)((v>>(shift%8))&mask);
        }
        if(a[-1]>>(bits-1)) a[-1]-=(I)1<<bits;
    }
}

static void pack(unsigned char *p,const W *a,int count,int k,int bits) {
    const uint64_t mask=((uint64_t)1<<bits)-1;
    for(int i=0;i<count;i++) {
        W carry=0;
        uint64_t buf=0;
        int used=0;
        for(int j=0;j<=2*k;j++) {
            if(j<2*k) carry+=*a++;
            buf|=((uint64_t)carry&mask)<<used;
            used+=bits;
            while(used>=8) {
                *p++=(unsigned char)buf;
                used-=8;
                buf>>=8;
            }
            carry >>= bits;
        }
    }
}

static inline int id(int a,int b) {
    return a<b ? b*(b+1)/2+a : a*(a+1)/2+b;
}
static inline void inc(I *out,const I *a,int k) {
    for(int j=0;j<k;j++) out[j]+=a[j];
}
static inline void product(W *restrict out,const I *a,const I *b,int k) {
    for(int i=0;i<k;i++)
        for(int j=0;j<k;j++) out[i+j]+=(W)a[i]*b[j];
}

API void prepare10(I *a,const unsigned char *raw,int n,int k,int m,int bits) {
    unpack(a,raw,n*n,k,bits);
    if(!m) return;
    I *left=a+n*n*k,*right=left+n*m*k;
    memset(left,0,2*n*m*k*sizeof(I));
    for(int b=0;b<m;b++) for(int c=0;c<=b;c++) {
        int j=id(b,c);
        if(j>=n) break;
        for(int i=0;i<n;i++) {
            const I *u=a+(i*n+j)*k,*v=a+(j*n+i)*k;
            I *l=left+i*m*k,*r=right+i*m*k;
            inc(l,u,k); inc(r,v,k);
            if(b) { inc(l+b*k,u,k); inc(r+b*k,v,k); }
            if(c) { inc(l+c*k,u,k); inc(r+c*k,v,k); }
        }
    }
}

static void groups(const I *a,const I *d,const I *y,W *f,W *s,int n,int k,int m) {
    const int w=2*k;
    I z[KMAX],total[KMAX],v[KMAX];
    W *delta=s+n*w,*p=delta+w;
    for(int h=0;h<m;h++) for(int g=0;g<=h;g++)
    for(int b=0;b<=g;b++) for(int c=0;c<=b;c++) {
        int r[6]={id(c,b),id(g,h),id(c,g),id(b,h),id(c,h),id(b,g)};
        if(r[1]>=n && r[3]>=n && r[4]>=n) continue;
        memset(z,0,k*sizeof(I));
        memset(total,0,k*sizeof(I));
        memset(delta,0,w*sizeof(W));
        for(int t=0;t<6;t++) if(r[t]<n) inc(z,y+r[t]*k,k);
        for(int t=0;t<6;t++) {
            int i=r[t],j=r[t^1];
            if(i>=n || j>=n) continue;
            int dup=0;
            for(int u=0;u<t;u++) dup|=(i==r[u]);
            if(dup) continue;
            const I *val=a+(i*n+j)*k;
            inc(total,val,k);
            for(int u=0;u<k;u++) v[u]=z[u]+d[j*k+u];
            memset(p,0,w*sizeof(W));
            product(p,val,v,k);
            for(int u=0;u<w;u++) {
                f[i*w+u]+=p[u];
                delta[u]+=p[u];
            }
        }
        for(int u=0;u<k;u++) z[u]=-z[u];
        product(delta,total,z,k);
        for(int t=0;t<6;t++) if(r[t]<n)
            for(int u=0;u<w;u++) s[r[t]*w+u]+=delta[u];
    }
}

static void correct(const I *a,const I *d,const I *y,W *f,W *s,int n,int k,int m) {
    int w=2*k;
    I h0[KMAX],v[KMAX];
    W *anchor=s+n*w,*val=anchor+w;
    const I *l=a+n*n*k,*r=l+n*m*k;
    for(int b=0;b<m;b++) for(int c=0;c<=b;c++) {
        int i=id(c,b);
        if(i>=n) break;
        int x=id(c,0),z=id(b,0);
        for(int u=0;u<k;u++) {
            h0[u]=y[x*k+u]+y[z*k+u];
            v[u]=-y[i*k+u]-2*h0[u];
        }
        product(f+i*w,l,v,k);
        memset(val,0,w*sizeof(W));
        product(val,r,d+i*k,k);
        for(int u=0;u<w;u++) {
            s[i*w+u]-=val[u];
            anchor[u]=2*val[u];
        }
        l+=k; r+=k;
        for(int t=1;t<m;t++,l+=k,r+=k) {
            int j=id(c,t),q=id(b,t);
            for(int u=0;u<k;u++) v[u]=h0[u]-(j<n?y[j*k+u]:0)-(q<n?y[q*k+u]:0);
            product(f+i*w,l,v,k);
            memset(val,0,w*sizeof(W));
            product(val,r,d+i*k,k);
            for(int u=0;u<w;u++) {
                anchor[u]-=val[u];
                if(j<n) s[j*w+u]-=val[u];
                if(q<n) s[q*w+u]-=val[u];
            }
        }
        for(int u=0;u<w;u++) {
            s[x*w+u]-=anchor[u];
            s[z*w+u]-=anchor[u];
        }
    }
}

API void apply10(const I *a,const unsigned char *raw,unsigned char *out,
                 I *xy,W *f,int n,int k,int m,int bits) {
    unpack(xy,raw,2*n,k,bits);
    I *y=xy+n*k;
    int w=2*k;
    W *s=f+n*w;
    memset(f,0,2*n*w*sizeof(W));
    if(!m) {
        for(int i=0;i<n;i++) for(int j=0;j<n;j++) {
            product(f+i*w,a+(i*n+j)*k,xy+j*k,k);
            product(s+i*w,a+(i*n+j)*k,y+j*k,k);
        }
    } else {
        for(int i=0;i<n*k;i++) xy[i]-=y[i];
        groups(a,xy,y,f,s,n,k,m);
        correct(a,xy,y,f,s,n,k,m);
        for(int i=0;i<n*w;i++) s[i]=f[i]-s[i];
    }
    pack(out,f,2*n,k,bits);
}
