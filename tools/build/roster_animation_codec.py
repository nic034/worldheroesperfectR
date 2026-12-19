#!/usr/bin/env python3
"""Original compact animation/event VM for authorized extension resources.

Not the historical game's script ABI. The immutable tables are compiled and
validated off target; the runtime only validates its cursor and event inputs.
"""
from dataclasses import dataclass, replace
import struct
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
    directory: bytes  # offset in cue units (u16), frame count, successor
    commands: bytes  # state, event, target, zero (aligned)
    stream: bytes    # cue IDs or inline cue bytes
    dictionary: bytes
    indexed: bool
    state_count: int
    command_count: int

    @property
    def size(self):
        return sum(len(x) for x in (self.directory,self.commands,self.stream,self.dictionary))

    def cue(self,state,frame):
        start,count,_=struct.unpack_from('>HBB',self.directory,4*state)
        require(0 <= frame < count,'invalid frame cursor')
        index=start+frame
        if self.indexed:
            index=self.stream[index]
            return Cue(*self.dictionary[4*index:4*index+4])
        return Cue(*self.stream[4*index:4*index+4])

    def roundtrip(self):
        states=[]
        for i in range(self.state_count):
            _,count,succ=struct.unpack_from('>HBB',self.directory,4*i)
            states.append(State(tuple(self.cue(i,j) for j in range(count)),succ))
        commands=tuple(Command(*self.commands[i:i+3]) for i in range(0,len(self.commands),4))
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
    binary=search=='binary'
    if binary:
        require(type(packed.state_count) is int and 1<=packed.state_count<=256
                and type(packed.command_count) is int and 0<=packed.command_count<=255,
                'invalid canonical table counts')
        # The binary tail must use sorted unsigned keys; every key must
        # be unique across both the original-order prefix and the tail.
        # Reject malformed hand-constructed Packed objects, not commands.
        require(len(packed.commands)==4*packed.command_count,'command table size mismatch')
        keys=[int.from_bytes(packed.commands[i:i+2],'big')
              for i in range(0,len(packed.commands),4)]
        require(len(set(keys))==len(keys),'duplicate command keys')
        tail=keys[HOT_COMMANDS:]
        require(all(a<b for a,b in zip(tail,tail[1:])),'command tail keys not strictly sorted')
        require(all(0<k%256 and k//256<packed.state_count
                    and packed.commands[4*i+2]<packed.state_count
                    and packed.commands[4*i+3]==0 for i,k in enumerate(keys)),
                'invalid canonical command record')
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
                  'prefix_next:','addq.l #4,%a1','dbra %d6,prefix_scan']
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
    if packed.indexed:
        lines += ['move.b (%a1,%d5.l),%d5','andi.l #255,%d5',f'lea 0x{dictionary:x},%a1']
    lines += ['lsl.l #2,%d5','move.l (%a1,%d5.l),%d4','ori #1,%ccr','rts',
              'missing_frame:','andi #0xfe,%ccr','rts','invalid:','moveq #-1,%d4','andi #0xfe,%ccr','rts']
    return '\n'.join(lines)+'\n'
