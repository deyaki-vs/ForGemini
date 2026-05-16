import os, subprocess, ctypes

def get_short_path(lp):
    try:
        b = ctypes.create_unicode_buffer(256)
        ctypes.windll.kernel32.GetShortPathNameW(lp, b, 256)
        return b.value.replace("/", "\\") if b.value else lp.replace("/", "\\")
    except: return lp.replace("/", "\\")

def render_note(res_path, voice_path, out_path, pitch, offset, length_ms):
    cmd = f'{get_short_path(res_path)} "{get_short_path(voice_path)}" "{get_short_path(out_path)}" {pitch} 100 "" {offset} {int(length_ms)}'
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, shell=True, cwd=os.path.dirname(res_path), creationflags=subprocess.CREATE_NO_WINDOW)
        p.communicate(timeout=60)
        return True
    except: return False
