import streamlit as st
import requests
from bs4 import BeautifulSoup
from janome.tokenizer import Tokenizer
import re
import html

try:
    import alkana
    HAS_ALKANA = True
except ImportError:
    HAS_ALKANA = False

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
st.markdown(
    """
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
    """,
    unsafe_allow_html=True,
)


def katakana_to_hiragana(text):
    return "".join(
        chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c
        for c in text
    )


# 1. 英単語の自動カタカナ変換関数
def english_to_katakana(word):
    clean_word = re.sub(r"[^A-Za-z']", "", word).lower()
    if not clean_word:
        return word

    # よく使われるラップ・歌詞の英単語辞書
    custom_dict = {
        "no": "ノー", "yes": "イエス", "ok": "オーケー", "you": "ユー", "i": "アイ",
        "rap": "ラップ", "hiphop": "ヒップホップ", "mc": "エムシー", "dj": "ディージェイ",
        "don't": "ドント", "dont": "ドント", "happy": "ハッピー", "like": "ライク",
        "yuppie": "ヤッピー", "love": "ラブ", "life": "ライフ", "time": "タイム",
        "night": "ナイト", "light": "ライト", "right": "ライト", "high": "ハイ",
        "fly": "フライ", "sky": "スカイ", "cry": "クライ", "try": "トライ",
        "my": "マイ", "your": "ユア", "we": "ウィー", "they": "ゼイ",
        "baby": "ベイビー", "crazy": "クレイジー", "lady": "レイディー",
        "money": "マネー", "honey": "ハニー", "funny": "ファニー",
        "free": "フリー", "dream": "ドリーム", "team": "チーム", "game": "ゲーム",
        "name": "ネーム", "same": "セイム", "fame": "フェイム",
        "style": "スタイル", "smile": "スマイル", "world": "ワールド",
        "peace": "ピース", "beat": "ビート", "street": "ストリート",
        "flow": "フロウ", "show": "ショウ", "go": "ゴー", "know": "ノウ",
        "now": "ナウ", "how": "ハウ", "down": "ダウン", "town": "タウン",
        "sound": "サウンド", "round": "ラウンド", "ground": "グラウンド",
        "mind": "マインド", "find": "ファインド", "blind": "ブラインド",
        "heart": "ハート", "start": "スタート", "art": "アート", "part": "パート",
        "fire": "ファイア", "desire": "デザイア", "higher": "ハイアー",
        "power": "パワー", "flower": "フラワー", "shower": "シャワー", "tower": "タワー",
    }
    if clean_word in custom_dict:
        return custom_dict[clean_word]

    # alkanaが導入されている場合は辞書変換を使用
    if HAS_ALKANA:
        kana = alkana.get_kana(clean_word.replace("'", ""))
        if kana:
            return kana

    # 未登録英単語向けの簡易ローマ字フォールバック変換
    s = clean_word.replace("'", "")
    replacements = [
        ("tion", "ション"), ("sion", "ジョン"), ("ight", "アイト"), ("ough", "オー"),
        ("ch", "チ"), ("sh", "シ"), ("th", "ス"), ("ph", "フ"), ("ck", "ック"),
        ("ee", "イー"), ("ea", "イー"), ("oo", "ウー"), ("ou", "アウ"), ("ow", "アウ"),
        ("ai", "エイ"), ("ay", "エイ"), ("ey", "エイ"), ("oy", "オイ"), ("oi", "オイ"),
        ("ar", "アー"), ("er", "アー"), ("ir", "アー"), ("or", "オー"), ("ur", "アー"),
        ("ka", "カ"), ("ki", "キ"), ("ku", "ク"), ("ke", "ケ"), ("ko", "コ"),
        ("sa", "サ"), ("si", "シ"), ("su", "ス"), ("se", "セ"), ("so", "ソ"),
        ("ta", "タ"), ("ti", "ティ"), ("tu", "トゥ"), ("te", "テ"), ("to", "ト"),
        ("na", "ナ"), ("ni", "ニ"), ("nu", "ヌ"), ("ne", "ネ"), ("no", "ノ"),
        ("ha", "ハ"), ("hi", "ヒ"), ("hu", "フ"), ("he", "ヘ"), ("ho", "ホ"),
        ("ma", "マ"), ("mi", "ミ"), ("mu", "ム"), ("me", "メ"), ("mo", "モ"),
        ("ya", "ヤ"), ("yu", "ユ"), ("yo", "ヨ"),
        ("ra", "ラ"), ("ri", "リ"), ("ru", "ル"), ("re", "レ"), ("ro", "ロ"),
        ("wa", "ワ"), ("wo", "ウォ"),
        ("ga", "ガ"), ("gi", "ギ"), ("gu", "グ"), ("ge", "ゲ"), ("go", "ゴ"),
        ("za", "ザ"), ("zi", "ジ"), ("zu", "ズ"), ("ze", "ゼ"), ("zo", "ゾ"),
        ("da", "ダ"), ("di", "ディ"), ("du", "ドゥ"), ("de", "デ"), ("do", "ド"),
        ("ba", "バ"), ("bi", "ビ"), ("bu", "ブ"), ("be", "ベ"), ("bo", "ボ"),
        ("pa", "パ"), ("pi", "ピ"), ("pu", "プ"), ("pe", "ペ"), ("po", "ポ"),
        ("fa", "ファ"), ("fi", "フィ"), ("fu", "フ"), ("fe", "フェ"), ("fo", "フォ"),
        ("va", "ヴァ"), ("vi", "ヴィ"), ("vu", "ヴ"), ("ve", "ヴェ"), ("vo", "ヴォ"),
        ("ja", "ジャ"), ("ji", "ジ"), ("ju", "ジュ"), ("je", "ジェ"), ("jo", "ジョ"),
        ("a", "ア"), ("i", "イ"), ("u", "ウ"), ("e", "エ"), ("o", "オ"), ("n", "ン"),
    ]
    for eng, kana in replacements:
        s = s.replace(eng, kana)
    # 残った単体子音を母音付きカタカナに補正
    consonant_fallback = {
        "b": "ブ", "c": "ク", "d": "ド", "f": "フ", "g": "グ", "h": "ハ",
        "j": "ジ", "k": "ク", "l": "ル", "m": "ム", "p": "プ", "q": "ク",
        "r": "ル", "s": "ス", "t": "ト", "v": "ヴ", "w": "ウ", "x": "クス",
        "y": "イ", "z": "ズ"
    }
    res = "".join(consonant_fallback.get(ch, ch) for ch in s)
    return res if re.search(r'[ァ-ヶー]', res) else word


