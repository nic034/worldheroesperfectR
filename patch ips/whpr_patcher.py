#!/usr/bin/env python3
"""World Heroes Perfect R — standalone IPS patcher (Python 3.9+, Tkinter)."""
import argparse
import hashlib
import json
import os
import queue
import tempfile
import threading
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from zlib import crc32

LIMIT = 1 << 24
PACK_NAME = 'WHPR_IPS_normalized.zip'


def identity(data):
    return len(data), f'{crc32(data):08x}', hashlib.sha1(data).hexdigest()


def apply_ips(source, patch):
    """IPS literal/RLE records and optional truncation; reject malformed data."""
    if not patch.startswith(b'PATCH') or len(source) > LIMIT:
        raise ValueError('Invalid IPS header or source size')
    out, pos = bytearray(source), 5
    while True:
        if pos + 3 > len(patch):
            raise ValueError('Missing IPS EOF')
        field = patch[pos:pos+3]; pos += 3
        if field == b'EOF':
            tail = patch[pos:]
            if len(tail) == 3:
                size = int.from_bytes(tail, 'big')
                out = out[:size] + bytes(max(0, size-len(out)))
            elif tail:
                raise ValueError('Invalid IPS EOF trailer')
            return bytes(out)
        offset = int.from_bytes(field, 'big')
        if pos + 2 > len(patch):
            raise ValueError('Truncated IPS record')
        size = int.from_bytes(patch[pos:pos+2], 'big'); pos += 2
        if size:
            if pos + size > len(patch):
                raise ValueError('Truncated IPS literal')
            data = patch[pos:pos+size]; pos += size
        else:
            if pos + 3 > len(patch):
                raise ValueError('Truncated IPS RLE')
            size = int.from_bytes(patch[pos:pos+2], 'big')
            if not size:
                raise ValueError('Empty IPS RLE')
            data = patch[pos+2:pos+3] * size; pos += 3
        end = offset + size
        if end > LIMIT:
            raise ValueError('IPS record exceeds 16 MiB')
        if end > len(out):
            out.extend(bytes(end-len(out)))
        out[offset:end] = data


def patch_rom(original, pack, output, report=print):
    """Validate original ZIP, patch bundle and exact target components before publishing."""
    original, pack, output = map(Path, (original, pack, output))
    output.mkdir(parents=True, exist_ok=True)
    rom, xml = output/'whpdm.zip', output/'neogeo.xml'
    if rom.exists() or xml.exists():
        raise FileExistsError('Choose an output folder without whpdm.zip or neogeo.xml')
    with ZipFile(original) as src, ZipFile(pack) as bundle:
        names = bundle.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate entries in patch bundle')
        manifest = json.loads(bundle.read('manifeste.json'))
        xml_data = bundle.read('neogeo.xml')
        expected = {}
        for node in ET.fromstring(xml_data).iter('rom'):
            name = node.get('name')
            if name:
                expected[name] = (node.get('crc'), node.get('sha1'))
        recipe = json.loads(bundle.read('source.json')) if 'source.json' in names else None
        if recipe is not None:
            if recipe.get('format') != 'whpr-source-parts-v1':
                raise ValueError('Unsupported source recipe')
            digest = hashlib.sha256(original.read_bytes()).hexdigest()
            if digest != recipe['sha256']:
                raise ValueError('Source ZIP SHA-256 mismatch. Use the exact WHP R source revision.')
        targets = [e['cible'] for e in manifest]
        if len(targets) != 24 or len(set(targets)) != 24 or set(targets) != set(expected):
            raise ValueError('Manifest and software list do not describe the same 24 ROMs')
        source = {}
        for info in src.infolist():
            if not info.is_dir() and info.file_size <= LIMIT:
                source.setdefault(f'{info.CRC:08x}', []).append(info)
        report('Checking original ROM revision...')
        with tempfile.TemporaryDirectory(prefix='.whpr-', dir=output) as tmp:
            temp = Path(tmp)
            with ZipFile(temp/'whpdm.zip', 'w', ZIP_DEFLATED) as dst:
                for i, entry in enumerate(manifest, 1):
                    name, ips = entry['cible'], entry['ips']
                    if Path(name).name != name or '/' in name or '\\' in name:
                        raise ValueError('Invalid target filename')
                    wanted = (entry['cible_taille'], entry['cible_crc32'], entry['cible_sha1'])
                    if expected[name] != wanted[1:]:
                        raise ValueError(f'{name}: manifest/XML hash mismatch')
                    if 'source_parts' in entry:
                        if recipe is None:
                            raise ValueError('Source-parts recipe missing')
                        pieces = []
                        total = 0
                        for part_name, offset, length in entry['source_parts']:
                            if type(offset) is not int or type(length) is not int or offset < 0 or length < 0 or total + length > wanted[0]:
                                raise ValueError('Invalid source slice')
                            if part_name is None:
                                if offset != 0:
                                    raise ValueError('Invalid zero-fill offset')
                                piece = bytes(length)
                            else:
                                raw = src.read(part_name)
                                if offset + length > len(raw):
                                    raise ValueError('Source slice out of range')
                                piece = raw[offset:offset+length]
                            pieces.append(piece)
                            total += length
                        data = b''.join(pieces)
                    elif entry['source'] == '(fichier vide)':
                        data = b''
                    else:
                        crc = entry.get('source_crc32', wanted[1])
                        candidates = source.get(crc, [])
                        if len(candidates) != 1:
                            raise ValueError(f'{name}: expected one original component CRC {crc}; found {len(candidates)}. Use the source ZIP matching this bundle.')
                        data = src.read(candidates[0])
                    if ips is not None:
                        raw = bundle.read(ips)
                        if len(raw) != entry['ips_taille']:
                            raise ValueError(f'{ips}: incorrect patch size')
                        data = apply_ips(data, raw)
                    if identity(data) != wanted:
                        raise ValueError(f'{name}: output size/CRC32/SHA-1 mismatch')
                    dst.writestr(name, data)
                    report(f'[{i:02d}/24] {name} — verified')
            with ZipFile(temp/'whpdm.zip') as check:
                if check.testzip() is not None:
                    raise ValueError('Output ZIP integrity check failed')
            (temp/'neogeo.xml').write_bytes(xml_data)
            # Exclusive creation prevents overwrite, even if another process creates a file.
            created = []
            try:
                for name, target in [('whpdm.zip', rom), ('neogeo.xml', xml)]:
                    with target.open('xb') as f:
                        created.append(target)
                        f.write((temp/name).read_bytes())
            except BaseException:
                for target in created:
                    target.unlink(missing_ok=True)
                raise
    report('PASS: 24/24 ROM components verified. Original ZIP unchanged.')
    return rom


