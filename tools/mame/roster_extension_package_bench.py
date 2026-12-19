#!/usr/bin/env python3
"""Original end-to-end synthetic state/script/collision/attack package in MAME.

The fixture uses the joint preflight then installs only its original synthetic
payloads in an original diagnostic image. It is not game integration or a
test of native animation scripts, collision semantics or actual gameplay.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import struct
import subprocess

from roster_emulator_bench import (ENTRY, MAIL, STACK, PASS, FAIL, _program,
                                   assemble, write_cartridge, run_mame, require)
from roster_extension_package import (CompactPlacement, CombatBundle, Grant, block,
        compact_blocks, collision_gate_block, prepare_package, sha)
from roster_capacity_gate import Span, physical_program_span, MIB, can_pack
from roster_state_compaction import fixed_screen_capacities
from fighter_contract import StateRow, ScriptPayload, COMBAT_WINDOWS, FIXED_WINDOW
from fighter_sprite_contract import TileReservation
from attack_contract import DIRECTORIES
from fighter_tiles import compile_frames_with_flips, orient_tile

TABLE = 0x10000
PLACEMENT = CompactPlacement(60,(0x90000,0x90200),(0x90400,0x90600,0x90800),0xa0000,0xa0200,0xa0400)
STATE_RECORD=struct.Struct('>IIII') # index/class/pointer/first script word
COLLISION_RECORD=struct.Struct('>III') # local attack id/pointer/record word
EVIDENCE_SHA=sha(b'original synthetic reservations; NOT game ownership proof')
SPRITES=bytes(32*MIB)
PALETTE=1
TILES=(5,6)


def original_tile(i):
    return [[(x*3+y*5+x*y+i*(x+1))%15+1 for x in range(16)] for y in range(16)]


def row_data():
    ids=[i%128 for i in range(384)]
    pointers=[0xb0000+4*(i%32) if i%2==0 else 0x250000+4*(i%32) for i in ids]
    return StateRow([(i//32)*8+i%8 for i in ids],pointers)


def script_marker(selector,address):
    return 0x3000+(0 if selector==FIXED_WINDOW else selector+1)*0x100+(address&0xff)//4


def collision_marker(selector,address):
    return 0x5000+selector*0x100+(address&0xff)//4


def attack_word(selector,row,index):
    return 0x6000+selector*0x200+row*0x20+index


def build_inputs(program,binutils):
    """All data below are arbitrary original diagnostic markers or pixels."""
    sources={'fixed':bytes(program[:MIB]),'sprites':SPRITES}
    for s in COMBAT_WINDOWS:
        start=(s+1)*MIB
        sources[f'bank{s}']=bytes(program[start:start+MIB])
    hashes={k:sha(v) for k,v in sources.items()}
    row=row_data()
    scripts=[]
    for p in sorted(set(row.pointers)):
        for w in (FIXED_WINDOW,) if p<MIB else COMBAT_WINDOWS:
            d=struct.pack('>HH',script_marker(w,p),0x4e71)
            scripts.append(ScriptPayload(w,p,d,sha(d)))
    bundles=[]
    for s in COMBAT_WINDOWS:
        addresses=tuple(0x260800+4*i for i in range(16))
        ptrs=tuple(addresses[i%16] for i in range(128))
        records=tuple((a,struct.pack('>HH',collision_marker(s,a),0x55aa)) for a in addresses)
        attack_addresses=tuple(0x270000+i*0x200 for i in range(len(DIRECTORIES)))
        attack_rows=tuple(b''.join(struct.pack('>H',attack_word(s,i,k)) for k in range(t.row_size//2))
                          for i,t in enumerate(DIRECTORIES))
        bundles.append(CombatBundle(s,0x260000,ptrs,records,attack_addresses,attack_rows))
    state_blocks,_=compact_blocks(row,PLACEMENT,binutils=binutils)
    blocks=list(state_blocks)
    for s in scripts:
        blocks.append(block(f'script-{s.address:x}','script', 'fixed' if s.window==FIXED_WINDOW
                            else f'bank{s.window}',s.address,s.data))
    for b in bundles:blocks.extend(b.blocks())
    blocks.append(collision_gate_block(bundles,PLACEMENT,binutils=binutils))
    grants=tuple(Grant(p.span,p.purpose,hashes[p.span.region],EVIDENCE_SHA) for p in blocks)
    atlas=compile_frames_with_flips({f'{i}-{f}':orient_tile(original_tile(i),f)
                                    for i in range(2) for f in range(4)})
    require(len(atlas.tiles)==len(TILES),'original atlas has unexpected tile count')
    hs=hashes['sprites']
    tile_grants=(TileReservation(5,7,hs,hs,EVIDENCE_SHA),)
    return dict(row=row,placement=PLACEMENT,scripts=tuple(scripts),combat=tuple(bundles),
                atlas=atlas,physical_tiles=TILES,palette=PALETTE,tile_reservations=tile_grants,
                sources=sources,c32_sprites=SPRITES,grants=grants,binutils=binutils)


def install_synthetic(program,gfx,package):
    for p in package.payloads:
        if p.span.region=='sprites':
            a,b=p.span.start,p.span.end
            gfx[a:b]=p.data
        else:
            a,b=physical_program_span(p.span)
            program[a:b]=p.data


def oracle(program,inputs):
    # Expectations independently derived from the diagnostic formulas, not by
    # decoding the installed compressed data or reading back its bytes.
    cursor=TABLE
    groups=[]
    row=inputs['row']
    for bundle in inputs['combat']:
        s=bundle.selector
        states=b''.join(STATE_RECORD.pack(0xCA000000|i,row.classes[i],p,
                              script_marker(FIXED_WINDOW if p<MIB else s,p))
                        for i,p in enumerate(row.pointers))
        sb=cursor; program[cursor:cursor+len(states)]=states;cursor+=len(states)
        collision=b''.join(COLLISION_RECORD.pack(0xAB000A00|i,bundle.collision_pointers[i],
                         collision_marker(s,bundle.collision_pointers[i])) for i in range(128))
        cb=cursor;program[cursor:cursor+len(collision)]=collision;cursor+=len(collision)
        attacks=[]
        for i,d in enumerate(DIRECTORIES):
            expected=b''.join(struct.pack('>H',attack_word(s,i,k)) for k in range(d.row_size//2))
            attacks.append((bundle.attack_addresses[i],cursor,d.row_size//2))
            program[cursor:cursor+len(expected)]=expected;cursor+=len(expected)
        groups.append({'selector':s,'state_records':sb,'collision_records':cb,
                       'collision_page':bundle.collision_address,'attacks':attacks,
                       'cases':384+2+5+128+4+5+sum(t.row_size//2 for t in DIRECTORIES)+2})
    require(cursor<0x80000,'oracle exceeds original test table space')
    return groups


def runner(groups,wrong_bank=False):
    lines=['.text','.globl _start','_start:', 'move.w #0x2700,%sr',
           f'movea.l #0x{STACK:x},%sp','move.b #0,0x3a0013','move.w #0,0x3c0006',
           'move.w #7,0x3c000c','move.b #0,0x300001',f'lea 0x{MAIL:x},%a0',
           'moveq #31,%d0','clear:','clr.l (%a0)+','dbra %d0,clear',f'move.l #0x52554e31,0x{MAIL:x}']
    for group,g in enumerate(groups,1):
        sel=g['selector']
        def passed():
            return [f'addq.l #1,0x{MAIL+4:x}',f'addq.l #1,0x{MAIL+0x30+(group-1)*4:x}',
                    'move.b #0,0x300001']
        lines += [f'move.l #{group},0x{MAIL+8:x}',f'move.w #{1 if wrong_bank and group==1 else sel},0x2ffff0',
                  f'cmpi.w #0x{0xb000+sel+1:x},0x201000','bne.w fail_bank',*passed()]
        lines += [f'lea 0x{g["state_records"]:x},%a6','move.w #383,%d7',
                  f'states_{group}:','move.l (%a6),%d0','moveq #20,%d3','move.w #0x271f,%sr',f'jsr 0x{PLACEMENT.state_gate_origin:x}',
                  'move.w %sr,%d5','cmpi.w #0x271f,%d5','bne.w fail_state',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_state',
                  'cmpi.w #20,%d3','bne.w fail_state','cmp.l (%a6),%d0','bne.w fail_state','cmp.l 4(%a6),%d1','bne.w fail_state',
                  'cmpa.l 8(%a6),%a0','bne.w fail_state','moveq #0,%d2','move.w (%a0),%d2',
                  'cmp.l 12(%a6),%d2','bne.w fail_script',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_state',
                  *passed(),f'lea {STATE_RECORD.size}(%a6),%a6',f'dbra %d7,states_{group}']
        for invalid in (384,65535):
            lines += [f'move.l #{invalid},%d0','moveq #20,%d3','move.w #0x271f,%sr',f'jsr 0x{PLACEMENT.state_gate_origin:x}',
                  'move.w %sr,%d5','cmpi.w #0x271f,%d5','bne.w fail_state',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_state',
                      'cmpi.l #-1,%d1','bne.w fail_state','cmpa.l #0,%a0','bne.w fail_state',*passed()]
        for invalid_fighter in (0,1,19,21,65535):
            lines += [f'move.w #{invalid_fighter},%d3','moveq #0,%d0',
                      'move.w #0x271f,%sr',f'jsr 0x{PLACEMENT.state_gate_origin:x}',
                  'move.w %sr,%d5','cmpi.w #0x271f,%d5','bne.w fail_state',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_state',
                      'cmpi.l #-1,%d1','bne.w fail_state','cmpa.l #0,%a0','bne.w fail_state',*passed()]
        lines += [f'lea 0x{g["collision_records"]:x},%a6','move.w #127,%d7','moveq #20,%d3',
                  f'collision_{group}:','move.l (%a6),%d0','move.w #0x270a,%sr',f'jsr 0x{PLACEMENT.collision_gate_origin:x}',
                  'move.w %sr,%d5','cmpi.w #0x270a,%d5','bne.w fail_collision',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_collision',
                  'cmpi.w #20,%d3','bne.w fail_collision','cmp.l (%a6),%d0','bne.w fail_collision','cmpa.l 4(%a6),%a0','bne.w fail_collision',
                  'moveq #0,%d2','move.w (%a0),%d2','cmp.l 8(%a6),%d2','bne.w fail_collision',
                  *passed(),f'lea {COLLISION_RECORD.size}(%a6),%a6',f'dbra %d7,collision_{group}']
        for invalid in (0,0x990,0xa80,65535):
            lines += [f'move.l #{invalid},%d0','moveq #20,%d3','move.w #0x270a,%sr',f'jsr 0x{PLACEMENT.collision_gate_origin:x}',
                  'move.w %sr,%d5','cmpi.w #0x270a,%d5','bne.w fail_collision',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_collision',
                      'cmpa.l #0,%a0','bne.w fail_collision',*passed()]
        for invalid_fighter in (0,1,19,21,65535):
            lines += [f'move.w #{invalid_fighter},%d3','move.l #0xa00,%d0','move.w #0x270a,%sr',f'jsr 0x{PLACEMENT.collision_gate_origin:x}',
                  'move.w %sr,%d5','cmpi.w #0x270a,%d5','bne.w fail_collision',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_collision',
                      'cmpa.l #0,%a0','bne.w fail_collision',*passed()]
        for i,(base,expected,count) in enumerate(g['attacks']):
            label=f'attack_{group}_{i}'
            lines += [f'lea 0x{base:x},%a0',f'lea 0x{expected:x},%a6',f'move.w #{count-1},%d7',
                      f'{label}:','move.w (%a6)+,%d2','cmp.w (%a0)+,%d2','bne.w fail_attack',
                      *passed(),f'dbra %d7,{label}']
        lines += [f'cmpi.w #0x{0xb000+sel+1:x},0x201000','bne.w fail_bank',*passed()]
    lines += [f'move.l #0x{PASS:x},0x{MAIL:x}','bra.w idle']
    for code,name in enumerate(('bank','state','script','collision','attack'),1):
        lines += [f'fail_{name}:',f'move.l #{code},0x{MAIL+12:x}','bra.w failure']
    lines += ['failure:',f'move.l #0x{FAIL:x},0x{MAIL:x}','idle:','move.b #0,0x300001','bra.s idle']
    return '\n'.join(lines)+'\n'


def build(output,binutils,mode):
    program=bytearray(_program())
    program[0x180:0x190]=b'ROSTER-DIAG-2026'
    inputs=build_inputs(program,binutils)
    package=prepare_package(**inputs)
    fixed_sizes=[len(p.data) for p in package.payloads if p.span.region=='fixed']
    package.report['synthetic_fixed_candidate_only_fit']=can_pack(fixed_sizes,fixed_screen_capacities())
    gfx=bytearray(SPRITES)
    install_synthetic(program,gfx,package)
    groups=oracle(program,inputs)
    if mode=='bad_script':
        # The second state is banked; change its first original marker after
        # preflight to ensure the runtime oracle catches corrupted contents.
        p=inputs['row'].pointers[1]
        a,_=physical_program_span(Span('bank0',p,p+2,'negative'))
        program[a]^=0x80
    elif mode=='bad_collision':
        a,_=physical_program_span(Span('bank0',groups[0]['collision_page'],groups[0]['collision_page']+4,'negative'))
        program[a+3]^=4
    src=runner(groups,mode=='wrong_bank')
    code,_=assemble(src,binutils)
    require(ENTRY+len(code)<TABLE,'runner overlaps oracle')
    program[ENTRY:ENTRY+len(code)]=code
    fingerprint=write_cartridge(output,program,sprites=bytes(gfx))
    (output/'runner.s').write_text(src)
    return {'mode':mode,'fixture_sha256':fingerprint,'program_sha256':sha(program),
            'groups':groups,'preflight':package.report}


def qualify(manifest,result):
    mode=manifest['mode']
    good=mode=='positive'
    counts=[g['cases'] for g in manifest['groups']]
    failure={'positive':0,'wrong_bank':1,'bad_script':3,'bad_collision':4}[mode]
    first={'wrong_bank':0,'bad_script':2,'bad_collision':392}.get(mode)
    expected=counts+[0]*(16-len(counts)) if good else [first]+[0]*15
    require(result['magic']==(PASS if good else FAIL) and result['failure']==failure
            and result['group']==(len(counts) if good else 1)
            and result['completed']==sum(expected) and result['group_counts']==expected,
            'unexpected integrated CPU result')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mame',required=True)
    p.add_argument('--binutils-prefix',default='m68k-linux-gnu-')
    p.add_argument('--bios-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    results=[]
    for profile in ('aes:unibios40','neogeo:euro'):
        for mode in ('positive','wrong_bank','bad_script','bad_collision'):
            out=a.out/(profile.replace(':','-')+'-'+mode)
            manifest=build(out,a.binutils_prefix,mode)
            result=run_mame(a.mame,profile,out.resolve(),a.bios_dir.resolve(),120)
            qualify(manifest,result)
            results.append({'profile':profile,'manifest':manifest,'cpu_result':result})
            print(profile,mode,result['completed'],'PASS',flush=True)
    report={'status':'PASS_SYNTHETIC_PACKAGE_DISPATCH_ONLY','emulator':subprocess.check_output([a.mame,'-version'],text=True).strip(),
            'profiles':results,'actual_game_tested':False,'activation_allowed':False,'production_rom_written':False}
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
