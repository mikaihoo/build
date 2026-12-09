import streamlit as st
import requests
from bs4 import BeautifulSoup
from janome.tokenizer import Tokenizer
import re
import html

# alkana（英単語→カタカナ辞書）があれば利用する
try:
    import alkana
    HAS_ALKANA = True
except ImportError:
    HAS_ALKANA = False

# ページの基本設定
st.set_page_config(page_title="日本語 韻（ライム）抽出ツール", page_icon="🎤", layout="wide")

# カラーパレット（同じブロック内の韻グループごとに色分け）
UNDERLINE_COLORS = [
    "#ffeb3b",  # 黄色
    "#4dd0e1",  # 水色
    "#ff8a80",  # ピンク（赤系）
    "#aed581",  # 黄緑
    "#ce93d8",  # 紫
    "#ffb74d",  # オレンジ
]

# カスタムCSS
st.markdown("""
<style>
.context-box {
    background-color: #f8f9fa;
    border-left: 5px solid #ff4b4b;
    padding: 14px 18px;
    margin-bottom: 18px;
    border-radius: 0 8px 8px 0;
    line-height: 2.1;
}
.target-line {
    background-color: #ffffff;
    color: #111111 !important;
    padding: 10px 14px;
    border-radius: 6px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.12);
    margin: 6px 0;
    font-size: 1.15rem;
    font-weight: 600;
    letter-spacing: 0.03em;
}
.dim-line {
    color: #495057;
    font-size: 0.95rem;
    padding-left: 6px;
}
.rhyme-tag {
    display: inline-block;
    font-size: 0.92rem;
    padding: 5px 12px;
    margin-right: 8px;
    margin-top: 6px;
    border-radius: 14px;
    color: #111111;
    font-weight: bold;
    box-shadow: 0 1px 2px rgba(0,0,0,0.12);
}
.rhyme-sub-ul {
    border-bottom: 3px solid #111111;
    padding-bottom: 1px;
    background-color: rgba(255, 255, 255, 0.45);
    border-radius: 2px;
}
</style>
""", unsafe_allow_html=True)

