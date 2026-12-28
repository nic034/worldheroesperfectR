/* Cold boot / soft reset audio diagnostic for user-supplied WHPR.
 * No game RAM writes, no sound recording or playback; stereo aggregates only.
 * Optional observer symbols from geolith-0.5.1-observers.patch.
 * Linux libretro host. The test sink can simulate a downstream mute, not
 * RetroArch's mixer or any physical output device. */
#include "libretro.h"
#include <dlfcn.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

enum { WINDOW = 120, FIGHT = 3 * WINDOW, LIMIT = 4000 };
typedef struct {
    uint64_t frames, samples[2], nonzero[2], energy[2];
    unsigned peak[2];
} meter;
static meter raw, sink;
static const char *bios, *save, *system_type, *region, *card, *wp;
static unsigned buttons, muted;
static unsigned (*z80_diag)(void);
static const uint32_t *(*game_diag)(void);
static unsigned (*pc_diag)(void);

static void logger(enum retro_log_level level, const char *fmt, ...) {
    if (level < RETRO_LOG_WARN && !strstr(fmt, "Loading") &&
        !strstr(fmt, "Loaded:") && !strstr(fmt, "Load Failed:")) return;
    va_list ap; va_start(ap, fmt); vfprintf(stderr, fmt, ap); va_end(ap);
}
static bool env(unsigned cmd, void *data) {
    switch (cmd) {
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: *(const char **)data=bios; return true;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY: *(const char **)data=save; return true;
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: ((struct retro_log_callback *)data)->log=logger; return true;
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT: return *(enum retro_pixel_format *)data==RETRO_PIXEL_FORMAT_XRGB8888;
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE: *(bool *)data=false; return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE: {
        struct retro_variable *v=data;
        if (!strcmp(v->key,"geolith_system_type")) v->value=system_type;
        else if (!strcmp(v->key,"geolith_region")) v->value=region;
        else if (!strcmp(v->key,"geolith_memcard")) v->value=card;
        else if (!strcmp(v->key,"geolith_memcard_wp")) v->value=wp;
        else if (!strcmp(v->key,"geolith_freeplay")) v->value="off";
        else if (!strcmp(v->key,"geolith_unibios_hw")) v->value="aes";
        else { v->value=NULL; return false; }
        return true;
    }
    default: return false;
    }
}
static void video(const void *d,unsigned w,unsigned h,size_t pitch) {(void)d;(void)w;(void)h;(void)pitch;}
static void measure(meter *m,int16_t l,int16_t r) {
    int v[2]={l,r};
    m->frames++;
    for (unsigned c=0;c<2;c++) {
        unsigned a=(unsigned)abs(v[c]);
        m->samples[c]++; m->nonzero[c]+=(a!=0);
        m->energy[c]+=(uint64_t)a*a;
        if (a>m->peak[c]) m->peak[c]=a;
    }
}
static void audio(int16_t l,int16_t r) {
    measure(&raw,l,r);
    measure(&sink,muted?0:l,muted?0:r);
}
static size_t batch(const int16_t *d,size_t n) {
    for (size_t i=0;i<n;i++) audio(d[i*2],d[i*2+1]);
    return n;
}
static void poll(void) {}
static int16_t input(unsigned p,unsigned d,unsigned i,unsigned key) {
    (void)i;
    return p==0 && d==RETRO_DEVICE_JOYPAD && key<16 && (buttons&(1u<<key)) ? 1:0;
}
#define PRESS(x) (buttons|=(1u<<RETRO_DEVICE_ID_JOYPAD_##x))
/* Require material signal per stereo channel, not merely a nonzero bit:
 * at least 1% nonzero and RMS >= 8 PCM counts, peak >= 32.
 * This detects total or unilateral silence; not a listening/quality test. */
