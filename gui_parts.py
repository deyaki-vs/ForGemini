import time
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPixmap, QIcon, QPainterPath
from PyQt6.QtCore import Qt, QRect, QPoint, QSize, QTimer
import actions

def create_custom_icon(name, size=22): # Размер вектора по умолчанию уменьшен до 22
    pixmap = QPixmap(size, size); pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor(255, 140, 0)
    p.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)) # Чуть тоньше линия для маленьких иконок
    
    # Масштабированные координаты под размер 22x22
    if name == "Select": p.drawPolyline([QPoint(6,6), QPoint(16,16), QPoint(11,16), QPoint(16,16), QPoint(16,11)])
    elif name == "Pencil": p.drawRect(7, 7, 7, 7); p.drawLine(7, 14, 5, 16)
    elif name == "Eraser": p.setBrush(color); p.drawRect(5, 8, 12, 6)
    elif name == "Pitch": p.drawPolyline([QPoint(4, 14), QPoint(9, 6), QPoint(13, 15), QPoint(18, 7)])
    elif name == "PLAY": p.setBrush(color); p.drawPolygon([QPoint(7, 5), QPoint(17, 11), QPoint(7, 17)])
    elif name == "PAUSE": p.setBrush(color); p.drawRect(7, 5, 3, 12); p.drawRect(13, 5, 3, 12)
    elif name == "RENDER": p.drawRect(6, 6, 10, 10); p.drawLine(11, 8, 11, 14); p.drawLine(8, 11, 14, 11)
    p.end(); return QIcon(pixmap)

def get_main_style():
    # ИСПРАВЛЕНО: Уменьшены шрифты (11px) и отступы (padding) для компактности кнопок
    return """
        QMainWindow, QWidget { background: #0a0a0a; color: #ff7800; font-family: 'Segoe UI'; font-size: 11px; }
        QPushButton { background: #151515; border: 1px solid #333; border-radius: 4px; color: #ff7800; font-weight: bold; padding: 3px 6px; min-width: 32px;}
        QPushButton:hover { background: #252525; border: 1px solid #ffcc00; color: #ffcc00; }
        QComboBox { background: #151515; border: 1px solid #333; color: #ff7800; padding: 1px 3px; border-radius: 3px; }
        QListWidget { background: #0f0f0f; border: 1px solid #222; outline: none; }
        QListWidget::item:selected { background: #ff7800; color: #000; }
        QSpinBox { background: #151515; border: 1px solid #333; color: #ff7800; padding: 1px 3px; border-radius: 3px; }
        QProgressBar { border: 1px solid #222; border-radius: 2px; text-align: center; background: #050505; }
        QProgressBar::chunk { background-color: #ff7800; }
        QLabel { font-weight: 500; }
    """