# 英単語をカタカナに変換する関数
COMMON_ALPHA_MAP = {
    'NO': 'ノー', 'YES': 'イエス', 'OK': 'オーケー', 'YOU': 'ユー', 'I': 'アイ',
    'WE': 'ウィー', 'MY': 'マイ', 'ME': 'ミー', 'LOVE': 'ラブ', 'LIFE': 'ライフ',
    'TIME': 'タイム', 'NIGHT': 'ナイト', 'DAY': 'デイ', 'DAYS': 'デイズ',
    'WORLD': 'ワールド', 'DREAM': 'ドリーム', 'HEART': 'ハート', 'SOUL': 'ソウル',
    'MIND': 'マインド', 'STYLE': 'スタイル', 'FLOW': 'フロウ', 'RHYME': 'ライム',
    'BEAT': 'ビート', 'MIC': 'マイク', 'MUSIC': 'ミュージック', 'SONG': 'ソング',
    'STAR': 'スター', 'SKY': 'スカイ', 'HIGH': 'ハイ', 'LOW': 'ロウ',
    'NEW': 'ニュー', 'OLD': 'オールド', 'REAL': 'リアル', 'FAKE': 'フェイク',
    'FREE': 'フリー', 'PEACE': 'ピース', 'PAIN': 'ペイン', 'GAME': 'ゲーム',
    'NAME': 'ネーム', 'SAME': 'セイム', 'WAY': 'ウェイ', 'SAY': 'セイ',
    'STAY': 'ステイ', 'PLAY': 'プレイ', 'AWAY': 'アウェイ', 'TODAY': 'トゥデイ',
    'PRIDE': 'プライド', 'RIDE': 'ライド', 'SIDE': 'サイド', 'INSIDE': 'インサイド',
    'OUTSIDE': 'アウトサイド', 'FIRE': 'ファイア', 'DESIRE': 'デザイア',
    'HIGHER': 'ハイヤー', 'POWER': 'パワー', 'FLOWER': 'フラワー', 'TOWER': 'タワー',
    'NEVER': 'ネバー', 'EVER': 'エバー', 'FOREVER': 'フォーエバー',
    'TOGETHER': 'トゥゲザー', 'ANOTHER': 'アナザー', 'BROTHER': 'ブラザー',
    'MOTHER': 'マザー', 'FATHER': 'ファザー', 'OVER': 'オーバー',
    'UNDER': 'アンダー', 'WONDER': 'ワンダー', 'THUNDER': 'サンダー',
    'CHANGE': 'チェンジ', 'STAGE': 'ステージ', 'PAGE': 'ページ', 'AGE': 'エイジ',
    'FACE': 'フェイス', 'PLACE': 'プレイス', 'SPACE': 'スペース', 'RACE': 'レース',
    'ONE': 'ワン', 'TWO': 'ツー', 'THREE': 'スリー', 'ALL': 'オール',
    'FALL': 'フォール', 'CALL': 'コール', 'WALL': 'ウォール', 'BALL': 'ボール',
    'GO': 'ゴー', 'SO': 'ソー', 'KNOW': 'ノウ', 'SHOW': 'ショウ', 'GROW': 'グロウ',
    'DOWN': 'ダウン', 'TOWN': 'タウン', 'CROWN': 'クラウン', 'SOUND': 'サウンド',
    'ROUND': 'ラウンド', 'GROUND': 'グラウンド', 'AROUND': 'アラウンド',
    'LIGHT': 'ライト', 'FIGHT': 'ファイト', 'RIGHT': 'ライト', 'SIGHT': 'サイト',
    'TIGHT': 'タイト', 'BRIGHT': 'ブライト', 'TONIGHT': 'トゥナイト',
    'BLACK': 'ブラック', 'WHITE': 'ホワイト', 'BLUE': 'ブルー', 'RED': 'レッド',
    'GOLD': 'ゴールド', 'COLD': 'コールド', 'HOLD': 'ホールド',
    'STORY': 'ストーリー', 'GLORY': 'グローリー', 'MEMORY': 'メモリー',
    'FUTURE': 'フューチャー', 'NATURE': 'ネイチャー', 'CULTURE': 'カルチャー',
    'SYSTEM': 'システム', 'PROBLEM': 'プロブレム', 'FREEDOM': 'フリーダム',
    'KINGDOM': 'キングダム', 'RANDOM': 'ランダム', 'CHANCE': 'チャンス',
    'DANCE': 'ダンス', 'ROMANCE': 'ロマンス', 'BALANCE': 'バランス',
    'FIRST': 'ファースト', 'TAKE': 'テイク', 'MAKE': 'メイク', 'BREAK': 'ブレイク',
    'WAKE': 'ウェイク', 'SHAKE': 'シェイク', 'FAKE': 'フェイク', 'CAKE': 'ケイク',
    'STOP': 'ストップ', 'TOP': 'トップ', 'DROP': 'ドロップ', 'HIPHOP': 'ヒップホップ',
    'RAP': 'ラップ', 'TRAP': 'トラップ', 'STEP': 'ステップ', 'KEEP': 'キープ',
    'DEEP': 'ディープ', 'SLEEP': 'スリープ', 'FEEL': 'フィール', 'DEAL': 'ディール',
    'MAN': 'マン', 'MEN': 'メン', 'END': 'エンド', 'FRIEND': 'フレンド',
    'HAND': 'ハンド', 'LAND': 'ランド', 'BAND': 'バンド', 'STAND': 'スタンド',
    'HARD': 'ハード', 'CARD': 'カード', 'GUARD': 'ガード', 'WORD': 'ワード',
    'BACK': 'バック', 'TRACK': 'トラック', 'ATTACK': 'アタック',
    'CHECK': 'チェック', 'NECK': 'ネック', 'TECH': 'テック',
    'ROCK': 'ロック', 'SHOCK': 'ショック', 'CLOCK': 'クロック', 'BLOCK': 'ブロック',
    'LUCK': 'ラック', 'FUCK': 'ファック', 'SUCK': 'サック', 'TRUCK': 'トラック',
}

