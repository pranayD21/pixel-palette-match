/* Algebraic screening followed by the original score on numerical ties. */
#include "../solver/prune.c"
#include <string.h>
#include "rotation.inc"

static double precise(const Lab *p, const Lab *q) {
    Chroma c=chroma_terms(p,q);
    return full_sq(lightness_sq(p,q),c,sqrt(amplitude_sq(c.mean)));
}

/* Unit-vector bisector gives the circular hue midpoint. The signed chord
   equals twice the sine of half the signed difference of hues. */
static double algebraic(double light, Chroma c, double amp) {
    if(c.c1==0 || c.c2==0) return light+c.chroma*c.chroma;
    double ax=c.a1/c.c1, ay=c.b1/c.c1, bx=c.a2/c.c2, by=c.b2/c.c2;
    double hx=ax+bx, hy=ay+by, len2=hx*hx+hy*hy;
    if(len2<1e-6) return full_sq(light,c,amp);
    double inv=1/sqrt(len2), cs=hx*inv, sn=hy*inv;
    double c2=2*cs*cs-1, s2=2*cs*sn;
    double c3=c2*cs-s2*sn, s3=c2*sn+s2*cs;
    double c4=2*c2*c2-1, s4=2*c2*s2;
    double t=1-.17*(.86602540378443865*cs+.5*sn)+.24*c2
             +.32*(.99452189536827329*c3-.10452846326765347*s3)
             -.20*(.45399049973954679*c4+.89100652418836790*s4);
    double h=copysign(sqrt(c.c1*c.c2*(square(ax-bx)+square(ay-by))),ax*by-ay*bx)
             /(1+.015*c.mean*t);
    if(cs>0 && fabs(sn)<1e-7) return full_sq(light,c,amp);
    double rot=0;
    if(sn<0 || cs<0){
        /* In the other quadrant the published Gaussian is below 2e-24. */
        double v=(1 + cs*.08715574274765817 - sn*.9961946980917455)*512;
        int cell=(int)fmax(0,fmin(1023,v));
        double t=2*(v-cell)-1;
        const double *r=rotations[cell];
        rot=-2*amp*((r[3]*t+r[2])*t*t + r[1]*t+r[0]);
    }
    return light+square(c.chroma)+square(h)+rot*c.chroma*h;
}

static int find_winner(const Lab *p,const Lab *palette,int k,int seed) {
    double best=precise(p,palette+seed);
    int winner=seed;
    for(int i=0;i<k;i++){
        if(i==seed)continue;
        const Lab *q=palette+i;
        double light=lightness_sq(p,q);
        if(light>cutoff(best)+0.025)continue;
        Chroma c=chroma_terms(p,q);
        double amp2=amplitude_sq(c.mean),chroma2=square(c.chroma);
        if(light+(1-.75*amp2)*chroma2>cutoff(best)+0.025) continue;
        double amp=sqrt(amp2);
        double dh2=fmax(0,square(c.a1-c.a2)+square(c.b1-c.b2)-square(c.dc));
        if(light+(1-.86602540378443865*amp)*(chroma2+dh2/square(1+.02895*c.mean))>cutoff(best)+0.025)continue;
        double v=algebraic(light,c,amp);
        if(fabs(v-best)<0.05){
            v=full_sq(light,c,amp);
            best=precise(p,palette+winner);
        }
        if(v<best || (v==best && i<winner)){ best=v;winner=i; }
    }
    return winner;
}

int angular(size_t n,const uint8_t *pixels,size_t k,const uint8_t *palette,uint8_t *out) {
    if(!n)return 0;
    if(k<2 || k>256 || !pixels || !palette || !out || n>SIZE_MAX/3)return -1;
    double linear[256]={0};
    Lab labs[256];
    for(size_t j=0;j<k;j++)labs[j]=to_lab(palette+3*j,linear,(uint8_t)j);
    enum {CACHE=16384, SLOTS=4096};
    uint32_t cache[CACHE]={0xffffff00u};
    uint8_t seeds[SLOTS]={0};
    for(size_t i=0;i<n;i++){
        const uint8_t *rgb=pixels+3*i;
        uint32_t key=((uint32_t)rgb[0]<<16)|((uint32_t)rgb[1]<<8)|rgb[2];
        unsigned slot=(key*2654435761u)>>(32-14);
        if((cache[slot]>>8)!=key){
            int bin=((rgb[0]>>4)<<8)|((rgb[1]>>4)<<4)|(rgb[2]>>4);
            Lab p=to_lab(rgb,linear,0);
            int w=find_winner(&p,labs,(int)k,seeds[bin]);
            seeds[bin]=(uint8_t)w;
            cache[slot]=(key<<8)|(unsigned)w;
        }
        out[i]=(uint8_t)cache[slot];
    }
    return 0;
}
