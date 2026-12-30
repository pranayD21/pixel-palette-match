#include "../oracle/oracle.c"
/* Select the closest two distinct RGB entries by exhaustive binary64 score. */
double closest_gap(size_t n, const uint8_t *pixels, size_t k, const uint8_t *palette, size_t *offset) {
    Lab labs[256];
    for(size_t j=0;j<k;j++) labs[j]=rgb_to_lab(palette+3*j);
    double closest=INFINITY;
    for(size_t i=0;i<n;i++){
        Lab p=rgb_to_lab(pixels+3*i);
        double best=INFINITY,runner=INFINITY;
        for(size_t j=0;j<k;j++){
            double score=distance_squared(p,labs[j]);
            if(score<best){runner=best;best=score;}
            else if(score>best && score<runner)runner=score;
        }
        double gap=sqrt(runner)-sqrt(best);
        if(gap<closest){closest=gap;*offset=i;}
    }
    return closest;
}
void lookup(size_t n,const uint8_t *pixels,const uint8_t *table,uint8_t *out){
    for(size_t i=0;i<n;i++){
        unsigned key=(pixels[3*i]<<16)|(pixels[3*i+1]<<8)|pixels[3*i+2];
        out[i]=table[key];
    }
}