def english_to_katakana(word):
    clean = re.sub(r'[^a-zA-Z]', '', word)
    if not clean:
        return word
    upper = clean.upper()
    if upper in COMMON_ALPHA_MAP:
        return COMMON_ALPHA_MAP[upper]
    if HAS_ALKANA:
        res = alkana.get_kana(clean.lower())
        if res:
            return res
    # アルファベット1文字ずつの簡易フォールバック（DJ, MC, SNS等）
    letter_map = {
        'A':'エー', 'B':'ビー', 'C':'シー', 'D':'ディー', 'E':'イー', 'F':'エフ', 'G':'ジー',
        'H':'エイチ', 'I':'アイ', 'J':'ジェイ', 'K':'ケイ', 'L':'エル', 'M':'エム', 'N':'エヌ',
        'O':'オー', 'P':'ピー', 'Q':'キュー', 'R':'アール', 'S':'エス', 'T':'ティー', 'U':'ユー',
        'V':'ブイ', 'W':'ダブリュー', 'X':'エックス', 'Y':'ワイ', 'Z':'ゼット'
    }
    if len(upper) <= 4 and upper.isupper():
        return "".join(letter_map.get(ch, ch) for ch in upper)
    return word

# カタカナをひらがなに変換する関数
def katakana_to_hiragana(text):
    return "".join(
        chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c
        for c in text
    )

# カタカナ文字列の各文字がどの母音に対応するか（文字インデックスとのマッピング付き）
def kana_char_vowel_list(kana_text):
    vowel_map = {
        'ア':'ア', 'カ':'ア', 'サ':'ア', 'タ':'ア', 'ナ':'ア', 'ハ':'ア', 'マ':'ア', 'ヤ':'ア', 'ラ':'ア', 'ワ':'ア',
        'ガ':'ア', 'ザ':'ア', 'ダ':'ア', 'バ':'ア', 'パ':'ア', 'ァ':'ア', 'ャ':'ア',
        'イ':'イ', 'キ':'イ', 'シ':'イ', 'チ':'イ', 'ニ':'イ', 'ヒ':'イ', 'ミ':'イ', 'リ':'イ', 'ヰ':'イ',
        'ギ':'イ', 'ジ':'イ', 'ヂ':'イ', 'ビ':'イ', 'ピ':'イ', 'ィ':'イ',
        'ウ':'ウ', 'ク':'ウ', 'ス':'ウ', 'ツ':'ウ', 'ヌ':'ウ', 'フ':'ウ', 'ム':'ウ', 'ユ':'ウ', 'ル':'ウ',
        'グ':'ウ', 'ズ':'ウ', 'ヅ':'ウ', 'ブ':'ウ', 'プ':'ウ', 'ゥ':'ウ', 'ュ':'ウ', 'ヴ':'ウ',
        'エ':'エ', 'ケ':'エ', 'セ':'エ', 'テ':'エ', 'ネ':'エ', 'ヘ':'エ', 'メ':'エ', 'レ':'エ', 'ヱ':'エ',
        'ゲ':'エ', 'ゼ':'エ', 'デ':'エ', 'ベ':'エ', 'ペ':'エ', 'ェ':'エ',
        'オ':'オ', 'コ':'オ', 'ソ':'オ', 'ト':'オ', 'ノ':'オ', 'ホ':'オ', 'モ':'オ', 'ヨ':'オ', 'ロ':'オ', 'ヲ':'オ',
        'ゴ':'オ', 'ゾ':'オ', 'ド':'オ', 'ボ':'オ', 'ポ':'オ', 'ォ':'オ', 'ョ':'オ',
        'ン':'ン', 'ッ':'ッ', 'ー':'ー'
    }
    result = []
    for idx, c in enumerate(kana_text):
        # 拗音（キャ、シュ、チョなど）の直前の「キ・シ・チ…」は母音を持たず拗音に吸収される
        if idx + 1 < len(kana_text) and kana_text[idx + 1] in 'ャュョァィゥェォ' and c in 'キシチニヒミリギジヂビピフヴテデ':
            result.append((idx, ''))
        elif c == 'ー':
            prev_v = ''
            for _, pv in reversed(result):
                if pv in 'アイウエオ':
                    prev_v = pv
                    break
            result.append((idx, prev_v))
        else:
            result.append((idx, vowel_map.get(c, '')))
    return result

# 1. カタカナ・英単語を母音に変換する関数（柔軟オプション付き）
def kana_to_vowels(text, compress_long=True, ignore_n_tsu=False):
    if re.search(r'[a-zA-Z]', text):
        text = re.sub(r'[a-zA-Z]+', lambda m: english_to_katakana(m.group(0)), text)

    char_vowels = kana_char_vowel_list(text)
    vowels = ''.join(v for _, v in char_vowels)
    
    if ignore_n_tsu:
        vowels = vowels.replace('ン', '').replace('ッ', '')
    if compress_long:
        vowels = re.sub(r'([アイウエオ])\1+', r'\1', vowels)
        
    return vowels