class PianoRollGrid(QWidget):
    def __init__(self, parent):
        super().__init__()
        self.parent_app = parent
        self.base_row_h, self.base_col_w = 22, 44
        self.zoom_x, self.zoom_y = 1.0, 1.0
        self.p_w, self.head_h = 80, 0 
        self.update_dims()
        self.notes, self.selected_notes = [], []
        self.tool, self.pb_x = "Pencil", -1
        self.waveforms, self.hover_fade = {}, {}
        self.hover_note = None
        
        self.start_pos = None
        self.dr_obj = None
        self.rs_obj = None
        self.sel_rect = QRect()
        
        self.setMouseTracking(True)
        self.anim_timer = QTimer(self); self.anim_timer.timeout.connect(self.update); self.anim_timer.start(16)

    def update_dims(self):
        self.row_h = max(4, int(self.base_row_h * self.zoom_y))
        self.col_w = max(4, int(self.base_col_w * self.zoom_x))
        self.setMinimumSize(48000, 128 * self.row_h + self.head_h)

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(15, 15, 15))
        scroll = self.parent_app.scroll
        s_x, s_y = scroll.horizontalScrollBar().value(), scroll.verticalScrollBar().value()
        v_w, v_h = scroll.width(), scroll.height()

        names = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
        for i in range(128):
            y = i * self.row_h + self.head_h
            if y < s_y - 50 or y > s_y + v_h + 50: continue
            is_black = '#' in names[(127-i)%12]
            p.fillRect(0, y, self.p_w, self.row_h, QColor(25, 25, 25) if is_black else QColor(40, 40, 40))
            p.setPen(QPen(QColor(0,0,0), 1)); p.drawLine(0, y + self.row_h, self.p_w, y + self.row_h)
            if names[(127-i)%12] == 'C':
                p.setPen(QColor(200, 120, 50)); p.setFont(QFont("Arial", 8, QFont.Weight.Bold))
                p.drawText(10, y + self.row_h - 5, f"C{(127-i)//12-1}")

        p.setClipRect(self.p_w, 0, self.width() - self.p_w, self.height())
        
        snap_val = max(1, self.parent_app.snap_value)
        snap_step = max(1, int((4 / snap_val) * self.col_w))
        
        p.setPen(QPen(QColor(255, 140, 0, 15), 1))
        for x in range(int(self.p_w), int(s_x + v_w + 100), snap_step): 
            p.drawLine(x, 0, x, self.height())
        
        p.setPen(QPen(QColor(255, 140, 0, 40), 1))
        for x in range(self.p_w, s_x + v_w + 100, self.col_w * 4): 
            p.drawLine(x, 0, x, self.height())

        for n in self.notes:
            r = n['rect']
            if r.right() < s_x or r.left() > s_x + v_w: continue
            n_id = id(n); is_hov = (n == self.hover_note)
            self.hover_fade[n_id] = min(1.0, self.hover_fade.get(n_id, 0) + 0.1) if is_hov else max(0.0, self.hover_fade.get(n_id, 0) - 0.05)
            h_f = self.hover_fade[n_id]
            bc = QColor(255, 180, 50) if n in self.selected_notes else QColor(255, 100, 0)
            hc = QColor(255, 210, 0)
            final_c = QColor(int(bc.red()+(hc.red()-bc.red())*h_f), int(bc.green()+(hc.green()-bc.green())*h_f), int(bc.blue()+(hc.blue()-bc.blue())*h_f))
            p.setBrush(final_c); p.setPen(QPen(QColor(255,255,255,150) if h_f > 0.1 else Qt.GlobalColor.black, 1.2))
            p.drawRoundedRect(r, 3, 3)
            
            if n.get('pitch'):
                p.setPen(QPen(QColor(255, 255, 255, 180), 1.5)); path = QPainterPath()
                for i, pt in enumerate(n['pitch']):
                    px = r.x() + pt[0]*r.width()
                    py = r.center().y() - pt[1]*(self.row_h/2)
                    if i == 0: path.moveTo(px, py)
                    else: path.lineTo(px, py)
                p.drawPath(path)
                
            if n_id in self.waveforms:
                pts = self.waveforms[n_id]; p.setPen(QPen(QColor(0,0,0,140), 1))
                w_s = max(1, r.width())
                step = max(1, len(pts) // w_s)
                mid_y = r.center().y()
                for xi in range(0, len(pts), step):
                    xp = r.x() + (xi // step)
                    if xp < r.right(): p.drawLine(xp, int(mid_y - pts[xi]*(self.row_h/2.3)), xp, int(mid_y + pts[xi]*(self.row_h/2.3)))
            p.setPen(QColor(0,0,0) if h_f > 0.5 else QColor(30,15,0)); p.drawText(r, Qt.AlignmentFlag.AlignCenter, n['lyric'])
        
        p.setClipping(False)
        if not self.sel_rect.isNull():
            p.setBrush(QColor(255, 140, 0, 30)); p.setPen(QPen(QColor(255, 140, 0), 1)); p.drawRect(self.sel_rect)

    def mouseMoveEvent(self, e):
        self.hover_note = next((n for n in self.notes if n['rect'].contains(e.position().toPoint())), None)
        actions.handle_move(self, e)
        
    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = 1.1 if e.angleDelta().y() > 0 else 0.9
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier: self.zoom_y = max(0.4, min(4.0, self.zoom_y * delta))
            else: self.zoom_x = max(0.2, min(5.0, self.zoom_x * delta))
            self.update_dims(); self.update()
        else: super().wheelEvent(e)
        
    def mousePressEvent(self, e): actions.handle_press(self, e)
    def mouseReleaseEvent(self, e): 
        self.rs_obj = None; self.dr_obj = None; self.sel_rect = QRect(); self.update()