def mora_to_vowel(mora):
    vowel_map = {
        'ア': 'a', 'カ': 'a', 'サ': 'a', 'タ': 'a', 'ナ': 'a', 'ハ': 'a', 'マ': 'a', 'ヤ': 'a', 'ラ': 'a', 'ワ': 'a',
        'ガ': 'a', 'ザ': 'a', 'ダ': 'a', 'バ': 'a', 'パ': 'a', 'ァ': 'a', 'ャ': 'a',
        'イ': 'i', 'キ': 'i', 'シ': 'i', 'チ': 'i', 'ニ': 'i', 'ヒ': 'i', 'ミ': 'i', 'リ': 'i', 'ヰ': 'i',
        'ギ': 'i', 'ジ': 'i', 'ヂ': 'i', 'ビ': 'i', 'ピ': 'i', 'ィ': 'i',
        'ウ': 'u', 'ク': 'u', 'ス': 'u', 'ツ': 'u', 'ヌ': 'u', 'フ': 'u', 'ム': 'u', 'ユ': 'u', 'ル': 'u',
        'グ': 'u', 'ズ': 'u', 'ヅ': 'u', 'ブ': 'u', 'プ': 'u', 'ゥ': 'u', 'ュ': 'u', 'ヴ': 'u',
        'エ': 'e', 'ケ': 'e', 'セ': 'e', 'テ': 'e', 'ネ': 'e', 'ヘ': 'e', 'メ': 'e', 'レ': 'e', 'ヱ': 'e',
        'ゲ': 'e', 'ゼ': 'e', 'デ': 'e', 'ベ': 'e', 'ペ': 'e', 'ェ': 'e',
        'オ': 'o', 'コ': 'o', 'ソ': 'o', 'ト': 'o', 'ノ': 'o', 'ホ': 'o', 'モ': 'o', 'ヨ': 'o', 'ロ': 'o', 'ヲ': 'o',
        'ゴ': 'o', 'ゾ': 'o', 'ド': 'o', 'ボ': 'o', 'ポ': 'o', 'ォ': 'o', 'ョ': 'o',
        'ン': 'n', 'ッ': 'q', 'ー': 'ー'
    }
    return vowel_map.get(mora[-1], '')


