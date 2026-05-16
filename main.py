import sys, os, time, wave, shutil, array, json, random, zipfile
from concurrent.futures import ThreadPoolExecutor
import pygame
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
import core, project, gui_parts, actions, phonemizer

class SnVoiceApp(QMainWindow):
    def __init__(self):
        super().__init__()
        pygame.mixer.init(frequency=44100)
        self.setAcceptDrops(True) # Включаем поддержку Drag and Drop
        
        if getattr(sys, 'frozen', False): self.base_path = os.path.dirname(sys.executable)
        else: self.base_path = os.path.dirname(os.path.abspath(__file__))
        
        for d in ["voice", "resamplers", "temp"]: os.makedirs(os.path.join(self.base_path, d), exist_ok=True)
        
        self.v_db, self.res_path, self.v_name = {}, "", "None"
        self.f_wav = os.path.join(self.base_path, "out.wav")
        self.is_playing = False; self.start_perf = 0; self.snap_value = 4 
        
        self.init_ui()
        self.auto_scan()
        self.timer = QTimer(); self.timer.timeout.connect(self.upd_pb)

    def init_ui(self):
        self.setWindowTitle("SnVoice STANDARD 1alpha")
        self.resize(1440, 900) 
        self.setStyleSheet(gui_parts.get_main_style())
        c = QWidget(); self.setCentralWidget(c); l = QVBoxLayout(c); t = QHBoxLayout(); l.addLayout(t)
        
        for n in ["Select", "Pencil", "Eraser", "Pitch", "PLAY", "PAUSE", "RENDER"]:
            btn = QPushButton(); btn.setFixedSize(28, 28); btn.setIcon(gui_parts.create_custom_icon(n, size=22))
            btn.clicked.connect(lambda ch, x=n: self.handle_btn(x)); t.addWidget(btn)
        
        t.addSpacing(10)
        self.ph_btn = QPushButton("PHONEMIZER"); self.ph_btn.setFixedSize(85, 28)
        ph_menu = QMenu(self)
        ph_menu.addAction("CV", lambda: self.apply_phonemizer("CV"))
        ph_menu.addAction("VCV", lambda: self.apply_phonemizer("VCV"))
        ph_menu.addAction("CVVC", lambda: self.apply_phonemizer("CVVC"))
        self.ph_btn.setMenu(ph_menu); t.addWidget(self.ph_btn)

        for n in ["SAVE", "LOAD", "VOICE", "ENGINE", "EXPORT"]:
            btn = QPushButton(n); btn.setFixedHeight(28); btn.clicked.connect(lambda ch, x=n: self.handle_btn(x)); t.addWidget(btn)
        
        self.snap_combo = QComboBox(); self.snap_combo.addItems(["1/1", "1/2", "1/4", "1/8", "1/16", "1/32", "1/64"])
        self.snap_combo.setCurrentIndex(2); self.snap_combo.currentTextChanged.connect(self.change_snap)
        self.snap_combo.setFixedHeight(28)
        t.addWidget(QLabel(" Snap:")); t.addWidget(self.snap_combo)
        
        self.bpm_box = QSpinBox(); self.bpm_box.setRange(20, 300); self.bpm_box.setValue(120); self.bpm_box.setFixedHeight(28)
        t.addWidget(QLabel(" BPM:")); t.addWidget(self.bpm_box)
        
        self.vu_meter = QProgressBar(); self.vu_meter.setFixedSize(120, 12); self.vu_meter.setTextVisible(False)
        self.vu_meter.setRange(0, 100); self.vu_meter.setValue(0)
        self.vu_meter.setStyleSheet("QProgressBar::chunk { background-color: qlineargradient(x1:0, x2:1, stop:0 #00FF00, stop:0.8 #FFFF00, stop:1 #FF0000); border-radius: 2px; }")
        t.addWidget(QLabel(" VOL:")); t.addWidget(self.vu_meter)
        
        self.lbl_v = QLabel("Voice: None"); t.addWidget(self.lbl_v); t.addStretch()
        self.scroll = QScrollArea(); self.grid = gui_parts.PianoRollGrid(self); self.scroll.setWidget(self.grid); l.addWidget(self.scroll)
        
        self.pbar = QProgressBar(); self.pbar.setFixedHeight(0); self.pbar.setTextVisible(False); l.addWidget(self.pbar)
        self.pbar_anim = QPropertyAnimation(self.pbar, b"maximumHeight"); self.pbar_anim.setDuration(300)

    # ЛОГИКА ДЛЯ ДРОПА ФАЙЛОВ МЫШКОЙ
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            # Проверяем, что перетаскивают файл .snvpk, .snv или .ust
            for url in event.mimeData().urls():
                f_path = url.toLocalFile()
                if f_path.lower().endswith(('.snvpk', '.snv', '.ust')):
                    event.acceptProposedAction()
                    return

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            f_path = url.toLocalFile()
            
            # Если это пакет голоса SnVoice
            if f_path.lower().endswith('.snvpk'):
                v_dir = os.path.join(self.base_path, "voice")
                # Имя папки будет как имя файла (без .snvpk)
                b_name = os.path.splitext(os.path.basename(f_path))[0]
                target_folder = os.path.join(v_dir, b_name)
                
                os.makedirs(target_folder, exist_ok=True)
                
                try:
                    # Распаковываем снвпк-архив
                    with zipfile.ZipFile(f_path, 'r') as zip_ref:
                        zip_ref.extractall(target_folder)
                    
                    # Загружаем распакованный голос
                    self.load_v(target_folder)
                    QMessageBox.information(self, "Voice Pack", f"Successfully installed and loaded: {self.v_name}")
                except Exception as e:
                    QMessageBox.critical(self, "Voice Pack Error", f"Failed to install package:\n{str(e)}")
            
            # Если перетащили файл проекта (.snv или .ust)
            elif f_path.lower().endswith(('.snv', '.ust')):
                self.grid.notes = project.load_any_project(f_path, self.grid.row_h, self.grid.col_w, self.grid.head_h, self.grid.p_w)
                self.grid.waveforms.clear()
                self.grid.update()
                QMessageBox.information(self, "Project Loaded", f"Loaded project: {os.path.basename(f_path)}")

    def auto_scan(self):
        res_dir = os.path.join(self.base_path, "resamplers")
        voice_dir = os.path.join(self.base_path, "voice")
        if os.path.exists(res_dir):
            files = [os.path.join(res_dir, f) for f in os.listdir(res_dir) if f.lower().endswith('.exe')]
            if files: self.res_path = files[0]
        if os.path.exists(voice_dir):
            for folder in os.listdir(voice_dir):
                folder_path = os.path.join(voice_dir, folder)
                if os.path.isdir(folder_path):
                    if os.path.exists(os.path.join(folder_path, "package.json")):
                        self.load_v(folder_path)
                        break
            else:
                subdirs = [os.path.join(voice_dir, d) for d in os.listdir(voice_dir) if os.path.isdir(os.path.join(voice_dir, d))]
                if subdirs: self.load_v(subdirs[0])

    def change_snap(self, text):
        mapping = {"1/1":1, "1/2":2, "1/4":4, "1/8":8, "1/16":16, "1/32":32, "1/64":64}
        self.snap_value = mapping.get(text, 4)
        self.grid.update()

    def apply_phonemizer(self, mode):
        if self.grid.notes:
            phonemizer.convert_notes(self.grid.notes, mode)
            self.grid.update()

    def play(self):
        if os.path.exists(self.f_wav) and not self.is_playing:
            try:
                pygame.mixer.music.load(self.f_wav)
                pygame.mixer.music.play()
                self.is_playing = True
                self.start_perf = time.perf_counter()
                self.timer.start(30)
            except Exception as e:
                QMessageBox.critical(self, "Audio Error", f"Cannot play: {str(e)}")

    def pause(self):
        pygame.mixer.music.stop()
        self.is_playing = False
        self.timer.stop()
        self.vu_meter.setValue(0)
        self.grid.pb_x = -1
        self.grid.update()

    def handle_btn(self, n):
        if n in ["Select", "Pencil", "Eraser", "Pitch"]: self.grid.tool = n
        elif n == "PLAY": self.play()
        elif n == "PAUSE": self.pause()
        elif n == "RENDER": self.render_all()
        elif n == "EXPORT": self.export_wav()
        elif n == "SAVE":
            p, _ = QFileDialog.getSaveFileName(self, "Save Project", "", "SnVoice (*.snv)")
            if p: project.save_project(p, self.bpm_box.value(), self.grid.notes)
        elif n == "LOAD":
            p, _ = QFileDialog.getOpenFileName(self, "Load Project", "", "Supported (*.snv *.ust)")
            if p: 
                self.grid.notes = project.load_any_project(p, self.grid.row_h, self.grid.col_w, self.grid.head_h, self.grid.p_w)
                self.grid.waveforms.clear(); self.grid.update()
        elif n == "VOICE":
            p = QFileDialog.getExistingDirectory(self, "Select Voicebank")
            if p: self.load_v(p)
        elif n == "ENGINE":
            p, _ = QFileDialog.getOpenFileName(self, "Select Engine (Resampler)", "", "Resampler (*.exe)")
            if p: 
                self.res_path = p
                QMessageBox.information(self, "Engine", f"Engine set to: {os.path.basename(p)}")

    def export_wav(self):
        if not os.path.exists(self.f_wav): QMessageBox.warning(self, "Export", "Render first!"); return
        p, _ = QFileDialog.getSaveFileName(self, "Export WAV", "song.wav", "Audio (*.wav)")
        if p: shutil.copy(self.f_wav, p); QMessageBox.information(self, "Export", "Success!")

    def upd_pb(self):
        if not self.is_playing: return
        elapsed = time.perf_counter() - self.start_perf
        self.grid.pb_x = int(self.grid.p_w + elapsed * (self.bpm_box.value()/60) * self.grid.col_w)
        self.scroll.ensureVisible(self.grid.pb_x, self.scroll.verticalScrollBar().value(), 300, 0)
        if pygame.mixer.music.get_busy(): self.vu_meter.setValue(random.randint(40, 95))
        else: self.vu_meter.setValue(0); self.pause()
        self.grid.update()

    def load_v(self, p):
        self.v_db.clear()
        self.v_name = os.path.basename(p)
        pkg_path = os.path.join(p, "package.json")
        pref_engine = None
        if os.path.exists(pkg_path):
            try:
                with open(pkg_path, 'r', encoding='utf-8') as f:
                    pkg_data = json.load(f)
                    self.v_name = pkg_data.get('name', self.v_name)
                    pref_engine = pkg_data.get('engine_preferred')
            except: pass
            
        char_path = os.path.join(p, "char.txt")
        if self.v_name == os.path.basename(p) and os.path.exists(char_path):
            try:
                with open(char_path, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        if line.startswith("name="):
                            self.v_name = line.strip().split("=", 1)[1]
                            break
            except: pass

        oto_path = os.path.join(p, "oto.ini")
        if os.path.exists(oto_path):
            for enc in ['shift-jis', 'utf-8']:
                try:
                    with open(oto_path, 'r', encoding=enc, errors='ignore') as f:
                        for l in f:
                            if "=" in l:
                                parts = l.strip().split('=', 1)
                                fn = parts[1].split(',')[0]
                                ps = parts[1].split(',')
                                name = parts[0] if parts[0] else fn.replace(".wav","")
                                self.v_db[name] = {'p': os.path.join(p, fn), 'o': float(ps[1]) if len(ps) > 1 and ps[1] else 0.0}
                    break
                except: continue

        self.lbl_v.setText(f"Voice: {self.v_name}")
        if pref_engine:
            local_engine = os.path.join(self.base_path, "resamplers", pref_engine)
            if os.path.exists(local_engine): self.res_path = local_engine

    def render_all(self):
        if not self.v_db or not self.grid.notes: 
            QMessageBox.warning(self, "Render", "Set Engine, Voice and add Notes first!"); return
        pygame.mixer.music.unload()
        
        tmp = os.path.join(self.base_path, "temp")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        
        notes = sorted(self.grid.notes, key=lambda x: x['rect'].x())
        bpm = self.bpm_box.value()
        
        def render_single_note(args):
            index, n, v_info, out_f, pitch_str, dur_ms = args
            if core.render_note(self.res_path, v_info['p'], out_f, pitch_str, v_info['o'], dur_ms):
                return index, out_f
            return index, None

        tasks = []
        for i, n in enumerate(notes):
            lyr = n['lyric'].strip()
            base_w = max(1, self.grid.base_col_w)
            dur = (n['rect'].width() / base_w) * (60 / bpm) * 1000
            
            v = self.v_db.get(lyr)
            if not v and " " in lyr: v = self.v_db.get(lyr.split()[-1])
            
            if lyr.upper() == "R":
                tasks.append((i, n, "REST", None, None, dur))
            elif v:
                note_num = 127 - (n['rect'].y()) // self.grid.row_h
                pitch = f"{['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'][note_num%12]}{note_num//12-1}"
                out_f = os.path.join(tmp, f"{i}.wav")
                tasks.append((i, n, v, out_f, pitch, dur))

        cores = os.cpu_count() or 2
        half_cores = max(1, cores // 2)
        
        render_results = {}
        pool_args = [t for t in tasks if t[2] != "REST"]
        
        progress_dialog = QProgressDialog("Rendering notes...", "Cancel", 0, len(pool_args) if pool_args else 1, self)
        progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        progress_dialog.setValue(0)
        
        if pool_args:
            with ThreadPoolExecutor(max_workers=half_cores) as executor:
                futures = [executor.submit(render_single_note, t) for t in pool_args]
                
                for idx, future in enumerate(futures):
                    if progress_dialog.wasCanceled():
                        return
                    res_idx, out_path = future.result()
                    if out_path:
                        render_results[res_idx] = out_path
                    progress_dialog.setValue(idx + 1)
                    QApplication.processEvents()
                    
        progress_dialog.close()

        final = array.array('h')
        for t in tasks:
            idx, _, v_type, out_f, _, dur = t
            if v_type == "REST":
                final.extend(array.array('h', [0] * int((dur / 1000) * 44100)))
            elif idx in render_results:
                try:
                    with wave.open(render_results[idx], 'rb') as w: 
                        data = array.array('h', w.readframes(w.getnframes()))
                        final.extend(data)
                except: pass
                    
        if final:
            try:
                with wave.open(self.f_wav, 'wb') as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(44100)
                    w.writeframes(final.tobytes())
                QMessageBox.information(self, "Render", f"Rendered using {half_cores} threads! Click PLAY to listen.")
            except Exception as e:
                QMessageBox.critical(self, "Render Error", f"Failed to save audio: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    ex = SnVoiceApp()
    ex.show()
    sys.exit(app.exec())
