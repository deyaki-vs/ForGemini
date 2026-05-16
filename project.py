import os, json
from PyQt6.QtCore import QRect

def save_project(path, bpm, notes):
    data = {'bpm': bpm, 'notes': []}
    for n in notes:
        r = n['rect']
        data['notes'].append({'x': r.x(), 'y': r.y(), 'w': r.width(), 'h': r.height(), 'l': n['lyric'], 'p': n.get('pitch', [])})
    with open(path, 'w', encoding='utf-8') as f: json.dump(data, f, indent=4, ensure_ascii=False)

def load_any_project(path, rh, cw, hh, pw):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".snv": return load_snv(path)
    if ext == ".ust": return load_ust(path, rh, cw, hh, pw)
    return []

def load_snv(path):
    notes = []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for n in data['notes']:
                notes.append({'rect': QRect(n['x'], n['y'], n['w'], n['h']), 'lyric': n['l'], 'pitch': n.get('p', [])})
    except: pass
    return notes

def load_ust(path, rh, cw, hh, pw):
    notes = []; cur_x, cur_note = pw, {}
    try:
        with open(path, 'r', encoding='shift-jis', errors='ignore') as f:
            for line in f:
                if line.startswith("[#"):
                    if 'Lyric' in cur_note:
                        y = hh + (127 - int(cur_note.get('NoteNum', 60))) * rh
                        w = (int(cur_note.get('Length', 480)) / 480) * cw
                        notes.append({'rect': QRect(int(cur_x), int(y), int(w), rh), 'lyric': cur_note.get('Lyric', 'あ'), 'pitch': []})
                        cur_x += w
                    cur_note = {}
                elif "=" in line:
                    p = line.strip().split("=", 1)
                    if len(p) == 2: cur_note[p[0]] = p[1]
    except: pass
    return notes
