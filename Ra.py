import streamlit as st
import requests
from bs4 import BeautifulSoup
from janome.tokenizer import Tokenizer
import re
import html

# ページの基本設定
st.set_page_config(page_title="日本語 連続母音スキャン ライム抽出ツール", page_icon="🎤", layout="wide")

# カラーパレット
UNDERLINE_COLORS = [
    "#ffeb3b",  # 黄色
    "#4dd0e1",  # 水色
    "#ff8a80",  # ピンク（赤系）
    "#aed581",  # 黄緑
    "#ce93d8",  # 紫
    "#ffb74d",  # オレンジ
    "#90caf9",  # 青
    "#f48fb1",  # ローズ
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
    line-height: 2.2;
}
.target-line {
    background-color: #ffffff;
    color: #111111 !important;
    padding: 12px 16px;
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
    font-size: 0.9rem;
    padding: 4px 10px;
    margin-right: 8px;
    margin-top: 6px;
    border-radius: 14px;
    color: #111111;
    font-weight: bold;
    box-shadow: 0 1px 2px rgba(0,0,0,0.1);
}
</style>
""", unsafe_allow_html=True)

# カタカナをひらがなに変換する関数
def katakana_to_hiragana(text):
    return "".join(
        chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c
        for c in text
    )

# 1. カタカナ1モーラ（拍）を母音に変換する関数
def mora_to_vowel(mora):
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
    last_char = mora[-1]
    return vowel_map.get(last_char, '')

# 読み（カタカナ）をモーラ（拍）単位に分割
def split_into_moras(kana_text):
    return re.findall(r'[ァ-ヶー][ャュョァィゥェォ]?', kana_text)

@st.cache_resource
def get_tokenizer():
    return Tokenizer()

# 2. Webサイトからテキストを取得する関数
def fetch_site_bars(url):
    headers = {'User-Agent': 'Mozilla/5.0'}
    res = requests.get(url, headers=headers, timeout=10)
    res.encoding = res.apparent_encoding
    soup = BeautifulSoup(res.text, 'html.parser')
    
    for tag in soup(['script', 'style', 'noscript']):
        tag.decompose()
    body_text = soup.get_text(separator='\n')
    raw_texts = [line.strip() for line in body_text.splitlines() if line.strip()]
    
    bars = []
    for text in raw_texts:
        split_phrases = re.split(r'(?<=[。！？!?])', text)
        for p in split_phrases:
            p_clean = p.strip()
            if p_clean:
                bars.append(p_clean)
    return bars

# 3. 文章全体を「母音シーケンス（元の文字位置マッピング付き）」に変換する関数
def build_vowel_stream(bar, tokenizer, compress_long=True, ignore_n_tsu=False):
    alpha_map = {
        'NO': 'ノー', 'YES': 'イエス', 'OK': 'オーケー', 'YOU': 'ユー', 'I': 'アイ',
        'RAP': 'ラップ', 'HIPHOP': 'ヒップホップ', 'MC': 'エムシー', 'DJ': 'ディージェイ'
    }
    tokens = list(tokenizer.tokenize(bar))
    
    stream = []
    char_cursor = 0
    
    for t_idx, token in enumerate(tokens):
        surface = token.surface
        start_pos = bar.find(surface, char_cursor)
        if start_pos == -1:
            start_pos = char_cursor
        end_pos = start_pos + len(surface)
        char_cursor = end_pos
        
        pos = token.part_of_speech.split(',')[0]
        # 記号・空白・改行はスキップ（ただし位置カーソルは進める）
        if pos == "記号" or not surface.strip():
            continue
            
        reading = token.reading if token.reading != '*' else alpha_map.get(surface.upper(), surface)
        if not re.search(r'[ァ-ヶー]', reading):
            continue
            
        moras = split_into_moras(reading)
        if not moras:
            continue
            
        for m_idx, mora in enumerate(moras):
            v = mora_to_vowel(mora)
            if not v:
                continue
            if v == 'ー':
                v = stream[-1]['vowel'] if stream else ''
            if not v:
                continue
                
            if ignore_n_tsu and v in ('ン', 'ッ'):
                continue
                
            # 同じ行（改行をまたがない）での連続母音圧縮
            if (
                compress_long
                and stream
                and stream[-1]['vowel'] == v
                and v in 'aiueo'
                and '\n' not in bar[stream[-1]['char_start']:end_pos]
            ):
                stream[-1]['char_end'] = end_pos
                stream[-1]['mora'] += mora
                continue
                
            if len(surface) == len(moras):
                c_s = start_pos + m_idx
                c_e = c_s + 1
            else:
                c_s = start_pos
                c_e = end_pos
                
            stream.append({
                'vowel': v,
                'mora': mora,
                'char_start': c_s,
                'char_end': c_e,
                'token_id': t_idx
            })
            
    return stream

# 4. 連続母音スキャン方式で最長一致の韻グループを抽出する関数
def analyze_bar_continuous_rhymes(bar, tokenizer, min_vowel_len, compress_long, ignore_n_tsu):
    stream = build_vowel_stream(bar, tokenizer, compress_long=compress_long, ignore_n_tsu=ignore_n_tsu)
    n = len(stream)
    if n < min_vowel_len * 2:
        return []

    candidates = {}
    max_scan_len = min(n // 2, 16)
    
    for length in range(max_scan_len, min_vowel_len - 1, -1):
        for i in range(n - length + 1):
            j = i + length
            sub_stream = stream[i:j]
            
            c_start = sub_stream[0]['char_start']
            c_end = sub_stream[-1]['char_end']
            surf = bar[c_start:c_end]
            
            # 改行（\n）をまたいで1つの候補フレーズになるのを防ぐ（行内完結フレーズ同士を複数行間で比較する）
            if '\n' in surf:
                continue
                
            v_str = "".join(x['vowel'] for x in sub_stream)
            clean_v = v_str.replace('ン', '').replace('ッ', '')
            if len(clean_v) < min_vowel_len:
                continue
                
            read = "".join(x['mora'] for x in sub_stream)
            if len(surf.strip()) < 2:
                continue
                
            candidates.setdefault(v_str, []).append({
                's_start': i,
                's_end': j,
                'c_start': c_start,
                'c_end': c_end,
                'surface': surf,
                'reading': read,
                'vowels': v_str
            })

    sorted_patterns = sorted(candidates.keys(), key=lambda x: len(x.replace('ン', '').replace('ッ', '')), reverse=True)
    
    occupied_chars = [False] * len(bar)
    rhyme_groups = []
    
    for v_pat in sorted_patterns:
        occs = candidates[v_pat]
        if len(occs) < 2:
            continue
            
        valid_occs = []
        used_readings = set()
        
        for occ in occs:
            cs, ce = occ['c_start'], occ['c_end']
            if any(occupied_chars[k] for k in range(cs, ce)):
                continue
            if any(not (ce <= v['c_start'] or cs >= v['c_end']) for v in valid_occs):
                continue
            valid_occs.append(occ)
            used_readings.add(occ['reading'])
            
        if len(valid_occs) >= 2 and len(used_readings) >= 2:
            for occ in valid_occs:
                for k in range(occ['c_start'], occ['c_end']):
                    occupied_chars[k] = True
            rhyme_groups.append({
                'vowels': v_pat,
                'occurrences': valid_occs
            })
            
    return rhyme_groups

# 5. 抽出した区間座標に基づいて複数色のアンダーラインを引くHTML生成関数（改行対応）
def render_highlighted_bar(bar_text, rhyme_groups):
    char_colors = [None] * len(bar_text)
    
    for idx, group in enumerate(rhyme_groups):
        color = UNDERLINE_COLORS[idx % len(UNDERLINE_COLORS)]
        for occ in group['occurrences']:
            for k in range(occ['c_start'], occ['c_end']):
                char_colors[k] = color

    result_html = []
    current_color = None
    buffer = ""
    
    for char, color in zip(bar_text, char_colors):
        if char == '\n':
            if buffer:
                escaped = html.escape(buffer)
                if current_color:
                    result_html.append(f'<span style="border-bottom: 4px solid {current_color}; padding-bottom: 2px;">{escaped}</span>')
                else:
                    result_html.append(escaped)
                buffer = ""
                current_color = None
            result_html.append("<br>")
            continue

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

# 表記と読みを整形するヘルパー
def format_word_with_reading(surface, reading_kana):
    hira_reading = katakana_to_hiragana(reading_kana)
    if katakana_to_hiragana(surface) == hira_reading:
        return surface
    return f"{surface}（{hira_reading}）"

# --- ここから画面（UI）の構築 ---
st.title("🎤 日本語 連続母音スキャン ライム抽出ツール")
st.markdown("文節や助詞、さらには**改行の壁**まで超えて、文章全体の母音列から連続して一致するフレーズを最長スキャンして色分けします。")

input_mode = st.radio("解析ソースを選択", ["テキストを直接テスト入力する", "WebサイトのURLから取得する"], horizontal=True)

col1, col2 = st.columns([1, 1])
with col1:
    min_len = st.number_input("一致する母音の最小文字数", min_value=2, max_value=8, value=3)
with col2:
    context_bars = st.slider("前後に表示する小節数（1行ずつ解析モード時）", min_value=0, max_value=5, value=2)

opt_col1, opt_col2, opt_col3 = st.columns(3)
with opt_col1:
    cross_lines = st.checkbox(
        "改行をまたいで（複数行まとめて）解析する",
        value=True,
        help="ONにすると複数行を1つのバースとして連結し、行をまたいだ脚韻・頭韻も一括で色分けします"
    )
with opt_col2:
    compress_long = st.checkbox(
        "伸ばし棒（長音）の有無を許容",
        value=True,
        help="ダンボールとキャンドルのように長音の有無で母音数がズレる韻を一致させます"
    )
with opt_col3:
    ignore_n_tsu = st.checkbox(
        "「ン」「ッ」の有無を許容",
        value=False,
        help="マント（アンオ）とアート（アオ）のように撥音・促音を無視して一致させます"
    )

bars = []
if input_mode == "テキストを直接テスト入力する":
    sample_text = st.text_area(
        "解析したい歌詞や文章を入力してください",
        value="お前は他人の幸せとかエネミーで我慢ならないはずさ\n俺は何でも知ってんだ\nドントハッピーライクヤッピーのフレネミーのカルチャー\n経験人数とガイガーカウンターで人を量るオタクのたかる冷たいジパング\nファーストテイクとカースト制度",
        height=150
    )
    if st.button("🔍 韻を解析する", type="primary", use_container_width=True):
        raw_lines = [line.strip() for line in sample_text.splitlines() if line.strip()]
        if cross_lines and raw_lines:
            bars = ["\n".join(raw_lines)]
        else:
            bars = raw_lines
else:
    url = st.text_input("調べたいサイトのURLを入力してください", placeholder="https://example.com")
    if st.button("🔍 サイトから韻を抽出する", type="primary", use_container_width=True):
        if url:
            with st.spinner("サイトを解析中..."):
                try:
                    raw_lines = fetch_site_bars(url)
                    if cross_lines and raw_lines:
                        chunk_size = 15
                        bars = [
                            "\n".join(raw_lines[i:i + chunk_size])
                            for i in range(0, len(raw_lines), chunk_size)
                        ]
                    else:
                        bars = raw_lines
                except Exception as e:
                    st.error(f"エラーが発生しました: {e}")
        else:
            st.warning("URLを入力してください。")

# 解析と表示の実行
if bars:
    t = get_tokenizer()
    hit_count = 0
    
    for bar_idx, bar in enumerate(bars):
        groups = analyze_bar_continuous_rhymes(
            bar, t, min_len,
            compress_long=compress_long,
            ignore_n_tsu=ignore_n_tsu
        )
        if groups:
            hit_count += 1
            html_lines = []
            
            if cross_lines:
                underlined_text = render_highlighted_bar(bar, groups)
                html_lines.append(f'<div class="target-line">{underlined_text}</div>')
            else:
                start_idx = max(0, bar_idx - context_bars)
                end_idx = min(len(bars), bar_idx + context_bars + 1)
                for i in range(start_idx, end_idx):
                    if i == bar_idx:
                        underlined_text = render_highlighted_bar(bars[i], groups)
                        html_lines.append(f'<div class="target-line">🎤 {underlined_text}</div>')
                    else:
                        escaped_bar = html.escape(bars[i])
                        html_lines.append(f'<div class="dim-line">　 {escaped_bar}</div>')
            
            # 読み仮名付きの凡例バッジを生成
            tags = []
            for g_idx, g in enumerate(groups):
                c = UNDERLINE_COLORS[g_idx % len(UNDERLINE_COLORS)]
                seen_labels = []
                for occ in g['occurrences']:
                    label = format_word_with_reading(occ['surface'], occ['reading'])
                    if label not in seen_labels:
                        seen_labels.append(label)
                words_str = " / ".join(seen_labels)
                tags.append(
                    f'<span class="rhyme-tag" style="background-color: {c};">'
                    f'【{g["vowels"]}】 {html.escape(words_str)}</span>'
                )
            html_lines.append(f'<div style="margin-top: 8px;">{"".join(tags)}</div>')
            
            full_block = f'<div class="context-box">{"".join(html_lines)}</div>'
            st.markdown(full_block, unsafe_allow_html=True)

    if hit_count == 0:
        st.info("条件に一致する韻が見つかりませんでした。最小文字数を「2」に下げたり、許容オプションをONにして試してみてください。")
