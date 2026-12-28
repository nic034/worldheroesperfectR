/* Directed two-loss audio/card transition observer; accelerated KO sentinel.
 * Aggregate PCM only: no soundtrack, audio recording or video capture. */
#include "libretro.h"
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdarg.h>
#include <string.h>
#include <stdlib.h>
#include <inttypes.h>
static const char *bios_dir,*save_dir,*system_type,*region,*card;
static uint16_t buttons;
static unsigned frame;
extern const uint32_t* retro_whpr_diag(void);
extern unsigned retro_whpr_z80_diag(void);
static uint64_t samples, nonzero, energy;
static unsigned peak;
static void logger(enum retro_log_level l,const char *fmt,...){
 if(l<RETRO_LOG_WARN) return;
 va_list ap;va_start(ap,fmt);vfprintf(stderr,fmt,ap);va_end(ap);
}
static bool env(unsigned cmd,void *data){
 switch(cmd){
 case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: *(const char**)data=bios_dir;return true;
 case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY: *(const char**)data=save_dir;return true;
 case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: ((struct retro_log_callback*)data)->log=logger;return true;
 case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:return true;
 case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:*(bool*)data=false;return true;
 case RETRO_ENVIRONMENT_GET_VARIABLE:{
 struct retro_variable *v=data;
 if(!strcmp(v->key,"geolith_system_type"))v->value=system_type;
 else if(!strcmp(v->key,"geolith_region"))v->value=region;
 else if(!strcmp(v->key,"geolith_memcard"))v->value=card;
 else if(!strcmp(v->key,"geolith_memcard_wp"))v->value="off";
 else if(!strcmp(v->key,"geolith_freeplay"))v->value="off";
 else if(!strcmp(v->key,"geolith_unibios_hw"))v->value="aes";
 else {v->value=NULL;return false;}
 return true;}
 default:return false;
 }
}
static void video(const void *d,unsigned w,unsigned h,size_t p){(void)d;(void)w;(void)h;(void)p;}
static void audio(int16_t l,int16_t r){(void)l;(void)r;}
static size_t batch(const int16_t *d,size_t n){
 for(size_t i=0;i<2*n;i++){int v=d[i],a=abs(v);if(a>peak)peak=a;nonzero+=(v!=0);energy+=(uint64_t)(v*v);}
 samples+=2*n;return n;
}
static void poll(void){}
static int16_t input(unsigned p,unsigned d,unsigned i,unsigned key){
 (void)i;return p==0 && d==RETRO_DEVICE_JOYPAD && key<16 && (buttons&(1u<<key)) ? 1:0;
}
static void summary(const char *tag,unsigned start,unsigned end){
 printf("audio tag=%s range=%u-%u samples=%"PRIu64" nonzero=%"PRIu64" peak=%u energy=%"PRIu64"\n",tag,start,end,samples,nonzero,peak,energy);
 samples=nonzero=energy=peak=0;
}
#define PRESS(x) (buttons|=(1u<<RETRO_DEVICE_ID_JOYPAD_##x))
int main(int argc,char **argv){
 if(argc!=8){fprintf(stderr,"usage: probe ROM BIOS-dir save-dir aes|mvs jp|us|eu on|off frames\n");return 2;}
 bios_dir=argv[2];save_dir=argv[3];system_type=argv[4];region=argv[5];card=argv[6];
 unsigned limit=atoi(argv[7]),start=0,mode_at=0,combat_at=0;
 struct retro_game_info info={.path=argv[1]};
 retro_set_environment(env);retro_set_video_refresh(video);retro_set_audio_sample(audio);retro_set_audio_sample_batch(batch);retro_set_input_poll(poll);retro_set_input_state(input);retro_init();
 if(!retro_load_game(&info)){fprintf(stderr,"load failed\n");return 3;}
 uint8_t *r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
 if(!r||retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM)!=65536){fprintf(stderr,"bad RAM\n");return 4;}
 int previous=-1,previous_bank=-1,previous_id=-1,previous_pl=-1;unsigned active=0,ko=0,over=0,second=0; bool loss=getenv("LOSS")!=NULL;
 for(frame=0;frame<limit;frame++){
 buttons=0;
 unsigned state=r[0xb004],bank=r[0x5f02],id=r[0xb070],players=r[0xb408],lock=r[0xc120];
 if(state!=previous||bank!=previous_bank||id!=previous_id||players!=previous_pl){
 printf("phase frame=%u state=%u bank=%u id=%u players=%u country=%u mvs=%u lock=%u mode=%u life=%u,%u\n",frame,state,bank,id,players,r[0xfd83],r[0xfd82],lock,r[0x5f00],r[0x600c],r[0x610c]);
 previous=state;previous_bank=bank;previous_id=id;previous_pl=players;
 }
 if((frame>=500&&frame<2200&&players==0)||(over&&frame>over+950&&players==0)){
 if(!strcmp(system_type,"mvs")&&frame%120<4)PRESS(SELECT);
 if(frame%120>=30&&frame%120<38)PRESS(START);
 }
 if(((frame>=1000&&frame<2500)||(over&&frame>over+1100))&&bank==0&&id>0&&id<=19&&frame%50<8)PRESS(B);
 if(bank==1){
 if(!mode_at)mode_at=frame;
 if(frame>=mode_at+90&&frame<mode_at+180&&frame%30<8)PRESS(B);
 }
 if(r[0x5f81]==1&&frame%30<8)PRESS(B);
 if(state==2 && players==1 && lock==0 && frame>1000 && r[0xc1da]==0){
 if(loss && !over){
  if(++active==120){r[0x600c]=0xff;ko++;printf("accelerated_loss frame=%u ko=%u\n",frame,ko);}
 }
 if(!combat_at)combat_at=frame;
 if(frame%26<7)PRESS(B);
 if(frame%100<40)PRESS(RIGHT);
 }
 if(state!=2||lock||r[0xc1da])active=0;
 if(getenv("YES") && retro_whpr_diag()[1] && !over) {
  static unsigned save_at=0; if(!save_at)save_at=frame;
  if(frame==save_at+95) PRESS(LEFT);
  if(frame>=save_at+130 && frame%25<8) PRESS(B);
 }
 if(state==5&&ko&&!over){over=frame;printf("game_over frame=%u\n",frame);}
 if(over&&state==2&&players==1&&lock==0&&!second){second=frame;printf("second_combat frame=%u\n",frame);}
 if(frame%240==0&&frame>0){summary("window",start,frame);start=frame;const uint32_t *d=retro_whpr_diag();printf("diag frame=%u enter=%u prompt=%u save=%u load=%u send=%u ff=%u z80=%06x\n",frame,d[0],d[1],d[2],d[3],d[4],d[5],retro_whpr_z80_diag());}
 retro_run();
 }
 summary("window",start,frame);const uint32_t*d=retro_whpr_diag();printf("FINAL frame=%u enter=%u prompt=%u save=%u load=%u send=%u ff=%u z80=%06x ko=%u over=%u second=%u\n",frame,d[0],d[1],d[2],d[3],d[4],d[5],retro_whpr_z80_diag(),ko,over,second);
 retro_unload_game();retro_deinit();return 0;
}