# 2. Webサイトから「小節（フレーズ）」単位でテキストを取得する関数
def fetch_site_bars(url):
    headers = {'User-Agent': 'Mozilla/5.0'}
    res = requests.get(url, headers=headers, timeout=10)
    res.encoding = res.apparent_encoding
    soup = BeautifulSoup(res.text, 'html.parser')
    
    raw_texts = []
    for tag in soup(['script', 'style', 'noscript']):
        tag.decompose()
    body_text = soup.get_text(separator='\n')
    raw_texts.extend([line.strip() for line in body_text.splitlines() if line.strip()])
    
    bars = []
    for text in raw_texts:
        split_phrases = re.split(r'(?<=[。！？!?])', text)
        for p in split_phrases:
            p_clean = p.strip()
            if p_clean:
                bars.append(p_clean)
    return bars

@st.cache_resource
def get_tokenizer():
    return Tokenizer()

# 3. 形態素を「文節（複合名詞の長さ制限付き）」にまとめる関数
def split_into_bunsetsu(bar, tokenizer, max_compound_nouns=2):
    tokens = list(tokenizer.tokenize(bar))
    bunsetsu_list = []
    current_surface = ""
    current_reading = ""
    prev_pos = ""
    noun_chain_count = 0
    
    independent_pos = {"名詞", "動詞", "形容詞", "副詞", "連体詞", "接続詞", "感動詞"}
    
    for token in tokens:
        pos_parts = token.part_of_speech.split(',')
        pos = pos_parts[0]
        pos_sub = pos_parts[1]
        surface = token.surface
        
        if token.reading != '*':
            reading = token.reading
        elif re.search(r'[a-zA-Z]', surface):
            reading = re.sub(r'[a-zA-Z]+', lambda m: english_to_katakana(m.group(0)), surface)
        else:
            reading = surface

        # 記号・空白は区切りとして扱う
        if pos == "記号" or surface.strip() == "":
            if current_surface:
                bunsetsu_list.append((current_surface, current_reading))
                current_surface, current_reading, prev_pos, noun_chain_count = "", "", "", 0
            continue

        is_dependent = (pos in {"助詞", "助動詞"}) or (pos_sub in {"非自立", "接尾"})
        # 複合名詞は max_compound_nouns（デフォルト2語）まで結合し、3語以上連続したら境界で区切る
        is_compound_noun = (pos == "名詞" and prev_pos == "名詞" and noun_chain_count < max_compound_nouns)
        
        if not is_dependent and not is_compound_noun and pos in independent_pos and current_surface != "":
            bunsetsu_list.append((current_surface, current_reading))
            current_surface = surface
            current_reading = reading
            noun_chain_count = 1 if pos == "名詞" else 0
        else:
            current_surface += surface
            current_reading += reading
            if pos == "名詞" and not is_dependent:
                noun_chain_count += 1
            elif not is_dependent:
                noun_chain_count = 0
                
        prev_pos = pos
            
    if current_surface:
        bunsetsu_list.append((current_surface, current_reading))
        
    return bunsetsu_list

