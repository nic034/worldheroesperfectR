/* Local Geolith selector diagnostic: no writes to game RAM, no audio export.
 * Test input is only joypad controls, and observation of RAM and native
 * cursor write counters supplied by the temporarily instrumented core. */
#include "libretro.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
static const char *bios_dir,*save_dir,*system_type,*region,*card;
static uint16_t buttons[2];
static unsigned frame;
extern const unsigned *retro_whpr_nav_writes(void);
extern unsigned retro_whpr_68k_pc(void);
extern unsigned retro_whpr_z80_diag(void);
static unsigned nonzero_audio;
static void logger(enum retro_log_level l,const char *fmt,...){if(l>=RETRO_LOG_WARN){va_list ap;va_start(ap,fmt);vfprintf(stderr,fmt,ap);va_end(ap);}}
static bool env(unsigned cmd,void *data){
 switch(cmd){
 case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:*(const char**)data=bios_dir;return true;
 case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:*(const char**)data=save_dir;return true;
 case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:((struct retro_log_callback*)data)->log=logger;return true;
 case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:return true;
 case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:*(bool*)data=false;return true;
 case RETRO_ENVIRONMENT_GET_VARIABLE:{struct retro_variable *v=data;
  if(!strcmp(v->key,"geolith_system_type"))v->value=system_type;
  else if(!strcmp(v->key,"geolith_region"))v->value=region;
  else if(!strcmp(v->key,"geolith_memcard"))v->value=card;
  else if(!strcmp(v->key,"geolith_memcard_wp"))v->value="off";
  else if(!strcmp(v->key,"geolith_freeplay"))v->value="off";
  else if(!strcmp(v->key,"geolith_unibios_hw"))v->value="aes";
  else {v->value=NULL;return false;}return true;}
 default:return false;
 }}
