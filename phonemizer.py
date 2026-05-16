def get_vowel(lyric):
    vowels = {
        'a': ['a','ka','sa','ta','na','ha','ma','ya','ra','wa','ga','za','da','ba','pa','あ','か','さ','た','な','は','ま','や','ら','わ','が','ざ','だ','ば','ぱ'],
        'i': ['i','ki','si','chi','ni','hi','mi','ri','gi','ji','bi','pi','い','き','し','ち','に','ひ','み','ри','ぎ','じ','び','ぴ'],
        'u': ['u','ku','su','tsu','nu','fu','mu','yu','ru','gu','zu','bu','pu','う','く','す','つ','ぬ','ふ','む','ゆ','る','ぐ','ず','ぶ','ぷ'],
        'e': ['e','ke','se','te','ne','he','me','re','ge','ze','de','be','pe','え','け','се','て','ね','へ','め','れ','げ','ぜ','де','бе','ぺ'],
        'o': ['o','ko','so','to','no','ho','mo','yo','ro','wo','go','zo','до','bo','po','お','こ','そ','と','の','ほ','も','よ','ろ','を','ご','ぞ','ど','ぼ','ぽ'],
        'n': ['n', 'ん']
    }
    for v, lyrics in vowels.items():
        if lyric in lyrics or lyric.split()[-1] in lyrics: return v
    return 'n'

def convert_notes(notes, target_mode):
    """
    target_mode: 'CV', 'VCV', 'CVVC'
    """
    # Сортируем ноты по времени для правильного определения предыдущей гласной
    sorted_notes = sorted(notes, key=lambda x: x['rect'].x())
    prev_v = "-"

    for n in sorted_notes:
        raw = n['lyric'].strip().lower()
        if raw == "r":
            prev_v = "-"
            continue
        
        # Очищаем лирику от старых префиксов (убираем "a ", "- " и т.д.)
        base_lyric = raw.split()[-1] 
        
        if target_mode == "VCV":
            n['lyric'] = f"{prev_v} {base_lyric}"
        elif target_mode == "CVVC":
            # Упрощенная логика CVVC: [гласная] [согласная]
            n['lyric'] = f"{prev_v} {base_lyric}" 
        else: # CV
            n['lyric'] = base_lyric
            
        prev_v = get_vowel(base_lyric)
