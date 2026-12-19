#!/usr/bin/env python3
"""Original compact animation/event VM for authorized extension resources.

Not the historical game's script ABI. The immutable tables are compiled and
validated off target; the runtime only validates its cursor and event inputs.
"""
from dataclasses import dataclass, replace
import struct
import heapq
from collections import deque

NO_ATTACK = 255
NO_EVENT = 0
HOT_COMMANDS = 8


def require(ok, message):
    if not ok:
        raise ValueError(message)


def byte(n):
    return type(n) is int and 0 <= n <= 255


@dataclass(frozen=True)
class Cue:
    duration: int
    pose: int
    body: int
    attack: int = NO_ATTACK

    def bytes(self):
        require(all(byte(x) for x in (self.duration,self.pose,self.body,self.attack))
                and self.duration > 0, 'invalid cue fields')
        return bytes((self.duration,self.pose,self.body,self.attack))


@dataclass(frozen=True)
class State:
    cues: tuple[Cue,...]
    successor: int


@dataclass(frozen=True)
class Command:
    state: int
    event: int
    target: int


@dataclass(frozen=True)
class Animation:
    states: tuple[State,...]
    commands: tuple[Command,...]
    pose_count: int
    body_count: int
    attack_count: int

    def validate(self):
        n = len(self.states)
        require(1 <= n <= 256, 'state count must fit one byte')
        require(type(self.pose_count) is int and 1 <= self.pose_count <= 256
                and type(self.body_count) is int and 1 <= self.body_count <= 256
                and type(self.attack_count) is int and 0 <= self.attack_count <= 128,
                'resource count outside field range')
        graph = [set() for _ in self.states]
        keys = set()
        for i,s in enumerate(self.states):
            require(isinstance(s,State) and 1 <= len(s.cues) <= 255
                    and byte(s.successor) and s.successor < n,'invalid animation state')
            graph[i].add(s.successor)
            for c in s.cues:
                require(isinstance(c,Cue),'invalid cue')
                c.bytes()
                require(c.pose < self.pose_count and c.body < self.body_count
                        and (c.attack == NO_ATTACK or c.attack < self.attack_count),
                        'cue refers to missing resource')
        require(len(self.commands) <= 255,'too many event rules')
        for c in self.commands:
            require(isinstance(c,Command) and byte(c.state) and c.state < n
                    and byte(c.target) and c.target < n and byte(c.event) and c.event != NO_EVENT,
                    'invalid event rule')
            require((c.state,c.event) not in keys,'ambiguous event rule')
            keys.add((c.state,c.event)); graph[c.state].add(c.target)
        def walk(edges):
            seen = {0}; queue = deque([0])
            while queue:
                for v in edges[queue.popleft()]-seen:
                    seen.add(v); queue.append(v)
            return seen
        reverse = [set() for _ in graph]
        for i,edges in enumerate(graph):
            for j in edges: reverse[j].add(i)
        require(len(walk(graph)) == n,'unreachable animation state')
        require(len(walk(reverse)) == n,'state cannot return to idle')


@dataclass(frozen=True)
class Packed:
    directory: bytes  # cue offset, frame count, optional successor
    commands: bytes  # state, event, target, zero (aligned)
    stream: bytes    # cue IDs or inline cue bytes
    dictionary: bytes
    indexed: bool
    state_count: int
    command_count: int
    directory_format: str = 'wide'  # wide (4), short (3), idle (2)
    command_format: str = 'wide'  # wide (4), hot3 (3-byte hot prefix, aligned tail)
    tuned: bool = False

    @property
    def size(self):
        return sum(len(x) for x in (self.directory,self.commands,self.stream,self.dictionary))

    def entry(self,state):
        require(type(state) is int and 0<=state<self.state_count,'invalid state cursor')
        if self.directory_format=='wide':
            return struct.unpack_from('>HBB',self.directory,4*state)
        if self.directory_format=='short':
            return struct.unpack_from('>BBB',self.directory,3*state)
        require(self.directory_format=='idle','unknown directory format')
        start,count=struct.unpack_from('>BB',self.directory,2*state)
        return start,count,0

    def cue(self,state,frame):
        start,count,_=self.entry(state)
        require(0 <= frame < count,'invalid frame cursor')
        index=start+frame
        if self.indexed:
            index=self.stream[index]
            return Cue(*self.dictionary[4*index:4*index+4])
        return Cue(*self.stream[4*index:4*index+4])

    def command_offsets(self):
        require(self.command_format in ('wide','hot3'),'unknown command format')
        if self.command_format=='wide':
            return tuple(range(0,4*self.command_count,4))
        hot=min(HOT_COMMANDS,self.command_count)
        end=(3*hot+1)&~1
        return tuple(3*i for i in range(hot))+tuple(end+4*i for i in range(self.command_count-hot))

    def command_records(self):
        return tuple(Command(*self.commands[i:i+3]) for i in self.command_offsets())

    def roundtrip(self):
        states=[]
        for i in range(self.state_count):
            _,count,succ=self.entry(i)
            states.append(State(tuple(self.cue(i,j) for j in range(count)),succ))
        commands=self.command_records()
        return tuple(states),commands


