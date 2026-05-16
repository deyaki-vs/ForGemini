from PyQt6.QtCore import Qt, QRect, QPoint, QSize
from PyQt6.QtWidgets import QInputDialog

def handle_press(grid, event):
    pos = event.position().toPoint()
    grid.start_pos = pos
    
    # Защита от деления на ноль, если snap_value равен 0
    snap_val = max(1, grid.parent_app.snap_value)
    snap_x = max(1, int((4 / snap_val) * grid.col_w))
    
    if grid.tool == "Select":
        clicked = next((n for n in grid.notes if n['rect'].contains(pos)), None)
        if clicked:
            if clicked not in grid.selected_notes:
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    grid.selected_notes.append(clicked)
                else:
                    grid.selected_notes = [clicked]
            grid.dr_obj = clicked
        else:
            grid.selected_notes = []
            grid.sel_rect = QRect(pos, QSize())
            grid.dr_obj = None
            
    elif grid.tool == "Pitch":
        clicked = next((n for n in grid.notes if n['rect'].contains(pos)), None)
        if clicked:
            if 'pitch' not in clicked or not isinstance(clicked['pitch'], list): 
                clicked['pitch'] = []
            rel_x = (pos.x() - clicked['rect'].x()) / max(1, clicked['rect'].width())
            rel_y = (clicked['rect'].center().y() - pos.y()) / max(1, (grid.row_h / 2))
            clicked['pitch'].append([rel_x, rel_y])
            clicked['pitch'].sort(key=lambda pt: pt[0]) # Сортируем строго по координате X
            
    elif grid.tool == "Pencil":
        for n in grid.notes:
            if QRect(n['rect'].right() - 15, n['rect'].top(), 20, grid.row_h).contains(pos):
                grid.rs_obj = n
                return
            if n['rect'].contains(pos):
                t, ok = QInputDialog.getText(grid, 'Lyric', 'Lyric:', text=n['lyric'])
                if ok: 
                    n['lyric'] = t.strip()
                    grid.update()
                return
        if pos.x() > grid.p_w:
            gx = ((pos.x() - grid.p_w) // snap_x) * snap_x + grid.p_w
            gy = ((pos.y() - grid.head_h) // grid.row_h) * grid.row_h + grid.head_h
            # ИСПРАВЛЕНО: Полностью закрытая структура словаря и скобок
            grid.notes.append({
                'rect': QRect(int(gx), int(gy), snap_x * 2, grid.row_h), 
                'lyric': 'あ', 
                'pitch': []
            })
            
    elif grid.tool == "Eraser":
        grid.notes = [n for n in grid.notes if not n['rect'].contains(pos)]
        if grid.hover_note and grid.hover_note['rect'].contains(pos):
            grid.hover_note = None
            
    grid.update()

def handle_move(grid, event):
    pos = event.position().toPoint()
    if not hasattr(grid, 'start_pos') or grid.start_pos is None:
        return
        
    snap_val = max(1, grid.parent_app.snap_value)
    snap_x = max(1, int((4 / snap_val) * grid.col_w))
    
    if grid.tool == "Select" and getattr(grid, 'dr_obj', None):
        dx = ((pos.x() - grid.start_pos.x()) // snap_x) * snap_x
        dy = ((pos.y() - grid.start_pos.y()) // grid.row_h) * grid.row_h
        if dx or dy:
            for n in grid.selected_notes:
                new_r = n['rect'].translated(dx, dy)
                if new_r.left() >= grid.p_w: 
                    n['rect'] = new_r
            grid.start_pos += QPoint(dx, dy)
            
    elif grid.tool == "Select" and hasattr(grid, 'sel_rect') and not grid.sel_rect.isNull():
        grid.sel_rect = QRect(grid.start_pos, pos).normalized()
        grid.selected_notes = [n for n in grid.notes if grid.sel_rect.intersects(n['rect'])]
        
    elif getattr(grid, 'rs_obj', None):
        new_w = ((pos.x() - grid.rs_obj['rect'].x() + (snap_x // 2)) // snap_x) * snap_x
        grid.rs_obj['rect'].setWidth(max(snap_x, new_w))
        
    grid.update()