def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root = tk.Tk(); root.title('World Heroes Perfect R | ROM Patcher')
    root.geometry('760x470'); root.resizable(False, False)
    style = ttk.Style(root); style.theme_use('clam')
    style.configure('TFrame', background='#f3f5f7')
    style.configure('TLabel', background='#f3f5f7', foreground='#17263b')
    style.configure('Header.TLabel', font=('Segoe UI', 19, 'bold'))
    style.configure('Accent.TButton', font=('Segoe UI', 11, 'bold'), padding=9)
    frame = ttk.Frame(root, padding=20); frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='WORLD HEROES PERFECT R', style='Header.TLabel').pack(anchor='w')
    ttk.Label(frame, text='Neo Geo AES / MVS  •  IPS patcher  •  Verified output').pack(anchor='w', pady=(0, 16))
    fields = ttk.Frame(frame); fields.pack(fill='x'); fields.columnconfigure(1, weight=1)
    adjacent = Path(__file__).resolve().with_name(PACK_NAME)
    original = tk.StringVar(); pack = tk.StringVar(value=str(adjacent) if adjacent.is_file() else '')
    output = tk.StringVar(value=str(Path.home()/'WHP_R'))
    for row, (label, var, folder) in enumerate([('Source WHP / WHPDM ZIP', original, False), ('IPS bundle ZIP', pack, False), ('Output folder', output, True)]):
        ttk.Label(fields, text=label).grid(row=row, column=0, sticky='w', padx=(0, 10), pady=5)
        ttk.Entry(fields, textvariable=var).grid(row=row, column=1, sticky='ew', pady=5)
        def browse(v=var, directory=folder):
            value = filedialog.askdirectory() if directory else filedialog.askopenfilename(filetypes=[('ZIP archives', '*.zip')])
            if value: v.set(value)
        ttk.Button(fields, text='Browse…', command=browse).grid(row=row, column=2, padx=(8, 0))
    progress = ttk.Progressbar(frame, maximum=24); progress.pack(fill='x', pady=(14, 8))
    log = tk.Text(frame, height=9, font=('Consolas', 10), background='white', foreground='#17263b', relief='solid', borderwidth=1, state='disabled')
    log.pack(fill='both', expand=True)
    status = tk.StringVar(value='Select the source ZIP matching the IPS bundle.')
    ttk.Label(frame, textvariable=status).pack(anchor='w', pady=(7, 0))
    messages = queue.Queue(); running = False
    def append(line):
        log.configure(state='normal'); log.insert('end', line+'\n'); log.see('end'); log.configure(state='disabled')
    def start():
        nonlocal running
        paths = tuple(v.get().strip() for v in (original, pack, output))
        if not all(paths):
            messagebox.showerror('Missing input', 'Select the matching source ROM, IPS bundle and output folder.'); return
        running = True; button.configure(state='disabled'); progress['value'] = 0; status.set('Patching…')
        def work():
            try: messages.put(('done', str(patch_rom(*paths, report=lambda s: messages.put(('log', s))))))
            except Exception as exc: messages.put(('error', str(exc)))
        threading.Thread(target=work, daemon=True).start()
    def poll():
        nonlocal running
        while True:
            try: kind, value = messages.get_nowait()
            except queue.Empty: break
            append(value)
            if kind == 'log' and value.startswith('['): progress['value'] = int(value[1:3])
            if kind in ('done', 'error'):
                running = False; button.configure(state='normal')
                status.set('PASS — ROM and MAME XML created.' if kind == 'done' else 'FAILED — see log; original unchanged.')
                if kind == 'error': messagebox.showerror('Patch failed', value)
        root.after(100, poll)
    def close():
        if running:
            messagebox.showinfo('Patch in progress', 'Please allow the current verification to finish.')
        else:
            root.destroy()
    button = ttk.Button(frame, text='PATCH & VERIFY ROM', style='Accent.TButton', command=start); button.pack(anchor='e', pady=(6, 0))
    root.protocol('WM_DELETE_WINDOW', close); root.after(100, poll); root.mainloop()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', nargs=3, metavar=('ORIGINAL', 'IPS_ZIP', 'OUTPUT_DIR'))
    args = parser.parse_args()
    if args.apply: patch_rom(*args.apply)
    else: gui()