def encode(animation, *, indexed):
    """Deduplicate whole/subsequence timelines, optionally dictionary-pack cues.

    Longest-first deterministic placement reuses an existing exact substring.
    The indexed stream is byte-aligned; padding is counted explicitly.
    """
    animation.validate()
    unique=sorted({c.bytes() for s in animation.states for c in s.cues})
    require(not indexed or len(unique)<=256,'cue dictionary exceeds byte indices')
    ids={c:i for i,c in enumerate(unique)}
    unit=1 if indexed else 4
    sequences=[bytes(ids[c.bytes()] for c in s.cues) if indexed else
               b''.join(c.bytes() for c in s.cues) for s in animation.states]
    stream=bytearray(); offsets={}
    for seq in sorted(set(sequences),key=lambda s:(-len(s),s)):
        offset=stream.find(seq)
        while offset>=0 and offset%unit:
            offset=stream.find(seq,offset+1)
        if offset<0:
            # Reuse a matching aligned suffix/prefix, not only full sequences.
            shared=next((k for k in range(min(len(stream),len(seq)),0,-unit)
                         if stream[-k:]==seq[:k]),0)
            offset=len(stream)-shared; stream.extend(seq[shared:])
        offsets[seq]=offset//unit
    require(len(stream)//unit <= 65536,'timeline offsets exceed u16')
    directory=b''.join(struct.pack('>HBB',offsets[seq],len(s.cues),s.successor)
                       for s,seq in zip(animation.states,sequences))
    if len(stream)%2:stream.append(0)
    commands=b''.join(bytes((c.state,c.event,c.target,0)) for c in animation.commands)
    packed=Packed(directory,commands,bytes(stream),b''.join(unique) if indexed else b'',
                  indexed,len(animation.states),len(animation.commands))
    require(packed.roundtrip()==(animation.states,animation.commands),'lossless roundtrip failed')
    return packed


def tick(animation,state,frame,elapsed,event):
    """Uncompressed reference tick: command first, return cue, advance cursor.

    Inputs are logical events, not a directional-input recognizer or AI.
    A command may intentionally restart its own state.
    """
    require(all(byte(v) for v in (state,frame,elapsed,event)) and state<len(animation.states),
            'invalid cursor')
    s=animation.states[state]
    require(frame<len(s.cues) and elapsed<s.cues[frame].duration,'invalid cursor')
    for cmd in animation.commands:
        if (cmd.state,cmd.event)==(state,event):
            state,frame,elapsed=cmd.target,0,0
            s=animation.states[state]
            break
    cue=s.cues[frame]
    elapsed+=1
    if elapsed==cue.duration:
        elapsed=0; frame+=1
        if frame==len(s.cues):
            state,frame=s.successor,0
    return state,frame,elapsed,int.from_bytes(cue.bytes(),'big')


def encode_searchable(animation, *, indexed):
    """Keep the first eight input-order keys, sort only the remaining unique keys."""
    animation.validate()
    ordered=animation.commands[:HOT_COMMANDS]+tuple(sorted(animation.commands[HOT_COMMANDS:],key=lambda c:(c.state,c.event)))
    return encode(replace(animation,commands=ordered),indexed=indexed)


def aligned_find(haystack,needle,stride):
    pos=haystack.find(needle)
    while pos>=0 and pos%stride:
        pos=haystack.find(needle,pos+1)
    return pos


def overlap_stream(sequences,stride):
    """Deterministic maximum-overlap greedy superstring, on complete cues.

    This is an offline heuristic, not a proof of globally minimal size.
    The caller retains the old stream if this heuristic is worse.
    """
    require(stride in (1,4) and sequences and all(s and len(s)%stride==0 for s in sequences),
            'invalid aligned sequences')
    unique=sorted(set(sequences),key=lambda s:(-len(s),s))
    retained=[]
    for seq in unique:
        if not any(aligned_find(other,seq,stride)>=0 for other in retained):
            retained.append(seq)
    active=dict(enumerate(retained)); next_id=len(active); heap=[]
    def offer(i,j):
        a,b=active[i],active[j]
        for n in range(min(len(a),len(b)),0,-stride):
            if a.endswith(b[:n]):
                # Stable integer tie-break; no insertion-order dependency.
                heapq.heappush(heap,(-n,i,j))
                return
    for i in active:
        for j in active:
            if i!=j: offer(i,j)
    while heap:
        negative,i,j=heapq.heappop(heap)
        if i not in active or j not in active:
            continue
        a,b=active.pop(i),active.pop(j)
        k=next_id; next_id+=1
        active[k]=a+b[-negative:]
        for other in active:
            if other!=k:
                offer(k,other);offer(other,k)
    return b''.join(sorted(active.values(),key=lambda s:(-len(s),s)))


def encode_optimized(animation, *, indexed):
    """Lossless optional compact directory/overlap layout for the hybrid VM."""
    base=encode_searchable(animation,indexed=indexed)
    stride=1 if indexed else 4
    entries=[base.entry(i) for i in range(base.state_count)]
    seqs=[base.stream[start*stride:(start+count)*stride] for start,count,_ in entries]
    alternative=overlap_stream(seqs,stride)
    if len(alternative)%2:alternative+=b'\0'
    require(all(aligned_find(alternative,seq,stride)>=0 for seq in seqs),'lost timeline in overlap pack')
    # Tie-break on addressability, otherwise keep the old layout.
    offsets=[aligned_find(alternative,seq,stride)//stride for seq in seqs]
    if len(alternative)<len(base.stream) or (len(alternative)==len(base.stream)
                                              and max(offsets)<max(x[0] for x in entries)):
        stream=alternative
        entries=[(offset,count,succ) for offset,(_,count,succ) in zip(offsets,entries)]
    else:
        stream=base.stream
    require(all(0<=start<=65535 for start,_,_ in entries),'optimized timeline offset overflow')
    fmt='wide'
    if all(start<=255 for start,_,_ in entries):
        fmt='idle' if all(succ==0 for _,_,succ in entries) else 'short'
    if fmt=='idle':
        directory=b''.join(bytes((start,count)) for start,count,_ in entries)
    elif fmt=='short':
        directory=b''.join(bytes(row) for row in entries)
    else:
        directory=b''.join(struct.pack('>HBB',*row) for row in entries)
    if len(directory)%2:directory+=b'\0'
    packed=replace(base,directory=directory,stream=stream,directory_format=fmt)
    require(packed.roundtrip()==base.roundtrip(),'optimized codec roundtrip failed')
    require(packed.size<=base.size,'optimized layout larger than original')
    return packed


def encode_tuned(animation, *, indexed):
    """Compress the hot command prefix and tune scratch-register cue reads.

    Three byte records are safe because the hot scan performs only byte
    accesses. A binary tail retains its unsigned aligned word keys. Padding
    is counted even when an odd hot-only table has no binary tail.
    """
    base=encode_optimized(animation,indexed=indexed)
    hot=min(HOT_COMMANDS,base.command_count)
    commands=b''.join(base.commands[4*i:4*i+3] for i in range(hot))
    if len(commands)%2:commands+=b'\0'
    commands+=base.commands[4*hot:]
    p=replace(base,commands=commands,command_format='hot3',tuned=True)
    require(p.roundtrip()==base.roundtrip() and p.size<=base.size,'tuned codec roundtrip or size failed')
    return p


def validate_command_table(packed):
    require(type(packed.state_count) is int and 1<=packed.state_count<=256
            and type(packed.command_count) is int and 0<=packed.command_count<=255,
            'invalid canonical table counts')
    hot=min(HOT_COMMANDS,packed.command_count)
    if packed.command_format=='wide':
        end=4*packed.command_count
        padding=tuple(4*i+3 for i in range(packed.command_count))
    else:
        require(packed.command_format=='hot3','unknown command format')
        tail=(3*hot+1)&~1
        end=tail+4*(packed.command_count-hot)
        padding=tuple(range(3*hot,tail))+tuple(tail+4*i+3 for i in range(packed.command_count-hot))
    require(len(packed.commands)==end,'command table size mismatch')
    require(not any(packed.commands[i] for i in padding),'invalid canonical command record')
    records=packed.command_records()
    keys=[(r.state<<8)|r.event for r in records]
    require(len(set(keys))==len(keys),'duplicate command keys')
    tail=keys[HOT_COMMANDS:]
    require(all(a<b for a,b in zip(tail,tail[1:])),'command tail keys not strictly sorted')
    require(all(0<r.event and r.state<packed.state_count and r.target<packed.state_count for r in records),
            'invalid canonical command record')


def validate_compact_directory(packed):
    fmt=packed.directory_format
    require(fmt in ('wide','short','idle'),'unknown directory format')
    if fmt=='wide':
        return
    require(type(packed.state_count) is int and 1<=packed.state_count<=256,'invalid compact state count')
    width=2 if fmt=='idle' else 3
    size=width*packed.state_count
    require(len(packed.directory)==((size+1)&~1) and not any(packed.directory[size:]),
            'invalid compact directory length or padding')
    stride=1 if packed.indexed else 4
    require(packed.stream and len(packed.stream)%2==0 and len(packed.stream)%stride==0,
            'invalid compact timeline')
    if packed.indexed:
        require(0<len(packed.dictionary)<=1024 and len(packed.dictionary)%4==0,
                'invalid compact cue dictionary')
    else:
        require(not packed.dictionary,'unexpected inline dictionary')
    for i in range(packed.state_count):
        start,count,succ=packed.entry(i)
        require(count>0 and succ<packed.state_count and (start+count)*stride<=len(packed.stream),
                'invalid compact state entry')
        if packed.indexed:
            require(all(v<len(packed.dictionary)//4 for v in packed.stream[start:start+count]),
                    'invalid compact cue ID')
            require(all(packed.dictionary[4*v] for v in packed.stream[start:start+count]),
                    'zero duration compact cue')
        else:
            require(all(packed.stream[4*v] for v in range(start,start+count)),
                    'zero duration compact cue')


def assembly(packed, directory, commands, stream, dictionary, *, search='linear'):
    """Original MC68000 tick. D0-3.W inputs (zero extended); D0-2 output
    cursor, D4 cue; -1 on invalid cursor (carry clear), carry set on success. Clobbers D5/D6, A0/A1 and CCR.
    Validates full word inputs before indexing and leaves cursor on rejection.
    """
    origins=(directory,commands,stream,dictionary)
    require(all(type(origin) is int and origin%2==0 for origin in origins),
            'unaligned table address')
    require(any(all(low<=origin<high for origin in origins)
                for low,high in ((0,0x100000),(0x200000,0x300000))),
            'tables must share one fixed or selected bank window')
    require(search in ('linear','binary'),'unknown command search')
    validate_compact_directory(packed)
    binary=search=='binary'
    require(type(packed.tuned) is bool,'invalid tuning flag')
    require(packed.command_format=='wide' or binary,'hot3 requires hybrid search')
    if binary:
        validate_command_table(packed)
    lines=['.text','.globl _start','_start:',
           f'cmpi.w #{packed.state_count},%d0','bcc.w invalid',
           'cmpi.w #256,%d1','bcc.w invalid']
    lines += ['cmpi.w #256,%d2','bcc.w invalid']
    lines += ['cmpi.w #256,%d3','bcc.w invalid',
              'bsr.w load_cue','bcc.w invalid',
              'check_duration:','move.l %d4,%d6','rol.l #8,%d6','andi.w #255,%d6',
              'cmp.w %d6,%d2','bcc.w invalid']
    if packed.command_count and binary:
        # Keep at most eight original-order rules on the exact short linear
        # path. The remaining sorted interval halves on every iteration.
        # The no-event path reuses its already validated duration.
        hot=min(HOT_COMMANDS,packed.command_count)
        tail=packed.command_count-hot
        lines += ['tst.w %d3','beq.s advance_duration',f'lea 0x{commands:x},%a1',
                  f'move.w #{hot-1},%d6','prefix_scan:',
                  'cmp.b (%a1),%d0','bne.s prefix_next','cmp.b 1(%a1),%d3','bne.s prefix_next',
                  'found_target:','moveq #0,%d0','move.b 2(%a1),%d0',
                  'moveq #0,%d1','moveq #0,%d2','bsr.w load_cue','bra.s advance',
                  'prefix_next:',f"addq.l #{3 if packed.command_format=='hot3' else 4},%a1",'dbra %d6,prefix_scan']
        if tail:
            lines += ['move.l %d7,-(%sp)','move.w %d0,%d7','lsl.w #8,%d7','or.w %d3,%d7',
                      f'move.w #{tail},%d6',
                      'search_loop:','tst.w %d6','beq.s not_found',
                      'move.w %d6,%d5','lsr.w #1,%d5','lsl.w #2,%d5',
                      'cmp.w (%a1,%d5.w),%d7','beq.s found','bcs.s lower',
                      'lea 4(%a1,%d5.w),%a1','lsr.w #2,%d5','sub.w %d5,%d6',
                      'subq.w #1,%d6','bra.s search_loop','lower:',
                      'lsr.w #1,%d6','bra.s search_loop',
                      'found:','adda.w %d5,%a1','move.l (%sp)+,%d7','bra.s found_target',
                      'not_found:','move.l (%sp)+,%d7']
    elif packed.command_count:
        lines += ['tst.w %d3','beq.s advance',f'lea 0x{commands:x},%a1',
                  f'move.w #{packed.command_count-1},%d6','scan:',
                  'cmp.b (%a1),%d0','bne.s next_cmd','cmp.b 1(%a1),%d3','bne.s next_cmd',
                  'moveq #0,%d0','move.b 2(%a1),%d0','moveq #0,%d1','moveq #0,%d2',
                  'bsr.w load_cue','bra.s advance','next_cmd:',
                  'addq.l #4,%a1','dbra %d6,scan']
    lines += ['advance:']
    if not binary or packed.command_count:
        lines += ['move.l %d4,%d6','rol.l #8,%d6','andi.w #255,%d6']
    lines += ['advance_duration:','addq.w #1,%d2','cmp.w %d6,%d2','bcs.s done',
              'moveq #0,%d2','addq.w #1,%d1','cmp.b 2(%a0),%d1','bcs.s done',
              'moveq #0,%d1','moveq #0,%d0','move.b 3(%a0),%d0','done:','ori #1,%ccr','rts',
              'load_cue:',f'lea 0x{directory:x},%a0','move.w %d0,%d5','lsl.w #2,%d5',
              'adda.w %d5,%a0','cmp.b 2(%a0),%d1','bcc.s missing_frame',
              'moveq #0,%d5','move.w (%a0),%d5','add.w %d1,%d5',
              f'lea 0x{stream:x},%a1']
    if packed.indexed and packed.tuned:
        lines += ['moveq #0,%d6','move.b (%a1,%d5.l),%d6',f'lea 0x{dictionary:x},%a1',
                  'lsl.w #2,%d6','move.l (%a1,%d6.w),%d4']
    else:
        if packed.indexed:
            lines += ['move.b (%a1,%d5.l),%d5','andi.l #255,%d5',f'lea 0x{dictionary:x},%a1']
        lines += ['lsl.l #2,%d5','move.l (%a1,%d5.l),%d4']
    lines += ['ori #1,%ccr','rts',
              'missing_frame:','andi #0xfe,%ccr','rts','invalid:','moveq #-1,%d4','andi #0xfe,%ccr','rts']
    if packed.tuned:
        # D6 is scratch. The low word after SWAP + LSR holds the duration;
        # the upper word is never consumed by the VM's word comparisons.
        i=0
        while i<len(lines)-1:
            if lines[i:i+2]==['rol.l #8,%d6','andi.w #255,%d6']:
                lines[i:i+2]=['swap %d6','lsr.w #8,%d6']
            i+=1
    if packed.directory_format!='wide':
        # The byte-wide offset is zero-extended before adding the frame.
        # All directory reads are byte accesses, including odd short rows.
        lines=[('cmp.b 1(%a0),%d1' if x=='cmp.b 2(%a0),%d1' else
                'move.b (%a0),%d5' if x=='move.w (%a0),%d5' else x) for x in lines]
        i=lines.index('load_cue:')+3
        require(lines[i]=='lsl.w #2,%d5','unexpected directory index sequence')
        lines[i:i+1]=['add.w %d5,%d5']+(['add.w %d0,%d5'] if packed.directory_format=='short' else [])
        i=lines.index('move.b 3(%a0),%d0')
        if packed.directory_format=='idle':
            del lines[i]
        else:
            lines[i]='move.b 2(%a0),%d0'
    return '\n'.join(lines)+'\n'
