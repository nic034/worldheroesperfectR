#!/usr/bin/env python3
"""Read-only, lossless C-ROM budget for caller-authored indexed PNG frames.

No game ROM is read or written. A candidate ceiling is a screening bound,
never proof of owned addresses or of complete character integration.
"""
import argparse
import json
from pathlib import Path

from PIL import Image
from fighter_tiles import compile_frames,compile_frames_with_flips,TILE_SIZE


def need(ok,message):
    if not ok:
        raise ValueError(message)


def load_frames(paths):
    """Preserve exactly the first 16 palette indices and the image geometry."""
    frames={};palette=None
    for path in sorted(map(Path,paths)):
        need(path.name not in frames,'duplicate frame name')
        with Image.open(path) as im:
            need(im.format=='PNG' and im.mode=='P','expected an indexed PNG: '+path.name)
            need(getattr(im,'n_frames',1)==1,'supply individual PNG frames, not an animation: '+path.name)
            w,h=im.size
            need(16<=w<=512 and 16<=h<=512 and w%16==h%16==0,'frame is not tile-aligned: '+path.name)
            colors=im.getpalette()
            need(isinstance(colors,list) and len(colors)>=48,'missing 16-color RGB palette: '+path.name)
            colors=tuple(colors[:48])
            need(palette is None or palette==colors,'palette indices differ between frames: '+path.name)
            palette=colors
            alpha=im.info.get('transparency')
            if isinstance(alpha,bytes):
                need(bool(alpha) and alpha[0]==0 and all(x==255 for x in alpha[1:16]),
                     'PNG alpha differs from hardware index-zero transparency: '+path.name)
            else:
                need(alpha is None or type(alpha) is int and alpha==0,
                     'PNG transparency is not index zero: '+path.name)
            data=list(im.tobytes())
            need(all(type(v) is int and 0<=v<=15 for v in data),'pixel index exceeds 15: '+path.name)
            frames[path.name]=[data[y*w:(y+1)*w] for y in range(h)]
    need(frames,'at least one indexed PNG frame required')
    return frames


def budget(frames,candidate_ceiling=None):
    need(candidate_ceiling is None or type(candidate_ceiling) is int and 0<=candidate_ceiling<=0x40000,
         'invalid provisional tile ceiling')
    exact=compile_frames(frames)
    flip=compile_frames_with_flips(frames)
    all_cells=sum(len(f.cells) for _,f in exact.frames)
    visible=sum(c is not None for _,f in exact.frames for c in f.cells)
    unique=len(exact.tiles);compact=len(flip.tiles)
    need(compact<=unique<=visible,'unexpected tile accounting')
    return {'status':'ORIGINAL_RESOURCE_BUDGET_ONLY','frame_count':len(exact.frames),
        'tile_cells':all_cells,'visible_tile_occurrences':visible,'transparent_tile_cells':all_cells-visible,
        'undeduplicated_visible_bytes':visible*TILE_SIZE,'exact_tile_bytes':unique*TILE_SIZE,
        'flip_tile_bytes':compact*TILE_SIZE,'unique_exact_tiles':unique,'unique_flip_tiles':compact,
        'saved_by_exact_dedup_bytes':(visible-unique)*TILE_SIZE,
        'saved_by_hardware_flip_bytes':(unique-compact)*TILE_SIZE,
        'provisional_ceiling_tiles':candidate_ceiling,
        'unallocated_margin_tiles':None if candidate_ceiling is None else candidate_ceiling-compact,
        'fits_provisional_ceiling':None if candidate_ceiling is None else compact<=candidate_ceiling,
        'external_tile_reuse_assumed':False,'ownership_verified':False,
        'activation_allowed':False,'rom_written':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames',type=Path,nargs='+',help='Caller-owned tile-aligned indexed PNG files')
    parser.add_argument('--candidate-ceiling',type=int)
    parser.add_argument('--out',type=Path,help='Optional new JSON report, never overwrite')
    args=parser.parse_args()
    report=budget(load_frames(args.frames),args.candidate_ceiling)
    text=json.dumps(report,indent=2)+'\n'
    if args.out:
        with args.out.open('x') as out:out.write(text)
    else:
        print(text,end='')


if __name__=='__main__':main()