def split_into_moras(kana_text):
    return re.findall(r'[ァ-ヶー][ャュョァィゥェォ]?', kana_text)


@st.cache_resource
def get_tokenizer():
    return Tokenizer()


def fetch_site_bars(url, split_by_comma_space=True):
    headers = {'User-Agent': 'Mozilla/5.0'}
    res = requests.get(url, headers=headers, timeout=10)
    res.encoding = res.apparent_encoding
    soup = BeautifulSoup(res.text, 'html.parser')

    for tag in soup(['script', 'style', 'noscript']):
        tag.decompose()
    body_text = soup.get_text(separator='\n')
    raw_texts = [line.strip() for line in body_text.splitlines() if line.strip()]

    # 区切り文字のパターン（句点・感嘆符 ＋ オプションで読点・空白）
    if split_by_comma_space:
        split_pattern = r'(?<=[。！？!?、,])|[ \u3000\t]+'
    else:
        split_pattern = r'(?<=[。！？!?])'

    bars = []
    seen_bars = set()
    for text in raw_texts:
        split_phrases = re.split(split_pattern, text)
        for p in split_phrases:
            p_clean = p.strip()
            # 同じフレーズがサイト内に重複している場合はスキップ
            if p_clean and p_clean not in seen_bars:
                bars.append(p_clean)
                seen_bars.add(p_clean)
    return bars


# 2. 複合名詞の分割境界（最大連続数）を考慮したグループ化＆母音ストリーム構築
def build_vowel_stream(bar, tokenizer, compress_long=True, ignore_n_tsu=False, max_compound_nouns=2):
    tokens = list(tokenizer.tokenize(bar))
    stream = []
    char_cursor = 0
    line_idx = 0

    # 名詞の連続カウントとグループID管理
    noun_streak = 0
    phrase_group_id = 0
    prev_pos = ""

    for t_idx, token in enumerate(tokens):
        surface = token.surface
        start_pos = bar.find(surface, char_cursor)
        if start_pos == -1:
            start_pos = char_cursor
        end_pos = start_pos + len(surface)

        # 改行が含まれていたら行番号を進める
        if '\n' in bar[char_cursor:end_pos]:
            line_idx += bar[char_cursor:end_pos].count('\n')
            noun_streak = 0
            phrase_group_id += 1

        char_cursor = end_pos
        pos_parts = token.part_of_speech.split(',')
        pos = pos_parts[0]
        pos_sub = pos_parts[1]

        if pos == "記号" or not surface.strip():
            noun_streak = 0
            phrase_group_id += 1
            prev_pos = pos
            continue

        # 複合名詞の連続数制限（max_compound_nounsを超えたら新しいフレーズ境界を切る）
        if pos == "名詞" and pos_sub not in {"非自立", "接尾"}:
            if prev_pos == "名詞":
                noun_streak += 1
                if noun_streak > max_compound_nouns:
                    phrase_group_id += 1
                    noun_streak = 1
            else:
                phrase_group_id += 1
                noun_streak = 1
        elif pos not in {"助詞", "助動詞"} and pos_sub not in {"非自立", "接尾"}:
            noun_streak = 0
            phrase_group_id += 1

        prev_pos = pos

        # 読みの決定（英単語は自動カタカナ変換）
        if token.reading != '*':
            reading = token.reading
        elif re.search(r'[A-Za-z]', surface):
            reading = english_to_katakana(surface)
        else:
            reading = surface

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
                v = stream[-1]['vowel'] if (stream and stream[-1]['line_idx'] == line_idx) else ''
            if not v:
                continue

            if ignore_n_tsu and v in ('n', 'q'):
                continue

            # 同一行内での連続母音圧縮
            if (
                compress_long
                and stream
                and stream[-1]['line_idx'] == line_idx
                and stream[-1]['vowel'] == v
                and v in 'aiueo'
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
                'token_id': t_idx,
                'line_idx': line_idx,
                'phrase_id': phrase_group_id,
            })

    return stream