# 読み仮名文字列の中で「一致した母音（target_vowels）」に該当する文字範囲を特定して下線HTMLを返す
def highlight_matched_reading(display_text, reading_kana, target_vowels, match_mode, compress_long, ignore_n_tsu):
    char_vowels = kana_char_vowel_list(reading_kana)
    
    # 各カナ文字インデックスから正規化後母音への対応を構築
    norm_chars = []  # [(kana_idx, vowel_char, is_dup), ...]
    for k_idx, v in char_vowels:
        if not v:
            continue
        if ignore_n_tsu and v in ('ン', 'ッ'):
            continue
        if compress_long and norm_chars and norm_chars[-1][1] == v and v in 'アイウエオ':
            norm_chars.append((k_idx, v, True))
        else:
            norm_chars.append((k_idx, v, False))
            
    # 圧縮後の母音列と、各位置に対応するカナ文字インデックス集合を作る
    compressed_seq = []  # [(vowel_char, [k_idx1, k_idx2, ...]), ...]
    for k_idx, v, is_dup in norm_chars:
        if is_dup and compressed_seq:
            compressed_seq[-1][1].append(k_idx)
        else:
            compressed_seq.append((v, [k_idx]))
            
    full_norm_str = "".join(v for v, _ in compressed_seq)
    t_len = len(target_vowels)
    
    matched_k_indices = set()
    if t_len > 0 and full_norm_str:
        start_pos = -1
        if match_mode == "end" and full_norm_str.endswith(target_vowels):
            start_pos = len(compressed_seq) - t_len
        elif match_mode == "prefix" and full_norm_str.startswith(target_vowels):
            start_pos = 0
        else:
            idx_found = full_norm_str.find(target_vowels)
            if idx_found != -1:
                start_pos = idx_found
                
        if start_pos != -1:
            for pos in range(start_pos, min(start_pos + t_len, len(compressed_seq))):
                for k_i in compressed_seq[pos][1]:
                    matched_k_indices.add(k_i)
                    # 拗音の直前の子音文字（例：「キャ」の「キ」）も一緒に下線に含める
                    if k_i > 0 and reading_kana[k_i] in 'ャュョァィゥェォ':
                        matched_k_indices.add(k_i - 1)
                        
    # display_text（ひらがな変換後、またはカタカナ表記）に下線タグを適用
    if not matched_k_indices or len(display_text) != len(reading_kana):
        return html.escape(display_text)
        
    out = []
    in_ul = False
    buf = ""
    for i, ch in enumerate(display_text):
        need_ul = (i in matched_k_indices)
        if need_ul != in_ul:
            if buf:
                esc = html.escape(buf)
                out.append(f'<span class="rhyme-sub-ul">{esc}</span>' if in_ul else esc)
            buf = ch
            in_ul = need_ul
        else:
            buf += ch
    if buf:
        esc = html.escape(buf)
        out.append(f'<span class="rhyme-sub-ul">{esc}</span>' if in_ul else esc)
    return "".join(out)

# 表記と読みを整形するヘルパー（踏んでいる部分にアンダーライン付与）
def format_word_with_reading_html(surface, reading_kana, target_vowels, match_mode, compress_long, ignore_n_tsu):
    hira_reading = katakana_to_hiragana(reading_kana)
    # 表記そのものがひらがな・カタカナだけの場合（例：プライド）は表記自体に下線を引く
    if katakana_to_hiragana(surface) == hira_reading:
        return highlight_matched_reading(surface, reading_kana, target_vowels, match_mode, compress_long, ignore_n_tsu)
        
    # 漢字や英字を含む場合（例：お前達こそ（おまえたちこそ））はカッコ内の読みに下線を引く
    highlighted_read = highlight_matched_reading(hira_reading, reading_kana, target_vowels, match_mode, compress_long, ignore_n_tsu)
    return f"{html.escape(surface)}（{highlighted_read}）"

