/* Study adapter: author-provided Sharma variant + sorted-lightness scan
   and whole-request caching. The original pair source is retained verbatim. */
#include "../solver/prune.c"
#include "sharma.inc"
#include <string.h>

typedef struct {uint32_t key_plus_one; uint8_t winner;} Slot;
int published(size_t n,const uint8_t *pixels,size_t k,const uint8_t *palette,uint8_t *out) {
    if(!n)return 0;
    if(!pixels || !palette || !out || k<2 || k>256 || n>SIZE_MAX/3)return -1;
    double linear[256]={0};
    Lab labs[256];
    for(size_t i=0;i<k;i++) labs[i]=to_lab(palette+3*i,linear,(uint8_t)i);
    qsort(labs,k,sizeof(*labs),compare_lightness);
    size_t slots=2;
    const size_t distinct=n<16777216?n:16777216;
    while(slots<2*distinct) slots*=2;
    Slot *cache=calloc(slots,sizeof(*cache));
    if(!cache)return -2;
    int previous=0;
    for(size_t j=0;j<n;j++){
        const uint8_t *rgb=pixels+3*j;
        uint32_t key=1+(((uint32_t)rgb[0]<<16)|((uint32_t)rgb[1]<<8)|rgb[2]);
        uint32_t hash=key*2654435761u;
        size_t ix=(hash^(hash>>16))&(slots-1);
        while(cache[ix].key_plus_one && cache[ix].key_plus_one!=key)ix=(ix+1)&(slots-1);
        if(!cache[ix].key_plus_one){
            Lab p=to_lab(rgb,linear,0);
            Lab q=labs[previous];
            double best=ciede_2000(p.l,p.a,p.b,q.l,q.a,q.b);
            int winner=previous;
            for(int i=0;i<(int)k;i++){
                if(i==previous)continue;
                q=labs[i];
                double d=q.l-p.l;
                if(d>1.75*best+1e-9)break;
                if(-d>1.75*best+1e-9 || lightness_sq(&p,&q)>best*best+1e-8)continue;
                double value=ciede_2000(p.l,p.a,p.b,q.l,q.a,q.b);
                if(value<best || (value==best && q.index<labs[winner].index)){winner=i;best=value;}
            }
            previous=winner;cache[ix]=(Slot){key,labs[winner].index};
        }
        out[j]=cache[ix].winner;
    }
    free(cache);return 0;
}