static bool signal(const meter *m,unsigned c) {
    return m->samples[c]>0 && m->nonzero[c]*100>=m->samples[c] &&
           m->energy[c]>=m->samples[c]*64 && m->peak[c]>=32;
}
static const char *classification(const meter *a,const meter *b) {
    if (!a->frames || !b->frames) return "NO_CALLBACK";
    if (!signal(a,0) && !signal(a,1)) return "CORE_SILENT";
    if (!signal(a,0) || !signal(a,1)) return "CORE_ONE_CHANNEL";
    if (!signal(b,0) && !signal(b,1)) return "SINK_MUTED";
    if (!signal(b,0) || !signal(b,1)) return "SINK_ONE_CHANNEL";
    return "SIGNAL";
}
static void zero(void) {memset(&raw,0,sizeof raw);memset(&sink,0,sizeof sink);}
static bool report(unsigned cycle,const char *phase,unsigned index,unsigned frame,
                   unsigned nmi_on,unsigned nmi_samples,unsigned mute_nonzero,
                   unsigned commands,const char *expected) {
    const char *actual=classification(&raw,&sink);
    printf("WINDOW cycle=%u phase=%s index=%u frame=%u samples=%"PRIu64
           " raw_l=%"PRIu64" raw_r=%"PRIu64" peak_l=%u peak_r=%u energy_l=%"PRIu64
           " energy_r=%"PRIu64" sink_l=%"PRIu64" sink_r=%"PRIu64
           " nmi_on=%u nmi_samples=%u replay_mute_nonzero=%u commands=%u"
           " simulated_mute=%u class=%s expect=%s\n",
           cycle,phase,index,frame,raw.frames,raw.nonzero[0],raw.nonzero[1],
           raw.peak[0],raw.peak[1],raw.energy[0],raw.energy[1],
           sink.nonzero[0],sink.nonzero[1],nmi_on,nmi_samples,mute_nonzero,
           commands,muted,actual,expected);
    bool ok=!expected[0]||!strcmp(actual,expected);
    if(expected[0] && z80_diag && nmi_samples && !nmi_on) ok=false;
    zero();return ok;
}
static int selftest(void) {
    zero(); if(strcmp(classification(&raw,&sink),"NO_CALLBACK"))return 1;
    for(int i=0;i<200;i++)audio(0,0);
    if(strcmp(classification(&raw,&sink),"CORE_SILENT"))return 1;
    zero();for(int i=0;i<200;i++)audio(100,0);
    if(strcmp(classification(&raw,&sink),"CORE_ONE_CHANNEL"))return 1;
    zero();for(int i=0;i<200;i++)audio(100,-100);
    if(strcmp(classification(&raw,&sink),"SIGNAL"))return 1;
    zero();muted=1;for(int i=0;i<200;i++)audio(100,-100);
    if(strcmp(classification(&raw,&sink),"SINK_MUTED"))return 1;
    zero();muted=0;
    for(int i=0;i<200;i++){measure(&raw,100,-100);measure(&sink,100,0);}
    if(strcmp(classification(&raw,&sink),"SINK_ONE_CHANNEL"))return 1;
    puts("SELFTEST PASS cases=6");return 0;
}
static bool choice(const char *v,const char *a,const char *b){return !strcmp(v,a)||!strcmp(v,b);}
static bool run_cycle(const uint8_t *r,unsigned cycle,bool inject_mute,bool dm,bool turbo) {
    unsigned active=0,mode_at=0,speed_at=0,window=0;
    unsigned nmi_on=0,nmi_samples=0,mute_nonzero=0;
    unsigned previous_commands=game_diag?game_diag()[4]:0;
    bool ok=true;
    zero();muted=0;
    for(unsigned f=0;f<LIMIT;f++) {
        buttons=0;
        unsigned players=r[0xb408],state=r[0xb004],id=r[0xb070];

        bool fighting=state==2 && players==1 && r[0xc120]==0 && r[0xc1da]==0
                      && r[0x600c]>0 && r[0x600c]<255 && f>500;
        if(f==500) {
            report(cycle,"idle",0,f,nmi_on,nmi_samples,mute_nonzero,
                   game_diag?game_diag()[4]-previous_commands:0,"");
            previous_commands=game_diag?game_diag()[4]:0;
            nmi_on=nmi_samples=mute_nonzero=0;
        }
        if(f>=500&&players==0&&!active) {
            if(!strcmp(system_type,"mvs")&&f%120<4)PRESS(SELECT);
            if(f%120>=30&&f%120<38)PRESS(START);
        }
        /* Mode-screen code runs from banked program after the speed menu.
         * The DMA state byte is still zero there; use the optional PC observer
         * for Death Match, and verify the actual game mode at combat entry. */
        unsigned pc=pc_diag?pc_diag():0;
        bool mode_screen=dm && speed_at && players==1 && state==0 &&
                         pc>=0x200000 && pc<0x300000;
        if(mode_screen && !mode_at)mode_at=f;
        if(f>=650&&f<2500&&players==1&&state==0&&id>0&&id<=19&&
           f%50<8 && !mode_screen && !mode_at)PRESS(B);
        if(mode_screen) {
            unsigned since=f-mode_at;
            if(since>=60 && since<90 && (r[0xc555]&1)==0)PRESS(RIGHT);
            if(since>=90 && since<260 && (r[0xc555]&1)==1 && f%30<8)PRESS(B);
        }
        if(r[0x5f81]==1 && players==1) {
            if(!speed_at)speed_at=f;
            if(turbo && f>=speed_at+12 && f<speed_at+20) PRESS(DOWN);
            if(f>=speed_at+38 && f%30<8) PRESS(B);
        }
        if(fighting) {
            if(!active) {
                if(r[0x5f00]!=(unsigned)dm || r[0x5f80]!=(turbo?0xa5:0)){
                    printf("FAIL cycle=%u reason=mode_or_speed frame=%u mode=%u speed=%u\n",cycle,f,r[0x5f00],r[0x5f80]);return false;
                }
                report(cycle,"entry",0,f,nmi_on,nmi_samples,mute_nonzero,
                       game_diag?game_diag()[4]-previous_commands:0,"");
                previous_commands=game_diag?game_diag()[4]:0;
                nmi_on=nmi_samples=mute_nonzero=0;
                printf("COMBAT cycle=%u frame=%u country=%u mvs=%u mode=%u speed=%u\n",cycle,f,r[0xfd83],r[0xfd82],r[0x5f00],r[0x5f80]);
            }
            muted=inject_mute && window==1;
            if(f%26<7)PRESS(B);
            if(f%100<40)PRESS(RIGHT);
            active++;
        } else if(active) {
            printf("FAIL cycle=%u reason=fight_interrupted frame=%u active=%u\n",cycle,f,active);return false;
        }
        retro_run();
        if(z80_diag) {unsigned v=z80_diag();nmi_on+=!!(v&0x10000);nmi_samples++;mute_nonzero+=!!(v&0xff00);}
        if(active && active%WINDOW==0) {
            const char *expect=muted?"SINK_MUTED":"SIGNAL";
            if(!report(cycle,"combat",window,f+1,nmi_on,nmi_samples,mute_nonzero,
                       game_diag?game_diag()[4]-previous_commands:0,expect))ok=false;
            previous_commands=game_diag?game_diag()[4]:0;
            nmi_on=nmi_samples=mute_nonzero=0;window++;
            if(active==FIGHT) {
                printf("CYCLE cycle=%u status=%s windows=%u\n",cycle,ok?"PASS":"FAIL",window);return ok;
            }
        }
    }
    printf("FAIL cycle=%u reason=combat_timeout active=%u\n",cycle,active);return false;
}
int main(int argc,char **argv) {
    if(argc==2 && !strcmp(argv[1],"--selftest"))return selftest();
    if(argc!=11) {fprintf(stderr,"usage: cold_audio_bench ROM BIOS-dir saves aes|mvs us|eu|jp on|off wp-on|off normal|dm normal|turbo mute|plain\n");return 2;}
    bios=argv[2];save=argv[3];system_type=argv[4];region=argv[5];card=argv[6];wp=argv[7];
    if(!choice(system_type,"aes","mvs") || (!choice(region,"us","eu")&&strcmp(region,"jp")) ||
       !choice(card,"on","off")||!choice(wp,"on","off")||!choice(argv[8],"normal","dm")||
       !choice(argv[9],"normal","turbo")||!choice(argv[10],"mute","plain"))return 2;
    bool dm=!strcmp(argv[8],"dm"),turbo=!strcmp(argv[9],"turbo"),inject=!strcmp(argv[10],"mute");
    setvbuf(stdout,NULL,_IOLBF,0);
    z80_diag=(unsigned(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_z80_diag");
    game_diag=(const uint32_t*(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_diag");
    pc_diag=(unsigned(*)(void))dlsym(RTLD_DEFAULT,"retro_whpr_68k_pc");
    if(dm&&!pc_diag){fprintf(stderr,"Death Match requires the PC observer\n");return 2;}
    struct retro_system_info si={0};retro_get_system_info(&si);
    printf("CORE name=%s version=%s observer=%u\n",si.library_name,si.library_version,!!z80_diag);
    struct retro_game_info info={.path=argv[1]};
    retro_set_environment(env);retro_set_video_refresh(video);retro_set_audio_sample(audio);
    retro_set_audio_sample_batch(batch);retro_set_input_poll(poll);retro_set_input_state(input);retro_init();
    if(!retro_load_game(&info)){fprintf(stderr,"load failed\n");retro_deinit();return 3;}
    const uint8_t *r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
    if(!r||retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM)!=65536){retro_unload_game();retro_deinit();return 4;}
    bool cold=run_cycle(r,0,inject,dm,turbo);
    retro_reset();
    bool reset=run_cycle(r,1,inject,dm,turbo);
    retro_unload_game();retro_deinit();
    printf("RESULT status=%s cold=%u reset=%u\n",cold&&reset?"PASS":"FAIL",cold,reset);
    return cold&&reset?0:1;
}