# 4. 複数行（または1行）内の文節から韻を抽出する関数
def analyze_lines_rhymes(target_lines, tokenizer, min_vowel_len, compress_long, ignore_n_tsu, end_rhyme_only, max_compound_nouns):
    all_bunsetsu = []
    for line in target_lines:
        b_list = split_into_bunsetsu(line, tokenizer, max_compound_nouns=max_compound_nouns)
        all_bunsetsu.extend(b_list)
        
    # vowels -> { reading_kana: [ (surface, reading_kana, bunsetsu_idx, match_mode), ... ] }
    candidates = {}

    def add_candidate(v_key, read_str, surf_str, b_idx, m_mode):
        clean_v = v_key.replace('ン', '').replace('ッ', '')
        if len(clean_v) >= min_vowel_len:
            candidates.setdefault(v_key, {}).setdefault(read_str, []).append((surf_str, read_str, b_idx, m_mode))

    for b_idx, (surface, reading) in enumerate(all_bunsetsu):
        v_full = kana_to_vowels(reading, compress_long=compress_long, ignore_n_tsu=ignore_n_tsu)
        
        if end_rhyme_only:
            if len(v_full.replace('ン', '').replace('ッ', '')) >= min_vowel_len:
                match_key = v_full[-min_vowel_len:]
                add_candidate(match_key, reading, surface, b_idx, "end")
        else:
            # パターンA：文節全体での一致
            add_candidate(v_full, reading, surface, b_idx, "full")

            # パターンB：送り仮名を除いた「語幹（漢字部分）」での一致
            m = re.match(r'^([一-龥々]+)(.+)$', surface)
            if m:
                kanji_part = m.group(1)
                okurigana_part = m.group(2)
                if len(reading) > len(okurigana_part):
                    kanji_read = reading[:-len(okurigana_part)]
                    v_kanji = kana_to_vowels(kanji_read, compress_long=compress_long, ignore_n_tsu=ignore_n_tsu)
                    add_candidate(v_kanji, kanji_read, kanji_part, b_idx, "full")

            # パターンC：複合語などの「前方一致」（「ファーストテイ(ク)」と「カースト制(度)」など）
            if len(v_full) > min_vowel_len:
                for trim in (1, 2):
                    if len(v_full) - trim >= min_vowel_len:
                        prefix_v = v_full[:-trim]
                        add_candidate(prefix_v, reading, surface, b_idx, "prefix")

    rhyme_groups = []
    for vowels, read_dict in candidates.items():
        distinct_bunsetsu = set()
        valid_items = []
        seen_surf_per_idx = set()

        for read_str, occurrences in read_dict.items():
            for surf, r_str, b_idx, m_mode in occurrences:
                if (b_idx, surf) not in seen_surf_per_idx:
                    distinct_bunsetsu.add(b_idx)
                    valid_items.append((surf, r_str, b_idx, m_mode))
                    seen_surf_per_idx.add((b_idx, surf))

        distinct_readings = {r for _, r, _, _ in valid_items}
        if len(distinct_bunsetsu) >= 2 and len(distinct_readings) >= 2:
            best_per_bunsetsu = {}
            for surf, r_str, b_idx, m_mode in valid_items:
                if b_idx not in best_per_bunsetsu or len(surf) > len(best_per_bunsetsu[b_idx][0]):
                    best_per_bunsetsu[b_idx] = (surf, r_str, m_mode)

            items = sorted(list(best_per_bunsetsu.values()), key=lambda x: len(x[0]), reverse=True)
            rhyme_groups.append({
                "vowels": vowels,
                "items": items
            })

    rhyme_groups.sort(key=lambda x: len(x["vowels"]), reverse=True)

    filtered_groups = []
    used_words = set()
    for group in rhyme_groups:
        new_words = [w for w in group["items"] if not any(w[0] in uw and w[0] != uw for uw in used_words)]
        if len(new_words) >= 2:
            group["items"] = new_words
            filtered_groups.append(group)
            used_words.update(w[0] for w in new_words)

    return filtered_groups
# 5. 1行内に複数色のアンダーラインを引くHTML生成関数
def render_highlighted_bar(bar_text, rhyme_groups):
    char_colors = [None] * len(bar_text)
    
    for idx, group in enumerate(rhyme_groups):
        color = UNDERLINE_COLORS[idx % len(UNDERLINE_COLORS)]
        for word, _, _ in group["items"]:
            start = 0
            while True:
                pos = bar_text.find(word, start)
                if pos == -1:
                    break
                if all(char_colors[k] is None for k in range(pos, pos + len(word))):
                    for k in range(pos, pos + len(word)):
                        char_colors[k] = color
                start = pos + len(word)

    result_html = []
    current_color = None
    buffer = ""
    
    for char, color in zip(bar_text, char_colors):
        if color != current_color:
            if buffer:
                escaped = html.escape(buffer)
                if current_color:
                    result_html.append(f'<span style="border-bottom: 4px solid {current_color}; padding-bottom: 2px;">{escaped}</span>')
                else:
                    result_html.append(escaped)
            buffer = char
            current_color = color
        else:
            buffer += char
            
    if buffer:
        escaped = html.escape(buffer)
        if current_color:
            result_html.append(f'<span style="border-bottom: 4px solid {current_color}; padding-bottom: 2px;">{escaped}</span>')
        else:
            result_html.append(escaped)
            
    return "".join(result_html)

# --- ここから画面（UI）の構築 ---
st.title("🎤 日本語 文節ライム（色分けアンダーライン）抽出ツール")
st.markdown("文節やフレーズ単位で母音の一致を解析し、**踏んでいる韻を色分けしてアンダーライン表示**します。")

input_mode = st.radio("解析ソースを選択", ["テキストを直接テスト入力する", "WebサイトのURLから取得する"], horizontal=True)

col1, col2, col3, col4 = st.columns(4)
with col1:
    min_len = st.number_input("一致する母音の最小文字数", min_value=2, max_value=8, value=3)
