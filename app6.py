import streamlit as st
import requests
from bs4 import BeautifulSoup
from janome.tokenizer import Tokenizer
import re
import html

# ページの基本設定
st.set_page_config(page_title="日本語 韻（ライム）抽出ツール", page_icon="🎤", layout="wide")

# カラーパレット（同じ小節内の韻グループごとに色分け）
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

# カタカナをひらがなに変換する関数（読み仮名表示用）
def katakana_to_hiragana(text):
    return "".join(
        chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c
        for c in text
    )

# 1. カタカナ・英単語を母音に変換する関数（柔軟オプション付き）
def kana_to_vowels(text, compress_long=True, ignore_n_tsu=False):
    alpha_map = {'NO': 'ノー', 'YES': 'イエス', 'OK': 'オーケー', 'YOU': 'ユー', 'I': 'アイ'}
    upper_text = text.upper()
    if upper_text in alpha_map:
        text = alpha_map[upper_text]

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
    text = re.sub(r'[キシチニヒミリギジヂビピ]([ャュョ])', r'\1', text)
    
    expanded = []
    for c in text:
        if c == 'ー' and expanded:
            expanded.append(expanded[-1])
        else:
            expanded.append(vowel_map.get(c, ''))
            
    vowels = ''.join(expanded)
    
    # オプション1：「ン」「ッ」を無視する
    if ignore_n_tsu:
        vowels = vowels.replace('ン', '').replace('ッ', '')
        
    # オプション2：連続する同じ母音（例: オオ -> オ）を1つに圧縮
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

# 3. 形態素を「文節（複合名詞を含む）」にまとめる関数
def split_into_bunsetsu(bar, tokenizer):
    alpha_map = {'NO': 'ノー', 'YES': 'イエス', 'OK': 'オーケー', 'YOU': 'ユー', 'I': 'アイ'}
    tokens = list(tokenizer.tokenize(bar))
    bunsetsu_list = []
    current_surface = ""
    current_reading = ""
    prev_pos = ""
    
    independent_pos = {"名詞", "動詞", "形容詞", "副詞", "連体詞", "接続詞", "感動詞"}
    
    for token in tokens:
        pos_parts = token.part_of_speech.split(',')
        pos = pos_parts[0]
        pos_sub = pos_parts[1]
        surface = token.surface
        
        if token.reading != '*':
            reading = token.reading
        else:
            reading = alpha_map.get(surface.upper(), surface)

        # 記号・空白は区切りとして扱う
        if pos == "記号":
            if current_surface:
                bunsetsu_list.append((current_surface, current_reading))
                current_surface, current_reading, prev_pos = "", "", ""
            continue

        # 助詞・助動詞・非自立・接尾は前の語にくっつける
        is_dependent = (pos in {"助詞", "助動詞"}) or (pos_sub in {"非自立", "接尾"})
        # 名詞が連続する場合（「ファースト」+「テイク」、「カースト」+「制度」など）も1つの塊として結合する
        is_compound_noun = (pos == "名詞" and prev_pos == "名詞")
        
        if not is_dependent and not is_compound_noun and pos in independent_pos and current_surface != "":
            bunsetsu_list.append((current_surface, current_reading))
            current_surface = surface
            current_reading = reading
        else:
            current_surface += surface
            current_reading += reading
            
        prev_pos = pos
            
    if current_surface:
        bunsetsu_list.append((current_surface, current_reading))
        
    return bunsetsu_list

# 表記と読みを整形するヘルパー
def format_word_with_reading(surface, reading_kana):
    hira_reading = katakana_to_hiragana(reading_kana)
    if katakana_to_hiragana(surface) == hira_reading:
        return surface
    return f"{surface}（{hira_reading}）"



