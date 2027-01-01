#!/usr/bin/env python3
"""Compare already captured combat traces, independent of repeated frames.

A faster or slower renderer can repeat a state on more video frames without
changing the sequence of gameplay events. Different damage/state transitions,
however, mean the replay is not equivalent and cannot alone qualify fluidity.
"""
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path

FIELDS = ('st1','st2','atk1','atk2','life1','life2')
DAMAGE = ('life1','life2')


def read_trace(path):
    with path.open(newline='') as f:
        reader = csv.DictReader(f)
        required = {'t', *FIELDS}
        if not required <= set(reader.fieldnames or ()):
            raise ValueError(f'{path}: missing combat columns')
        rows = []
        last = 0
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f'{path}: malformed row')
            t = int(row['t'])
            if t != last + 1:
                raise ValueError(f'{path}: missing, duplicate or reordered frame')
            last = t
            values = tuple(int(row[k]) for k in FIELDS)
            if any(not 0 <= v <= 65535 for v in values):
                raise ValueError(f'{path}: invalid state/damage value')
            rows.append(values)
        if not rows:
            raise ValueError(f'{path}: empty trace')
    return rows


def signature(rows, fields):
    indexes = tuple(FIELDS.index(field) for field in fields)
    # Drop only consecutive identical observations; order and recurring
    # state transitions remain significant.
    return [k for k,_ in itertools.groupby(tuple(r[i] for i in indexes) for r in rows)]


def compare(before_path, after_path, *, min_frames=1198):
    try:
        before, after = read_trace(before_path), read_trace(after_path)
        if min(len(before),len(after)) < min_frames or len(before) != len(after):
            raise ValueError('incomplete or unequal video frame coverage')
        result = dict(status='PASS', frames=len(before), groups={})
        for name,fields in (('damage',DAMAGE),('state_attack_damage',FIELDS)):
            b,a=signature(before,fields),signature(after,fields)
            a_hash=hashlib.sha256(json.dumps(a,separators=(',',':')).encode()).hexdigest()
            b_hash=hashlib.sha256(json.dumps(b,separators=(',',':')).encode()).hexdigest()
            first_diff=next((i for i,(x,y) in enumerate(itertools.zip_longest(b,a))
                             if x!=y), None)
            changed=first_diff is not None
            if changed: result['status']='NOT_EQUIVALENT'
            result['groups'][name]=dict(before_count=len(b),after_count=len(a),
                                        before_digest=b_hash,after_digest=a_hash,
                                        first_difference=first_diff,
                                        before_first_difference=b[first_diff] if changed and first_diff<len(b) else None,
                                        after_first_difference=a[first_diff] if changed and first_diff<len(a) else None,
                                        before_final=b[-1], after_final=a[-1])
        return result
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as e:
        return dict(status='INCOMPLETE', reason=str(e))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before',type=Path)
    parser.add_argument('after',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    res=compare(args.before,args.after)
    output=json.dumps(res,indent=2)+'\n'
    if args.out: args.out.write_text(output)
    print(output,end='')
    return int(res['status']!='PASS')


if __name__=='__main__': raise SystemExit(main())