with col2:
    window_lines = st.slider("まとめて解析する行数（行またぎ）", min_value=1, max_value=4, value=2, help="2以上にすると、1行目と2行目の文末など行をまたいだ韻も検出します")
with col3:
    max_nouns = st.number_input("複合名詞の最大連結数", min_value=1, max_value=5, value=2, help="名詞が3つ以上連続したときに区切る境界の上限です")
with col4:
    context_bars = st.slider("前後に表示する余白行数", min_value=0, max_value=4, value=1)

# 判定ルールの柔軟オプション（チェックボックス）
opt_col1, opt_col2, opt_col3 = st.columns(3)
with opt_col1:
    compress_long = st.checkbox(
        "伸ばし棒（長音）の有無を許容",
        value=True,
        help="ダンボールとキャンドルのように長音の有無で母音数がズレる韻を一致させます"
    )
with opt_col2:
    ignore_n_tsu = st.checkbox(
        "「ン」「ッ」の有無を許容",
        value=False,
        help="マント（アンオ）とアート（アオ）のように撥音・促音を無視して一致させます"
    )
with opt_col3:
    end_rhyme_only = st.checkbox(
        "末尾（脚韻）のみで一致させる",
        value=True,
        help="「お前達こそ（ちこそ）」と「プライド（ライド）」のように文節の後ろから指定文字数分の母音一致を抽出します"
    )

bars = []
if input_mode == "テキストを直接テスト入力する":
    sample_text = st.text_area(
        "解析したい歌詞や文章を入力してください",
        value="お前達こそ見せるべきプライド\nファーストテイクで壊すカースト制度\nダンボールの中にキャンドルを隠す",
        height=120
    )
    if st.button("🔍 韻を解析する", type="primary", use_container_width=True):
        bars = [line.strip() for line in sample_text.splitlines() if line.strip()]
else:
    url = st.text_input("調べたいサイトのURLを入力してください", placeholder="https://example.com")
    if st.button("🔍 サイトから韻を抽出する", type="primary", use_container_width=True):
        if url:
            with st.spinner("サイトを解析中..."):
                try:
                    bars = fetch_site_bars(url)
                except Exception as e:
                    st.error(f"エラーが発生しました: {e}")
        else:
            st.warning("URLを入力してください。")

# 解析と表示の実行
if bars:
    t = get_tokenizer()
    hit_count = 0
    
    step = window_lines
    for start_bar in range(0, len(bars), step):
        end_bar = min(len(bars), start_bar + window_lines)
        target_slice = bars[start_bar:end_bar]
        
        groups = analyze_lines_rhymes(
            target_slice, t, min_len,
            compress_long=compress_long,
            ignore_n_tsu=ignore_n_tsu,
            end_rhyme_only=end_rhyme_only,
            max_compound_nouns=max_nouns
        )
        if groups:
            hit_count += 1
            ctx_start = max(0, start_bar - context_bars)
            ctx_end = min(len(bars), end_bar + context_bars)
            
            html_lines = []
            for i in range(ctx_start, ctx_end):
                if start_bar <= i < end_bar:
                    underlined_text = render_highlighted_bar(bars[i], groups)
                    html_lines.append(f'<div class="target-line">🎤 {underlined_text}</div>')
                else:
                    escaped_bar = html.escape(bars[i])
                    html_lines.append(f'<div class="dim-line">　 {escaped_bar}</div>')
            
            # 読み仮名の踏んでいる部分にアンダーラインを引いた凡例バッジを生成
            tags = []
            for g_idx, g in enumerate(groups):
                c = UNDERLINE_COLORS[g_idx % len(UNDERLINE_COLORS)]
                formatted_words = [
                    format_word_with_reading_html(surf, read, g["vowels"], m_mode, compress_long, ignore_n_tsu)
                    for surf, read, m_mode in g["items"]
                ]
                words_str = " / ".join(formatted_words)
                tags.append(
                    f'<span class="rhyme-tag" style="background-color: {c};">'
                    f'【{g["vowels"]}】 {words_str}</span>'
                )
            html_lines.append(f'<div style="margin-top: 8px;">{"".join(tags)}</div>')
            
            full_block = f'<div class="context-box">{"".join(html_lines)}</div>'
            st.markdown(full_block, unsafe_allow_html=True)

    if hit_count == 0:
        st.info("条件に一致する韻が見つかりませんでした。最小文字数を下げたり、許容オプションを調整して試してみてください。")