# 3. 連続母音スキャン＋行間（跨ぎ）ライム優先抽出
def analyze_bar_continuous_rhymes(
    bar,
    tokenizer,
    min_vowel_len,
    compress_long,
    ignore_n_tsu,
    max_compound_nouns=2,
    inter_line_priority=True,
):
    stream = build_vowel_stream(
        bar,
        tokenizer,
        compress_long=compress_long,
        ignore_n_tsu=ignore_n_tsu,
        max_compound_nouns=max_compound_nouns,
    )
    n = len(stream)
    if n < min_vowel_len * 2:
        return []

    candidates = {}
    max_scan_len = min(n // 2, 16)

    for length in range(max_scan_len, min_vowel_len - 1, -1):
        for i in range(n - length + 1):
            j = i + length
            sub_stream = stream[i:j]

            # 1つの候補フレーズ自体は同一行内から切り出す
            line_ids = {x['line_idx'] for x in sub_stream}
            if len(line_ids) > 1:
                continue

            # 複合名詞の制限境界（phrase_idの過度なまたぎ）を抑制
            phrase_ids = sorted(list({x['phrase_id'] for x in sub_stream}))
            if len(phrase_ids) > 3:
                continue

            c_start = sub_stream[0]['char_start']
            c_end = sub_stream[-1]['char_end']
            surf = bar[c_start:c_end]
            if '\n' in surf or len(surf.strip()) < 2:
                continue

            v_str = "".join(x['vowel'] for x in sub_stream)
            clean_v = v_str.replace('n', '').replace('q', '')
            if len(clean_v) < min_vowel_len:
                continue

            read = "".join(x['mora'] for x in sub_stream)
            line_no = sub_stream[0]['line_idx']

            candidates.setdefault(v_str, []).append({
                's_start': i,
                's_end': j,
                'c_start': c_start,
                'c_end': c_end,
                'surface': surf,
                'reading': read,
                'vowels': v_str,
                'line_idx': line_no,
            })

    # スコアリング：文字数が長いもの＋「異なる行（1行目と2行目など）」をまたいで踏んでいるペアを優先
    def pattern_sort_key(v_pat):
        occs = candidates[v_pat]
        distinct_lines = len({o['line_idx'] for o in occs})
        clean_len = len(v_pat.replace('n', '').replace('q', ''))
        inter_line_bonus = 1 if (inter_line_priority and distinct_lines >= 2) else 0
        return (clean_len, inter_line_bonus, distinct_lines)

    sorted_patterns = sorted(candidates.keys(), key=pattern_sort_key, reverse=True)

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
            distinct_lines = sorted(list({o['line_idx'] + 1 for o in valid_occs}))
            rhyme_groups.append({
                'vowels': v_pat,
                'occurrences': valid_occs,
                'lines': distinct_lines,
            })

    return rhyme_groups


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
                    span_tag = f'<span style="border-bottom: 4px solid {current_color}; padding-bottom: 2px;">{escaped}</span>'
                    result_html.append(span_tag)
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
                    span_tag = f'<span style="border-bottom: 4px solid {current_color}; padding-bottom: 2px;">{escaped}</span>'
                    result_html.append(span_tag)
                else:
                    result_html.append(escaped)
            buffer = char
            current_color = color
        else:
            buffer += char

    if buffer:
        escaped = html.escape(buffer)
        if current_color:
            span_tag = f'<span style="border-bottom: 4px solid {current_color}; padding-bottom: 2px;">{escaped}</span>'
            result_html.append(span_tag)
        else:
            result_html.append(escaped)

    return "".join(result_html)


def format_word_with_reading(surface, reading_kana):
    hira_reading = katakana_to_hiragana(reading_kana)
    if katakana_to_hiragana(surface) == hira_reading:
        return surface
    return f"{surface}（{hira_reading}）"


# --- UI構築 ---
st.title("🎤 日本語 連続母音スキャン ライム抽出ツール")
st.markdown("英単語の自動カタカナ変換や行またぎ検出に対応したライム解析ツールです。")

if not HAS_ALKANA:
    st.caption("💡 ヒント: `pip install alkana` を実行すると、さらに多くの英単語を辞書ベースで高精度にカタカナ変換できます。")

input_mode = st.radio(
    "解析ソースを選択",
    ["テキストを直接テスト入力する", "WebサイトのURLから取得する"],
    horizontal=True,
)

col1, col2, col3 = st.columns([1, 1, 1])
with col1:
    min_len = st.number_input("一致する母音の最小文字数", min_value=2, max_value=8, value=3)
with col2:
    max_compound = st.number_input(
        "複合名詞の最大連続数",
        min_value=1,
        max_value=5,
        value=2,
        help="名詞が3つ以上連続して長くなりすぎる場合、指定数ごとに境界を区切ります",
    )
with col3:
    context_bars = st.slider("前後に表示する小節数（1行ずつ解析時）", min_value=0, max_value=5, value=2)

opt_col1, opt_col2, opt_col3, opt_col4 = st.columns(4)
with opt_col1:
    cross_lines = st.checkbox(
        "改行をまたいで（複数行まとめて）解析する",
        value=True,
        help="ONにすると1行目と2行目など行をまたいだ脚韻・頭韻も検出します",
    )
with opt_col2:
    split_comma_space = st.checkbox(
        "読点「、」や空白でも区切る",
        value=True,
        help="句点（。）だけでなく読点（、）やスペースでも小節を細かく区切ります",
    )
with opt_col3:
    compress_long = st.checkbox(
        "伸ばし棒（長音）の有無を許容",
        value=True,
        help="ダンボールとキャンドルのように長音の有無で母音数がズレる韻を一致させます",
    )
with opt_col4:
    ignore_n_tsu = st.checkbox(
        "「ン」「ッ」の有無を許容",
        value=False,
        help="マントとアートのように撥音・促音を無視して一致させます",
    )

bars = []
if input_mode == "テキストを直接テスト入力する":
    default_text = (
        "お前は他人の幸せとかエネミーで我慢ならないはずさ\n"
        "俺は何でも知ってんだ\n"
        "Don't happy like yuppie のフレネミーのカルチャー\n"
        "経験人数とガイガーカウンターで人を量るオタクのたかる冷たいジパング\n"
        "ファーストテイクとカースト制度"
    )
    sample_text = st.text_area("解析したい歌詞や文章を入力してください", value=default_text, height=150)
    if st.button("🔍 韻を解析する", type="primary", use_container_width=True):
        raw_lines = []
        split_pattern = r'(?<=[。！？!?、,])|[ \u3000\t]+' if split_comma_space else r'(?<=[。！？!?])'
        for line in sample_text.splitlines():
            for part in re.split(split_pattern, line):
                if part.strip():
                    raw_lines.append(part.strip())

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
                    raw_lines = fetch_site_bars(url, split_by_comma_space=split_comma_space)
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

if bars:
    t = get_tokenizer()
    hit_count = 0

    for bar_idx, bar in enumerate(bars):
        groups = analyze_bar_continuous_rhymes(
            bar,
            t,
            min_len,
            compress_long=compress_long,
            ignore_n_tsu=ignore_n_tsu,
            max_compound_nouns=max_compound,
            inter_line_priority=cross_lines,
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

            tags = []
            for g_idx, g in enumerate(groups):
                c = UNDERLINE_COLORS[g_idx % len(UNDERLINE_COLORS)]
                seen_labels = []
                for occ in g['occurrences']:
                    label = format_word_with_reading(occ['surface'], occ['reading'])
                    if label not in seen_labels:
                        seen_labels.append(label)
                words_str = " / ".join(seen_labels)
                spaced_vowels = " ".join(list(g["vowels"]))
                line_badge = f" (L{'・L'.join(map(str, g['lines']))})" if len(g.get('lines', [])) >= 2 else ""
                tag_html = (
                    f'<span class="rhyme-tag" style="background-color: {c};">'
                    f'【{spaced_vowels}】{line_badge} {html.escape(words_str)}</span>'
                )
                tags.append(tag_html)

            tags_joined = "".join(tags)
            html_lines.append(f'<div style="margin-top: 8px;">{tags_joined}</div>')

            body_joined = "".join(html_lines)
            full_block = f'<div class="context-box">{body_joined}</div>'
            st.markdown(full_block, unsafe_allow_html=True)

    if hit_count == 0:
        st.info("条件に一致する韻が見つかりませんでした。最小文字数を「2」に下げたり、許容オプションをONにして試してみてください。")