# 4. 小節内の文節から韻を抽出する関数（自己一致防止 ＆ 前方一致対応版）
def analyze_bar_rhymes(bar, tokenizer, min_vowel_len, compress_long, ignore_n_tsu, end_rhyme_only):
    bunsetsu_list = split_into_bunsetsu(bar, tokenizer)
    # vowels -> { reading_kana: [ (surface, reading_kana, bunsetsu_idx), ... ] }
    candidates = {}

    def add_candidate(v_key, read_str, surf_str, b_idx):
        clean_v = v_key.replace('ン', '').replace('ッ', '')
        if len(clean_v) >= min_vowel_len:
            candidates.setdefault(v_key, {}).setdefault(read_str, []).append((surf_str, read_str, b_idx))

    for b_idx, (surface, reading) in enumerate(bunsetsu_list):
        v_full = kana_to_vowels(reading, compress_long=compress_long, ignore_n_tsu=ignore_n_tsu)
        
        if end_rhyme_only:
            # 脚韻（末尾一致）モード：後ろから min_vowel_len 文字を切り出し
            if len(v_full.replace('ン', '').replace('ッ', '')) >= min_vowel_len:
                match_key = v_full[-min_vowel_len:]
                add_candidate(match_key, reading, surface, b_idx)
        else:
            # パターンA：文節全体での一致
            add_candidate(v_full, reading, surface, b_idx)

            # パターンB：送り仮名を除いた「語幹（漢字部分）」での一致（「来た」と「祝(おう)」など）
            m = re.match(r'^([一-龥々]+)(.+)$', surface)
            if m:
                kanji_part = m.group(1)
                okurigana_part = m.group(2)
                if len(reading) > len(okurigana_part):
                    kanji_read = reading[:-len(okurigana_part)]
                    v_kanji = kana_to_vowels(kanji_read, compress_long=compress_long, ignore_n_tsu=ignore_n_tsu)
                    add_candidate(v_kanji, kanji_read, kanji_part, b_idx)

            # パターンC：複合語などの「前方一致」（「ファーストテイ(ク)」と「カースト制(度)」など）
            # 全体より1〜2文字手前までの母音キーも登録し、末尾1文字違いの長い韻を拾う
            if len(v_full) > min_vowel_len:
                for trim in (1, 2):
                    if len(v_full) - trim >= min_vowel_len:
                        prefix_v = v_full[:-trim]
                        add_candidate(prefix_v, reading, surface, b_idx)

    rhyme_groups = []
    for vowels, read_dict in candidates.items():
        # 「読み」が異なり、かつ「別の文節（b_idxが異なる）」から来ているものが2つ以上あるかチェック
        distinct_bunsetsu = set()
        valid_items = []
        seen_surf_per_idx = set()

        for read_str, occurrences in read_dict.items():
            for surf, r_str, b_idx in occurrences:
                if (b_idx, surf) not in seen_surf_per_idx:
                    distinct_bunsetsu.add(b_idx)
                    valid_items.append((surf, r_str, b_idx))
                    seen_surf_per_idx.add((b_idx, surf))

        # 異なる文節が2つ以上あり、かつ異なる読みが2種類以上ある場合のみ認定（自己一致・同語連呼を完全除外）
        distinct_readings = {r for _, r, _ in valid_items}
        if len(distinct_bunsetsu) >= 2 and len(distinct_readings) >= 2:
            # 同じ文節内からは最も長い表記1つだけを代表にする
            best_per_bunsetsu = {}
            for surf, r_str, b_idx in valid_items:
                if b_idx not in best_per_bunsetsu or len(surf) > len(best_per_bunsetsu[b_idx][0]):
                    best_per_bunsetsu[b_idx] = (surf, r_str)

            items = sorted(list(best_per_bunsetsu.values()), key=lambda x: len(x[0]), reverse=True)
            rhyme_groups.append({
                "vowels": vowels,
                "items": items
            })

    # 母音が長い順にソート
    rhyme_groups.sort(key=lambda x: len(x["vowels"]), reverse=True)

    # すでに長いフレーズに含まれている短い単語の重複を除外
    filtered_groups = []
    used_words = set()
    for group in rhyme_groups:
        new_words = [w for w in group["items"] if not any(w[0] in uw and w[0] != uw for uw in used_words)]
        if len(new_words) >= 2:
            group["items"] = new_words
            filtered_groups.append(group)
            used_words.update(w[0] for w in new_words)

    return filtered_groups

# 5. 1つの小節内に複数色のアンダーラインを引くHTML生成関数
def render_highlighted_bar(bar_text, rhyme_groups):
    char_colors = [None] * len(bar_text)
    
    for idx, group in enumerate(rhyme_groups):
        color = UNDERLINE_COLORS[idx % len(UNDERLINE_COLORS)]
        for word, _ in group["items"]:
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
st.markdown("文節やフレーズ単位で母音の一致を解析し、**同じ行（小節）の中で踏んでいる韻を色分けしてアンダーライン表示**します。")

input_mode = st.radio("解析ソースを選択", ["テキストを直接テスト入力する", "WebサイトのURLから取得する"], horizontal=True)

col1, col2 = st.columns([1, 1])
with col1:
    min_len = st.number_input("一致する母音の最小文字数", min_value=2, max_value=8, value=2)
with col2:
    context_bars = st.slider("前後に表示する小節数（URLモード時）", min_value=0, max_value=5, value=2)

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
        value=False,
        help="文節全体の母音が違っても、後ろから指定文字数分の母音が一致していれば抽出します"
    )

bars = []
if input_mode == "テキストを直接テスト入力する":
    sample_text = st.text_area(
        "解析したい歌詞や文章を入力してください",
        value="僕等がNOと言う日が来たよならば今日という日を祝おう\nダンボールの中にキャンドルを隠す",
        height=110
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
    
    for bar_idx, bar in enumerate(bars):
        groups = analyze_bar_rhymes(
            bar, t, min_len,
            compress_long=compress_long,
            ignore_n_tsu=ignore_n_tsu,
            end_rhyme_only=end_rhyme_only
        )
        if groups:
            hit_count += 1
            start_idx = max(0, bar_idx - context_bars)
            end_idx = min(len(bars), bar_idx + context_bars + 1)
            
            html_lines = []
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
                formatted_words = [
                    format_word_with_reading(surf, read)
                    for surf, read in g["items"]
                ]
                words_str = " / ".join(formatted_words)
                tags.append(
                    f'<span class="rhyme-tag" style="background-color: {c};">'
                    f'【{g["vowels"]}】 {html.escape(words_str)}</span>'
                )
            html_lines.append(f'<div style="margin-top: 8px;">{"".join(tags)}</div>')
            
            full_block = f'<div class="context-box">{"".join(html_lines)}</div>'
            st.markdown(full_block, unsafe_allow_html=True)

    if hit_count == 0:
        st.info("条件に一致する韻が見つかりませんでした。最小文字数を「2」に下げたり、許容オプションをONにして試してみてください。")

