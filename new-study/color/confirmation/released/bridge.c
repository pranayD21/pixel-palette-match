/* Converts between the PNG decoder's opaque RGBA and the matcher's index ABI. */
#include <stdint.h>
#include <stdlib.h>
#include <node_api.h>
int angular(size_t,const uint8_t *,size_t,const uint8_t *,uint8_t *);

static napi_value map(napi_env env,napi_callback_info info){
    napi_value args[2],output;
    size_t argc=2, size=0, colors=0;
    void *raw=NULL,*pal=NULL,*result=NULL;
    if(napi_get_cb_info(env,info,&argc,args,NULL,NULL)!=napi_ok || argc!=2 ||
       napi_get_buffer_info(env,args[0],&raw,&size)!=napi_ok ||
       napi_get_buffer_info(env,args[1],&pal,&colors)!=napi_ok ||
       !size || size%4 || colors%3 || colors<6 || colors>768){
        napi_throw_type_error(env,NULL,"expected opaque RGBA and 2-256 palette triples");return NULL;
    }
    if(napi_create_buffer(env,size,&result,&output)!=napi_ok)return NULL;
    size_t n=size/4;
    uint8_t *scratch=malloc(size);
    if(!scratch){napi_throw_error(env,NULL,"allocation failed");return NULL;}
    const uint8_t *rgba=raw,*palette=pal;
    uint8_t *out=result,*indices=scratch+3*n;
    for(size_t i=0;i<n;i++){
        if(rgba[4*i+3]!=255){free(scratch);napi_throw_error(env,NULL,"opaque input required");return NULL;}
        for(unsigned j=0;j<3;j++)scratch[3*i+j]=rgba[4*i+j];
    }
    int status=angular(n,scratch,colors/3,palette,indices);
    if(status){free(scratch);napi_throw_error(env,NULL,"mapping failed");return NULL;}
    for(size_t i=0;i<n;i++){
        for(unsigned j=0;j<3;j++)out[4*i+j]=palette[3*indices[i]+j];
        out[4*i+3]=255;
    }
    free(scratch);
    return output;
}
static napi_value init(napi_env env,napi_value exports){
    napi_value fn;
    if(napi_create_function(env,"map",NAPI_AUTO_LENGTH,map,NULL,&fn)!=napi_ok)return NULL;
    return fn;
}
NAPI_MODULE(color_angular,init)
