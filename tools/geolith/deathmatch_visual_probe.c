/* Death Match graphics and palette diagnostic using the existing libretro input host.
 * Only the existing debug stage latch is written; gameplay positions,
 * palette, VRAM and life are never modified. No sound or media exported. */
#define main cold_audio_original_main
#include "cold_audio_bench.c"
#undef main
#include <sys/stat.h>
static const uint32_t *(*scan_diag)(void);
static const uint16_t *(*pal_diag)(void);
static const uint8_t *ram;
static unsigned crop_top=8, frames_target=720;
static bool normal_mode=false, capture=false;
static unsigned nonblack_frames=0;
static unsigned scancheck_bad=0;
static bool factory_env(unsigned cmd,void *data){
 if(cmd==RETRO_ENVIRONMENT_GET_VARIABLE){struct retro_variable *v=data; if(!strcmp(v->key,"geolith_palette")){v->value="resnet";return true;} if(!strcmp(v->key,"geolith_sprlimit")){v->value="96";return true;} if(!strcmp(v->key,"geolith_overscan_t")){v->value=crop_top==0?"0":"8";return true;}}
 return env(cmd,data);
}
static unsigned global_frame, active_frame, snap_count, prevmax, last_cam;
static unsigned widest, totalflag, mode_at, speed_at, trace_overflow;
static char path[2048];
static FILE *csv,*palcsv,*ptcsv;
static const uint32_t *(*ptrace)(void); static unsigned (*ptcount)(void); static void (*ptclear)(void);
static uint16_t before[2][24*16];
static unsigned old_palette_valid;
static unsigned be16(unsigned a){return ((unsigned)ram[a]<<8)|ram[a+1];}
static void save_ppm(const void*d,unsigned w,unsigned h,size_t pitch) {
 if(!capture || snap_count>=180)return;
 char f[2400];snprintf(f,sizeof f,"%s/frame-%05u.ppm",path,global_frame);
 FILE*out=fopen(f,"wb");if(!out)return;
 fprintf(out,"P6\n%u %u\n255\n",w,h);
 for(unsigned y=0;y<h;y++){const uint32_t*row=(const uint32_t*)((const uint8_t*)d+y*pitch);for(unsigned x=0;x<w;x++){uint32_t c=row[x];unsigned char rgb[3]={(unsigned char)(c>>16),(unsigned char)(c>>8),(unsigned char)c};fwrite(rgb,1,3,out);}}
 fclose(out);snap_count++;
}
static uint64_t hash_row(const uint32_t *p,unsigned n){uint64_t h=1469598103934665603ull;for(unsigned i=0;i<n;i++){h^=p[i]&0xffffff;h*=1099511628211ull;}return h;}
static void factory_video(const void*d,unsigned w,unsigned h,size_t pitch) {
 if(ptcount&&ptrace&&ptclear){unsigned n=ptcount(); if(active_frame&&n>2048)trace_overflow++; const uint32_t *t=ptrace(); if((active_frame || global_frame>=2000)&&global_frame<5000){for(unsigned i=0;i<n&&i<2048;i++)fprintf(ptcsv,"%u,%u,%u,%u,%06x,%u\n",global_frame,t[5*i],t[5*i+1],t[5*i+2],t[5*i+3],t[5*i+4]);} ptclear();}
 if(!ram||!d||!active_frame)return;
 const uint32_t*q=scan_diag();const uint16_t*pa=pal_diag();
 unsigned topmax=0,topempty=0,rowmax=0,runmax=0,color=0,topxspan=0,topbank=0,topx=0,topys=0,topbankchanges=0; bool has_nonblack=false;
 uint64_t top_hash=0;
 for(unsigned y=0;y<40 && y<h;y++){
  const unsigned l=y+16+crop_top;
  if(q[l*6+1]>topmax){topmax=q[l*6+1];rowmax=y;color=q[l*6+2]&0xffffff;}
  topempty+=q[l*6];
  const unsigned xx=q[l*6+3]>>7; if(y==0){topx=xx;topys=q[l*6+4];topbank=q[l*6+5];} unsigned dx=(xx+512-topx)%512; if(dx>256)dx=512-dx; if(dx>topxspan)topxspan=dx; if(q[l*6+5]!=topbank)topbankchanges++;
  const uint32_t*row=(const uint32_t*)((const uint8_t*)d+y*pitch);
  unsigned run=0;
  for(unsigned x=0;x<w;x++){uint32_t c=row[x];if(c&0xffffff)has_nonblack=true;unsigned r=(c>>16)&255,g=(c>>8)&255,b=c&255;bool isblue=b>=64&&b>r+35&&b>g+20;if(isblue){if(++run>runmax)runmax=run;}else run=0;}
  top_hash^=hash_row(row,w)+(uint64_t)y*0x9e3779b97f4a7c15ull;
 }
 if(has_nonblack)nonblack_frames++;
 if(topxspan>8)scancheck_bad++;
 if(!old_palette_valid){char f[2400];snprintf(f,sizeof f,"%s/palette_initial.csv",path);FILE *out=fopen(f,"w");if(out){fprintf(out,"bank,entry,value\n");for(unsigned b=0;b<2;b++)for(unsigned j=0;j<24*16;j++)fprintf(out,"%u,%u,%u\n",b,0xc0*16+j,pa[b*4096+0xc0*16+j]);fclose(out);}}
 unsigned changes=0;uint64_t palhash=1469598103934665603ull;
 for(unsigned bank=0;bank<2;bank++)for(unsigned j=0;j<24*16;j++){
  uint16_t v=pa[bank*4096+0xc0*16+j];palhash=(palhash^v)*1099511628211ull;
  if(old_palette_valid && before[bank][j]!=v){fprintf(palcsv,"%u,%u,%u,%u,%u,%u\n",global_frame,bank,(0xc0+j/16),j%16,before[bank][j],v);changes++;}
  before[bank][j]=v;
 }
 old_palette_valid=1;unsigned cam=be16(0xb012);
 fprintf(csv,"%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%06x,%u,%u,%016"PRIx64",%016"PRIx64",%u,%u,%u,%u,%u,%u\n",global_frame,active_frame,be16(2),be16(0),be16(0x102),be16(0x100),be16(0xb010),cam,be16(0x8236),topmax,rowmax,topempty,color,runmax,changes,top_hash,palhash,topx,topxspan,topys,topbank,topbankchanges,be16(0x8232)>>7);
 if(topmax>=100)totalflag++;
 if(topmax>widest)widest=topmax;
 if(active_frame%12==1 || (topmax>prevmax&&topmax>=80) || (cam!=last_cam&&active_frame%4==0))save_ppm(d,w,h,pitch);
 prevmax=topmax;last_cam=cam;
}
int main(int argc,char **argv){
 if(argc!=8){fprintf(stderr,"usage ROM BIOS SAVE aes|mvs us|eu normal|turbo stage_hex\n");return 2;}
 normal_mode=getenv("NORMAL_MODE")!=NULL; capture=getenv("CAPTURE_LOCAL")!=NULL; if(getenv("TOP_CROP"))crop_top=atoi(getenv("TOP_CROP")); if(getenv("PROBE_FRAMES"))frames_target=atoi(getenv("PROBE_FRAMES"));
 bios=argv[2];save=argv[3];system_type=argv[4];region=argv[5];card="on";wp="off";unsigned stage=strtoul(argv[7],NULL,16);bool turbo=!strcmp(argv[6],"turbo");
 snprintf(path,sizeof path,"%s",save);char f[2400];snprintf(f,sizeof f,"%s/frames.csv",path);csv=fopen(f,"w");snprintf(f,sizeof f,"%s/palette.csv",path);palcsv=fopen(f,"w");snprintf(f,sizeof f,"%s/pal_trace.csv",path);ptcsv=fopen(f,"w");if(!csv||!palcsv||!ptcsv)return 2; fprintf(ptcsv,"frame,bank,entry,value,pc,scanline\n");
 fprintf(csv,"frame,active,x1,y1,x2,y2,camx,camy,layer_y,top_backdrop_run,top_row,top_backdrop_pixels,backdrop_rgb,top_blue_run,pal_changes,top_hash,pal_hash,top_x,top_x_span,top_scb3,top_palette_bank,top_bank_changes,expected_x\n");
 fprintf(palcsv,"frame,bank,palette,entry,old,new\n");
 scan_diag=(const uint32_t*(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_visual_scan");
 pal_diag=(const uint16_t*(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_visual_palette");
 pc_diag=(unsigned(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_68k_pc");
 ptrace=(const uint32_t*(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_pal_trace");ptcount=(unsigned(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_pal_trace_count");ptclear=(void(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_pal_trace_clear"); if(!scan_diag||!pal_diag||!pc_diag||!ptrace||!ptcount||!ptclear)return 3;
 struct retro_game_info info={.path=argv[1]};
 retro_set_environment(factory_env);retro_set_video_refresh(factory_video);retro_set_audio_sample(audio);retro_set_audio_sample_batch(batch);retro_set_input_poll(poll);retro_set_input_state(input);retro_init();if(!retro_load_game(&info))return 3;
 uint8_t *r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);ram=r;
 if(!r||retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM)!=65536)return 4;
 for(global_frame=0;global_frame<5000;global_frame++){
  unsigned f=global_frame,players=r[0xb408],state=r[0xb004],id=r[0xb070],pc=pc_diag();buttons=0;
  if(!normal_mode&&!active_frame&&f>=400&&f<=2400&&f%50==0){r[0x5f7e]=0xa5;r[0x5f7f]=stage;}
  bool fighting=f>500&&state==2&&players==1&&r[0xc120]==0&&r[0xc1da]==0&&r[0x600c]>0&&r[0x600c]<255;
  if(fighting){
   if((!normal_mode&&r[0xb005]!=stage)||r[0x5f00]!=(normal_mode?0:1)||r[0x5f80]!=(turbo?165:0)|| (normal_mode && r[0x5f02]!=0)){printf("FAIL wrong arena mode speed %u %u %u\n",r[0xb005],r[0x5f00],r[0x5f80]);break;}
   if(!active_frame)printf("FIGHT f=%u bank=%u fighter=%u opponent=%u stage=%02x\n",f,r[0x5f02],r[0x6004],r[0x6104],r[0xb005]);
   active_frame++;
   unsigned n=active_frame;
   if(n<240)PRESS(LEFT);else if(n<480)PRESS(RIGHT);else if(n<600)PRESS(LEFT);
   if(n%55>=8&&n%55<18)PRESS(UP);
   if(n%75>=20&&n%75<24)PRESS(B);
  } else if(active_frame){printf("END early f=%u active=%u state=%u\n",f,active_frame,state);break;}
  if(!active_frame){
   if(f>=500&&players==0){if(!strcmp(system_type,"mvs")&&f%120<4)PRESS(SELECT);if(f%120>=30&&f%120<38)PRESS(START);}
   bool screen=speed_at&&players==1&&state==0&&pc>=0x200000&&pc<0x300000;
   if(screen&&!mode_at)mode_at=f;
   if(f>=650&&f<2500&&players==1&&state==0&&id>0&&id<=19&&f%50<8&&!screen&&!mode_at)PRESS(B);
   if(screen){unsigned since=f-mode_at;if(!normal_mode&&since>=60&&since<90&&!(r[0xc555]&1))PRESS(RIGHT);if(since>=90&&since<260&&((r[0xc555]&1)==!normal_mode)&&f%30<8)PRESS(B);}
   if(r[0x5f81]==1&&players==1){if(!speed_at)speed_at=f;if(turbo&&f>=speed_at+12&&f<speed_at+20)PRESS(DOWN);if(f>=speed_at+38&&f%30<8)PRESS(B);}
  }
  retro_run();zero();
  if(active_frame>=frames_target)break;
 }
 printf("RESULT frames=%u screenshots=%u longest_backdrop=%u frames_over100=%u\n",active_frame,snap_count,widest,totalflag);
 fclose(csv);fclose(palcsv);fclose(ptcsv);retro_unload_game();retro_deinit();
 printf("nonblack_top_frames=%u top_scb4_span_gt8=%u\n",nonblack_frames,scancheck_bad); printf("palette_trace_overflow_frames=%u\n",trace_overflow); return active_frame==frames_target&&nonblack_frames==frames_target&&!trace_overflow?0:1;
}