static void video(const void *d,unsigned w,unsigned h,size_t p){(void)d;(void)w;(void)h;(void)p;}
static void audio(int16_t l,int16_t r){nonzero_audio+=(l!=0)+(r!=0);}
static size_t batch(const int16_t *d,size_t n){for(size_t i=0;i<2*n;i++)nonzero_audio+=(d[i]!=0);return n;}
static void poll(void){}
static int16_t input(unsigned p,unsigned d,unsigned i,unsigned key){
 (void)i;return p<2&&d==RETRO_DEVICE_JOYPAD&&key<16&&(buttons[p]&(1u<<key)) ? 1:0;
}
static const unsigned dirs[4]={RETRO_DEVICE_ID_JOYPAD_UP,RETRO_DEVICE_ID_JOYPAD_DOWN,RETRO_DEVICE_ID_JOYPAD_LEFT,RETRO_DEVICE_ID_JOYPAD_RIGHT};
static const char *dirnames[4]={"UP","DOWN","LEFT","RIGHT"};
static unsigned graph[4][20];
static void load_graph(const char *rom){
 FILE *f=fopen(rom,"rb");if(!f){perror("open NEO");exit(2);}unsigned offs[4]={0x1e462,0x1e476,0x1e48a,0x1e49e};
 unsigned char magic[4];if(fread(magic,1,4,f)!=4||memcmp(magic,"NEO\1",4)){fprintf(stderr,"bad NEO\n");exit(2);}
 for(int d=0;d<4;d++)for(int x=1;x<=19;x++){if(fseek(f,4096+((offs[d]+x)^1),SEEK_SET)){exit(2);}int v=fgetc(f);if(v<1||v>19){fprintf(stderr,"bad graph %d,%d=%d\n",d,x,v);exit(2);}graph[d][x]=v;}fclose(f);
}
/* BFS: only used to bring cursor to the start of the next tested edge. */
static int first_direction(unsigned from,unsigned target){
 unsigned q[20],seen[20]={0},first[20]={0};unsigned h=0,t=0;q[t++]=from;seen[from]=1;
 while(h<t){unsigned x=q[h++];if(x==target)return x==from?-1:(int)first[x];
 for(unsigned d=0;d<4;d++){unsigned y=graph[d][x];if(!seen[y]){seen[y]=1;first[y]=(x==from?d:first[x]);q[t++]=y;}}}return -2;
}
#define PRESS(p,k) (buttons[p]|=(1u<<(k)))
int main(int argc,char **argv){
 if(argc!=9){fprintf(stderr,"usage: bench ROM BIOS-dir save-dir aes|mvs jp|us|eu on|off side(1|2) target|up|down|left|right\n");return 2;}
 setvbuf(stdout,NULL,_IOLBF,0);
 bios_dir=argv[2];save_dir=argv[3];system_type=argv[4];region=argv[5];card=argv[6];
 unsigned side=atoi(argv[7])-1;if(side>1)return 2;int group=-1;for(int d=0;d<4;d++)if(!strcasecmp(argv[8],dirnames[d]))group=d;
 bool target=!strcmp(argv[8],"target");if(group<0&&!target)return 2;
 load_graph(argv[1]);
 if(graph[1][2]!=17||graph[0][17]!=2||graph[1][7]!=17){fprintf(stderr,"candidate routes missing\n");return 2;}
 struct retro_game_info info={.path=argv[1]};retro_set_environment(env);retro_set_video_refresh(video);retro_set_audio_sample(audio);retro_set_audio_sample_batch(batch);retro_set_input_poll(poll);retro_set_input_state(input);retro_init();if(!retro_load_game(&info))return 3;
 uint8_t*r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);if(!r||retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM)!=65536)return 4;
 unsigned ready=0,steps=0,covered=0, pending=0,expected=0,orig=0,direction=0,other=0,edge=0,wait_until=0,goal=1,idx=0,confirmed=0,native_before=0;
 unsigned route_from[]={2,17,2,7,17,2,7};
 unsigned route_dir[]={1,0,3,1,0,3,1};
 int result=1;
 for(frame=0;frame<4600;frame++){
  buttons[0]=buttons[1]=0;
  unsigned id=r[0xb070+side],op=r[0xb070+(1-side)],players=r[0xb408],s=r[0xb004];
  const unsigned* counters=retro_whpr_nav_writes();
  if(!ready && counters[side] && id>=1&&id<=19){ready=frame;wait_until=frame+5;printf("READY frame=%u side=%u id=%u players=%u state=%u\n",frame,side+1,id,players,s);}
  if(frame>=500&&frame<2200&&players==0){if(!strcmp(system_type,"mvs")&&frame%120<4)PRESS(side,RETRO_DEVICE_ID_JOYPAD_SELECT);if(frame%120>=30&&frame%120<38)PRESS(side,RETRO_DEVICE_ID_JOYPAD_START);}
  if(!ready && (players&(1u<<side)) && s==0 && frame>580&&frame%100==0)PRESS(side,RETRO_DEVICE_ID_JOYPAD_B);
  if(pending && frame==pending+1)PRESS(side,dirs[direction]);
  if(pending&&frame>=wait_until){
    if(id!=expected||counters[side]<=native_before||op!=other){printf("FAIL edge side=%u from=%u dir=%s expected=%u actual=%u other_before=%u other_after=%u native_before=%u native_now=%u\n",side+1,orig,dirnames[direction],expected,id,other,op,native_before,counters[side]);break;}
    if(edge){printf("EDGE side=%u %u %s %u frame=%u\n",side+1,orig,dirnames[direction],id,frame);covered++;if(target)idx++;else goal++;}
    pending=0;
  }
  if(ready&&!pending&&!confirmed&&frame>=wait_until){
   int next=-1;edge=0;
   if(group>=0){
    if(goal>19){printf("PASS group=%s side=%u covered=%u movements=%u\n",dirnames[group],side+1,covered,steps);result=0;break;}
    if(id==goal){next=group;edge=1;}else next=first_direction(id,goal);
   }else{
    if(idx==sizeof(route_from)/sizeof(route_from[0])){
      if(id!=17){printf("FAIL final cursor=%u\n",id);break;}
      confirmed=frame;PRESS(side,RETRO_DEVICE_ID_JOYPAD_B);printf("CONFIRM side=%u id=%u frame=%u\n",side+1,id,frame);
    }else if(id==route_from[idx]){next=route_dir[idx];edge=1;}else next=first_direction(id,route_from[idx]);
   }
   if(next>=0){
    orig=id;other=op;direction=next;expected=graph[next][id];pending=frame;wait_until=frame+5;native_before=counters[side];steps++;
    PRESS(side,dirs[next]);
   }else if(!confirmed){printf("FAIL no route\n");break;}
  }
  if(confirmed&&frame>confirmed+40&&frame%40<6&&s!=2)PRESS(side,RETRO_DEVICE_ID_JOYPAD_B);
  if(confirmed&&r[0x6004+0x100*side]==17&&s==2&&r[0xc120]==0&&r[0x600c+0x100*side]>0&&r[0x600c+0x100*side]<255){printf("PASS confirmed side=%u character=17 frame=%u covered=%u nonzero_audio=%u z80=%06x\n",side+1,frame,covered,nonzero_audio,retro_whpr_z80_diag());result=0;break;}
  if(frame%240==0)printf("STATUS frame=%u side=%u id=%u players=%u state=%u pc=%06x ready=%u native=%u\n",frame,side+1,id,players,s,retro_whpr_68k_pc(),ready,counters[side]);
  retro_run();
 }
 if(result)printf("FAIL timeout or mismatch frame=%u ready=%u covered=%u id=%u players=%u selected=%u state=%u\n",frame,ready,covered,r[0xb070+side],r[0xb408],r[0x6004+0x100*side],r[0xb004]);
 retro_unload_game();retro_deinit();return result;
}
