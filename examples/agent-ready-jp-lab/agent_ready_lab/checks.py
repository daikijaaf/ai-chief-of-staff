"""Diagnosis checks: definitions, weights and scoring logic.

Every check returns an ItemResult with a status:

- ``pass``    -- the full weight is earned
- ``partial`` -- a documented fraction of the weight is earned
- ``fail``    -- nothing is earned
- ``unknown`` -- 判定不能: the evidence needed is not available from a
  static fetch (for example a page with no form cannot be judged on
  form labelling). Unknown items are excluded from the denominator;
  no points are ever guessed.

Weights are public (README, docs/generated) and sum to 100: 60 points
of general agent-readiness and 40 points of Japanese-specific checks.
The total score is ``round(100 * earned / applicable_weight)``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .fetch import FetchResult
from .parse import Page
from .tokens import estimate_tokens, kana_ratio

PASS, PARTIAL, FAIL, UNKNOWN = "pass", "partial", "fail", "unknown"


@dataclass
class ItemResult:
    id: str
    name: str
    category: str  # "general" | "japanese"
    weight: int
    status: str
    fraction: float | None  # None when unknown
    detail: str = ""
    feedback: str = ""

    @property
    def points(self) -> float:
        if self.fraction is None:
            return 0.0
        return round(self.weight * self.fraction, 2)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "weight": self.weight,
            "status": self.status,
            "fraction": self.fraction,
            "points": self.points,
            "detail": self.detail,
            "feedback": self.feedback,
        }


def _status_for(fraction: float) -> str:
    if fraction >= 0.99:
        return PASS
    if fraction <= 0.0:
        return FAIL
    return PARTIAL


# ---------------------------------------------------------------------------
# robots.txt
# ---------------------------------------------------------------------------

AI_BOTS = [
    "GPTBot",
    "ChatGPT-User",
    "OAI-SearchBot",
    "ClaudeBot",
    "Claude-User",
    "anthropic-ai",
    "Google-Extended",
    "PerplexityBot",
    "CCBot",
    "Meta-ExternalAgent",
    "Applebot-Extended",
    "cohere-ai",
    "Amazonbot",
    "Bytespider",
]


def parse_robots(text: str):
    """Parse robots.txt into [(agents, [(kind, path), ...]), ...]."""
    groups = []
    agents: list[str] = []
    rules: list[tuple[str, str]] = []
    seen_rule = False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if seen_rule:
                groups.append((agents, rules))
                agents, rules, seen_rule = [], [], False
            agents.append(value)
        elif key in ("allow", "disallow"):
            seen_rule = True
            rules.append((key, value))
    if agents:
        groups.append((agents, rules))
    return groups


def _bot_blocked(groups, bot: str, path: str = "/") -> bool:
    """True if *bot* is disallowed from *path* by the parsed groups."""
    chosen = None
    for agents, rules in groups:
        if any(a.lower() == bot.lower() for a in agents):
            chosen = rules
            break
    if chosen is None:
        for agents, rules in groups:
            if any(a == "*" for a in agents):
                chosen = rules
                break
    if not chosen:
        return False
    best_len = -1
    blocked = False
    for kind, rule_path in chosen:
        if rule_path == "":
            continue
        if path.startswith(rule_path) and len(rule_path) >= best_len:
            if len(rule_path) > best_len or kind == "allow":
                best_len = len(rule_path)
                blocked = kind == "disallow"
    return blocked


# ---------------------------------------------------------------------------
# Individual checks. Each takes a Ctx and returns an ItemResult.
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    page: Page
    main: FetchResult
    robots: FetchResult
    llms: FetchResult
    sitemap: str  # "found" | "absent" | "unknown"
    sitemap_detail: str = ""
    extra: dict = field(default_factory=dict)


def check_llms_txt(ctx: Ctx) -> ItemResult:
    r = ctx.llms
    if r.error or r.status is None:
        return ItemResult("G1", "llms.txt の有無", "general", 8, UNKNOWN, None,
                          f"llms.txt を取得できませんでした（{r.error or '応答なし'}）",
                          "取得エラーのため判定できませんでした。")
    body = r.text.strip()
    looks_html = body[:200].lower().startswith("<!doctype") or "<html" in body[:200].lower()
    if r.ok and len(body) >= 50 and not looks_html:
        return ItemResult("G1", "llms.txt の有無", "general", 8, PASS, 1.0,
                          f"/llms.txt が存在します（{len(body)} 文字）",
                          "llms.txt が用意されています。内容が主要ページを網羅しているか定期的に見直してください。")
    if r.ok:
        return ItemResult("G1", "llms.txt の有無", "general", 8, PARTIAL, 0.3,
                          "/llms.txt は応答しますが、中身が短いか HTML のようです",
                          "llms.txt にはサイト概要と主要ページへのリンクをテキストで書いてください。")
    if r.status == 404:
        return ItemResult("G1", "llms.txt の有無", "general", 8, FAIL, 0.0,
                          "/llms.txt がありません（404）",
                          "llms.txt を置くと、エージェントがサイト構造を最初に把握できます。このリポジトリの generate 機能で下書きを作れます。")
    return ItemResult("G1", "llms.txt の有無", "general", 8, UNKNOWN, None,
                      f"/llms.txt の応答が HTTP {r.status} でした",
                      "取得結果が不確定なため判定できませんでした。")


def check_robots_ai(ctx: Ctx) -> ItemResult:
    r = ctx.robots
    if r.error or r.status is None:
        return ItemResult("G2", "robots.txt の AI クローラー方針", "general", 8, UNKNOWN, None,
                          f"robots.txt を取得できませんでした（{r.error or '応答なし'}）",
                          "取得エラーのため判定できませんでした。")
    if r.status == 404:
        return ItemResult("G2", "robots.txt の AI クローラー方針", "general", 8, PARTIAL, 0.5,
                          "robots.txt がありません。AI クローラーは拒否されていませんが、方針の明示もありません",
                          "robots.txt に AI クローラー（GPTBot、ClaudeBot 等）への方針を明記すると、意図しない拒否や無制限な取得を避けられます。")
    groups = parse_robots(r.text)
    blocked = [b for b in AI_BOTS if _bot_blocked(groups, b)]
    allowed = len(AI_BOTS) - len(blocked)
    frac = allowed / len(AI_BOTS)
    detail = f"AI クローラー {len(AI_BOTS)} 種中 {allowed} 種がトップページを取得可能"
    if blocked:
        detail += f"。拒否されているもの: {', '.join(blocked)}"
    fb = ("主要な AI クローラーが拒否されていません。" if frac == 1.0 else
          "一部の AI クローラーが拒否されています。エージェント経由の流入を取りたいページでは許可を検討してください。" if frac > 0 else
          "主要な AI クローラーが全て拒否されています。エージェントはこのサイトの内容を取得できません。")
    return ItemResult("G2", "robots.txt の AI クローラー方針", "general", 8,
                      _status_for(frac), frac, detail, fb)


def check_structured_data(ctx: Ctx) -> ItemResult:
    blocks = ctx.page.ld_json_blocks
    valid = 0
    for raw in blocks:
        try:
            json.loads(raw)
            valid += 1
        except (ValueError, TypeError):
            pass
    types = sorted(set(ctx.page.ld_json_types))
    if valid:
        return ItemResult("G3", "構造化データ（JSON-LD 等）", "general", 7, PASS, 1.0,
                          f"JSON-LD が {valid} 件あり、型は {', '.join(types) if types else '（@type なし）'}",
                          "構造化データがあります。商品・料金・営業時間など、エージェントが判断に使う事実を型付きで増やすとさらに有効です。")
    if blocks:
        return ItemResult("G3", "構造化データ（JSON-LD 等）", "general", 7, PARTIAL, 0.4,
                          f"JSON-LD ブロックは {len(blocks)} 件ありますが JSON として解釈できません",
                          "JSON-LD の構文エラーを直してください。壊れた構造化データは無いものとして扱われます。")
    if ctx.page.has_microdata:
        return ItemResult("G3", "構造化データ（JSON-LD 等）", "general", 7, PARTIAL, 0.5,
                          "microdata はありますが JSON-LD はありません",
                          "JSON-LD 形式でも併記すると、エージェント側のパーサが拾いやすくなります。")
    return ItemResult("G3", "構造化データ（JSON-LD 等）", "general", 7, FAIL, 0.0,
                      "構造化データが見つかりません",
                      "Organization、Product、FAQPage など、ページの事実を JSON-LD で書くと、エージェントが推測ではなくデータとして読めます。")


def check_semantic_html(ctx: Ctx) -> ItemResult:
    p = ctx.page
    h1s = [t for lv, t in p.headings if lv == 1]
    sub_h1 = 1.0 if len(h1s) == 1 else (0.7 if len(h1s) > 1 else 0.0)
    if not p.headings:
        sub_order = 0.0
    else:
        skips = 0
        prev = 0
        for lv, _ in p.headings:
            if prev and lv > prev + 1:
                skips += 1
            prev = lv
        sub_order = 1.0 if skips == 0 else 0.5
    core_landmarks = {"header", "nav", "main", "footer"}
    found = {lm for lm in core_landmarks if lm in p.landmarks or f"role:{lm}" in p.landmarks
             or (lm == "header" and "role:banner" in p.landmarks)
             or (lm == "nav" and "role:navigation" in p.landmarks)
             or (lm == "footer" and "role:contentinfo" in p.landmarks)}
    sub_land = len(found) / len(core_landmarks)
    if p.images:
        with_alt = sum(1 for _, alt in p.images if alt is not None)
        sub_alt = with_alt / len(p.images)
        alt_note = f"画像 {len(p.images)} 件中 alt 属性あり {with_alt} 件"
    else:
        sub_alt = 1.0
        alt_note = "画像なし"
    frac = (sub_h1 + sub_order + sub_land + sub_alt) / 4
    detail = (f"h1 は {len(h1s)} 件、見出し階層の飛び {'あり' if sub_order < 1 else 'なし'}、"
              f"ランドマーク {len(found)}/4（{', '.join(sorted(found)) or 'なし'}）、{alt_note}")
    fb = ("見出しとランドマークの構造が素直で、エージェントが本文の区切りを追えます。" if frac >= 0.99 else
          "見出し構造・ランドマーク・alt のいずれかに欠けがあります。h1 は 1 件にし、header/nav/main/footer を要素で書き、画像には alt を付けてください。")
    return ItemResult("G4", "セマンティック HTML（見出し・ランドマーク・alt）", "general", 8,
                      _status_for(frac), round(frac, 3), detail, fb)


def check_meta_ogp(ctx: Ctx) -> ItemResult:
    meta = ctx.page.meta
    desc = meta.get("description", "").strip()
    frac = 0.0
    parts = []
    if len(desc) >= 30:
        frac += 0.5
        parts.append("meta description あり")
    elif desc:
        frac += 0.25
        parts.append("meta description は短い")
    else:
        parts.append("meta description なし")
    if meta.get("og:title"):
        frac += 0.2
        parts.append("og:title あり")
    if meta.get("og:description"):
        frac += 0.2
        parts.append("og:description あり")
    if meta.get("og:image") or meta.get("twitter:card"):
        frac += 0.1
        parts.append("og:image / twitter:card あり")
    fb = ("ページの要約がメタ情報として揃っています。" if frac >= 0.99 else
          "meta description と OGP を揃えてください。エージェントはこの要約をページの代表として使います。")
    return ItemResult("G5", "meta description / OGP", "general", 5,
                      _status_for(frac), round(frac, 3), "、".join(parts), fb)


def check_sitemap(ctx: Ctx) -> ItemResult:
    if ctx.sitemap == "found":
        return ItemResult("G6", "サイトマップ", "general", 4, PASS, 1.0,
                          ctx.sitemap_detail or "サイトマップが取得できます",
                          "サイトマップがあります。主要ページの追加・削除に合わせて更新してください。")
    if ctx.sitemap == "absent":
        return ItemResult("G6", "サイトマップ", "general", 4, FAIL, 0.0,
                          ctx.sitemap_detail or "サイトマップが見つかりません",
                          "sitemap.xml を置き、robots.txt に Sitemap: 行を書くと、エージェントが全ページを列挙できます。")
    return ItemResult("G6", "サイトマップ", "general", 4, UNKNOWN, None,
                      ctx.sitemap_detail or "サイトマップの取得に失敗しました",
                      "取得エラーのため判定できませんでした。")


_EXCLUDED_FIELD_TYPES = {"hidden", "submit", "button", "reset", "image"}
_PERSONAL_HINT = re.compile(
    r"(name|mail|tel|phone|address|zip|postal|氏名|名前|住所|電話|郵便)", re.IGNORECASE)


def _user_fields(ctx: Ctx):
    return [f for f in ctx.page.all_fields if f.type not in _EXCLUDED_FIELD_TYPES]


def _has_label(f) -> bool:
    return bool(f.label_text or f.wrapped_in_label or f.aria_label or f.aria_labelledby)


def check_form_labels(ctx: Ctx) -> ItemResult:
    fields = _user_fields(ctx)
    if not fields:
        return ItemResult("G7", "フォームの label と autocomplete", "general", 6, UNKNOWN, None,
                          "このページにフォーム項目がありません",
                          "フォームが無いページでは判定できません。")
    label_rate = sum(1 for f in fields if _has_label(f)) / len(fields)
    personal = [f for f in fields
                if f.type in ("email", "tel") or f.autocomplete
                or _PERSONAL_HINT.search(f"{f.name} {f.id} {f.label_text} {f.placeholder}")]
    if personal:
        ac_rate = sum(1 for f in personal if f.autocomplete) / len(personal)
        frac = 0.6 * label_rate + 0.4 * ac_rate
        detail = (f"項目 {len(fields)} 件中 label あり {round(label_rate * len(fields))} 件、"
                  f"個人情報系 {len(personal)} 件中 autocomplete あり {round(ac_rate * len(personal))} 件")
    else:
        frac = label_rate
        detail = f"項目 {len(fields)} 件中 label あり {round(label_rate * len(fields))} 件（autocomplete 対象の項目なし）"
    fb = ("フォーム項目に label と autocomplete が付いています。" if frac >= 0.99 else
          "label の無い項目はエージェントが意味を推測するしかありません。全項目に label を付け、氏名・メール・電話・住所には autocomplete を付けてください。")
    return ItemResult("G7", "フォームの label と autocomplete", "general", 6,
                      _status_for(frac), round(frac, 3), detail, fb)


def check_captcha(ctx: Ctx) -> ItemResult:
    markers = ctx.page.captcha_markers
    if markers:
        return ItemResult("G8", "CAPTCHA の存在（一般）", "general", 4, FAIL, 0.0,
                          f"CAPTCHA の痕跡があります: {', '.join(markers)}",
                          "CAPTCHA は人間向けの障壁で、正規のエージェントも止めます。API やエージェント向け経路の併設を検討してください。")
    return ItemResult("G8", "CAPTCHA の存在（一般）", "general", 4, PASS, 1.0,
                      "初期 HTML に CAPTCHA の痕跡はありません",
                      "このページ自体には CAPTCHA の障壁はありません（送信先までは見ていません）。")


def check_content_in_html(ctx: Ctx) -> ItemResult:
    n = len(ctx.page.text)
    if n >= 2000:
        frac = 1.0
    elif n >= 800:
        frac = 0.7
    elif n >= 300:
        frac = 0.45
    elif n >= 80:
        frac = 0.2
    else:
        frac = 0.0
    detail = f"初期 HTML から抽出できた本文テキストは {n} 文字です"
    fb = ("本文が初期 HTML に含まれており、JS を実行しないエージェントでも読めます。" if frac >= 0.99 else
          "初期 HTML の本文が少なく、JavaScript の実行が前提のページに見えます。サーバー側で本文を HTML に含める（SSR/静的化）と、エージェントがそのまま読めます。")
    return ItemResult("G9", "初期 HTML に本文が含まれるか（JS 必須度）", "general", 5,
                      _status_for(frac), frac, detail, fb)


def token_efficiency(ctx: Ctx) -> tuple[float, int, int]:
    html_tokens = estimate_tokens(ctx.main.text)
    text_tokens = estimate_tokens(ctx.page.text)
    if text_tokens < 10:
        return float("inf"), html_tokens, text_tokens
    return html_tokens / text_tokens, html_tokens, text_tokens


def check_token_efficiency(ctx: Ctx) -> ItemResult:
    ratio, html_tokens, text_tokens = token_efficiency(ctx)
    if ratio == float("inf"):
        return ItemResult("G10", "トークン効率（agent tax の代理指標）", "general", 5, FAIL, 0.0,
                          f"本文の推定トークン数が {text_tokens} しかなく、効率を計算できません（HTML 全体は約 {html_tokens} トークン）",
                          "本文が HTML にほぼ含まれていません。まず本文を初期 HTML に含めてください。")
    if ratio <= 3:
        frac = 1.0
    elif ratio <= 6:
        frac = 0.7
    elif ratio <= 10:
        frac = 0.45
    elif ratio <= 20:
        frac = 0.2
    else:
        frac = 0.05
    detail = (f"HTML 全体 約{html_tokens} トークン ÷ 抽出本文 約{text_tokens} トークン = {ratio:.1f} 倍"
              "（算出方法: CJK 1 文字 = 1 トークン、その他の連続文字は 4 文字 = 1 トークンとする概算。"
              "エージェントが本文を読むために支払うオーバーヘッドの代理指標）")
    fb = ("本文に対するオーバーヘッドが小さい構成です。" if frac >= 0.99 else
          "本文に比べて HTML 全体が大きく、エージェントは読む量の割に費用がかかります。不要なスクリプトや重複マークアップの削減、本文の静的化が効きます。")
    return ItemResult("G10", "トークン効率（agent tax の代理指標）", "general", 5,
                      _status_for(frac), frac, detail, fb)


# ---------------------------------------------------------------------------
# Japanese-specific checks
# ---------------------------------------------------------------------------


def _is_japanese_page(ctx: Ctx) -> bool:
    return kana_ratio(ctx.page.text) >= 0.02


def check_lang_ja(ctx: Ctx) -> ItemResult:
    if not _is_japanese_page(ctx):
        return ItemResult("J1", "lang=\"ja\" 宣言", "japanese", 5, UNKNOWN, None,
                          "本文が日本語中心ではないため、この項目は判定しません",
                          "日本語ページでないため判定対象外です。")
    lang = ctx.page.html_lang.strip().lower()
    if lang.startswith("ja"):
        return ItemResult("J1", "lang=\"ja\" 宣言", "japanese", 5, PASS, 1.0,
                          f"<html lang=\"{ctx.page.html_lang}\"> が宣言されています",
                          "言語宣言があります。")
    if not lang:
        return ItemResult("J1", "lang=\"ja\" 宣言", "japanese", 5, FAIL, 0.0,
                          "html 要素に lang 属性がありません。本文は日本語です",
                          "<html lang=\"ja\"> を付けると、エージェントが言語を誤認しません。")
    return ItemResult("J1", "lang=\"ja\" 宣言", "japanese", 5, PARTIAL, 0.2,
                      f"lang は \"{ctx.page.html_lang}\" ですが本文は日本語です",
                      "本文の言語と lang 宣言が一致していません。lang=\"ja\" に直してください。")


def check_charset(ctx: Ctx) -> ItemResult:
    declared = (ctx.main.declared_charset or "").strip().lower()
    codec = ctx.main.used_codec
    if declared in ("utf-8", "utf8"):
        frac, note = 1.0, "UTF-8 が宣言されています"
    elif declared in ("shift_jis", "shift-jis", "sjis", "windows-31j", "euc-jp", "iso-2022-jp"):
        frac, note = 0.3, f"文字コードは {declared}（レガシー）です"
    elif not declared:
        frac, note = 0.5, "文字コードの宣言が見つかりません"
    else:
        frac, note = 0.6, f"文字コードは {declared} です"
    fb = ("文字コードは UTF-8 で、エージェントがそのまま読めます。" if frac == 1.0 else
          f"{note}。UTF-8 に統一すると、エージェント側の文字化けと誤読が減ります（この診断では {codec} で解釈しました）。")
    return ItemResult("J2", "文字コード（UTF-8 か）", "japanese", 5,
                      _status_for(frac), frac, note + f"（解釈コーデック: {codec}）", fb)


_NAME_HINT = re.compile(r"(氏名|名前|お名前|フルネーム|(^|[^a-z])name)", re.IGNORECASE)
_FURIGANA_HINT = re.compile(r"(ふりがな|フリガナ|furigana|kana|カナ)", re.IGNORECASE)
_POSTAL_HINT = re.compile(r"(郵便|〒|zip|postal)", re.IGNORECASE)
_ADDRESS_HINT = re.compile(r"(住所|address|都道府県)", re.IGNORECASE)
_PREFECTURES = ["北海道", "青森", "岩手", "宮城", "秋田", "山形", "福島", "茨城", "栃木", "群馬",
                "埼玉", "千葉", "東京", "神奈川", "新潟", "富山", "石川", "福井", "山梨", "長野",
                "岐阜", "静岡", "愛知", "三重", "滋賀", "京都", "大阪", "兵庫", "奈良", "和歌山",
                "鳥取", "島根", "岡山", "広島", "山口", "徳島", "香川", "愛媛", "高知", "福岡",
                "佐賀", "長崎", "熊本", "大分", "宮崎", "鹿児島", "沖縄"]


def _field_text(f) -> str:
    return f"{f.name} {f.id} {f.label_text} {f.placeholder}"


def check_jp_forms(ctx: Ctx) -> ItemResult:
    fields = _user_fields(ctx)
    if not fields:
        return ItemResult("J3", "フォームの日本語特有の障壁", "japanese", 10, UNKNOWN, None,
                          "このページにフォーム項目がありません",
                          "フォームが無いページでは判定できません。")
    subs: list[tuple[str, bool]] = []  # (sub-check name, passed) -- applicable only
    notes: list[str] = []

    name_fields = [f for f in fields if _NAME_HINT.search(_field_text(f))
                   and not _FURIGANA_HINT.search(_field_text(f))]
    if name_fields:
        furi = [f for f in fields if _FURIGANA_HINT.search(_field_text(f))]
        subs.append(("ふりがな欄", bool(furi)))
        notes.append("ふりがな欄" + ("あり" if furi else "なし（氏名欄はある）"))

    postal = [f for f in fields if _POSTAL_HINT.search(_field_text(f))]
    address = [f for f in fields if _ADDRESS_HINT.search(_field_text(f))]
    if postal or address:
        ok = False
        if len(postal) >= 2:
            ok = True
            notes.append("郵便番号は分割入力")
        elif postal:
            f0 = postal[0]
            ok = f0.inputmode == "numeric" or bool(f0.pattern) or f0.maxlength in ("7", "8", "9")
            notes.append("郵便番号欄の数値入力指定" + ("あり" if ok else "なし"))
        subs.append(("郵便番号の構造", ok))

        pref_select = None
        for f in fields:
            if f.tag == "select" and sum(1 for o in f.options if any(p in o for p in _PREFECTURES)) >= 10:
                pref_select = f
        ok_pref = bool(pref_select) or any("都道府県" in _field_text(f) or "pref" in _field_text(f).lower()
                                           for f in fields)
        subs.append(("都道府県の構造化", ok_pref))
        notes.append("都道府県は" + ("選択式（構造化）" if pref_select else "専用欄あり" if ok_pref else "自由入力または不在"))

    tel = [f for f in fields if f.type == "tel" or re.search(r"(tel|phone|電話)", _field_text(f), re.IGNORECASE)]
    email = [f for f in fields if f.type == "email" or re.search(r"(e-?mail|メール)", _field_text(f), re.IGNORECASE)]
    if tel or email:
        ok = any(f.inputmode in ("numeric", "tel", "email") or f.pattern for f in tel) \
            or any(f.type == "email" or f.inputmode == "email" for f in email)
        subs.append(("全角/半角の入力制約の指定", ok))
        notes.append("inputmode / pattern / type=email による入力制約" + ("あり" if ok else "なし"))

    if not subs:
        return ItemResult("J3", "フォームの日本語特有の障壁", "japanese", 10, UNKNOWN, None,
                          "フォームはありますが、氏名・住所・電話など日本語特有の判定対象になる項目がありません",
                          "検索欄だけのフォームなどでは判定できません。")
    frac = sum(1 for _, ok in subs if ok) / len(subs)
    detail = "、".join(notes)
    fb = ("日本語フォームの要点（ふりがな、郵便番号、都道府県、入力制約）が揃っています。" if frac >= 0.99 else
          "日本語のフォームでエージェントが詰まりやすい点が残っています。ふりがな欄の分離、郵便番号への inputmode=\"numeric\"、"
          "都道府県の選択式、電話・メールへの入力制約の指定が有効です。")
    return ItemResult("J3", "フォームの日本語特有の障壁", "japanese", 10,
                      _status_for(frac), round(frac, 3), detail, fb)


_JP_CAPTCHA_PATTERNS = (
    "画像に表示されている文字",
    "画像の文字を入力",
    "ひらがなで入力",
    "文字認証",
    "画像認証",
)


def check_jp_captcha(ctx: Ctx) -> ItemResult:
    haystack = ctx.page.text + "\n" + ctx.main.text
    hits = [pat for pat in _JP_CAPTCHA_PATTERNS if pat in haystack]
    if hits:
        return ItemResult("J4", "日本語 CAPTCHA の不在", "japanese", 4, FAIL, 0.0,
                          f"日本語 CAPTCHA の兆候があります: {', '.join(hits)}",
                          "ひらがな入力などを求める日本語 CAPTCHA は、海外製を含む多くのエージェントが処理できません。")
    return ItemResult("J4", "日本語 CAPTCHA の不在", "japanese", 4, PASS, 1.0,
                      "日本語 CAPTCHA の兆候は見つかりません",
                      "このページには日本語 CAPTCHA の障壁は見当たりません（静的 HTML の範囲）。")


def check_image_text(ctx: Ctx) -> ItemResult:
    m = len(ctx.page.images)
    n = len(ctx.page.text)
    if m == 0:
        return ItemResult("J5", "画像内テキスト依存の低さ", "japanese", 5, PASS, 1.0,
                          "画像がなく、本文はテキストで提供されています",
                          "テキストで読める構成です。")
    per = n / m
    if per >= 500:
        frac = 1.0
    elif per >= 200:
        frac = 0.7
    elif per >= 80:
        frac = 0.45
    elif per >= 30:
        frac = 0.2
    else:
        frac = 0.05
    detail = (f"画像 {m} 件に対して本文テキスト {n} 文字（1 画像あたり {per:.0f} 文字）。"
              "画像の中にしか無い文字はエージェントが読めないため、その依存の強さの代理指標です（兆候であり断定ではありません）")
    fb = ("画像への依存が低く、情報がテキストで届いています。" if frac >= 0.99 else
          "画像の量に対してテキストが少なく、バナーや図の中にだけ書かれた情報が多い可能性があります。重要な文字情報は本文テキストにも併記してください。")
    return ItemResult("J5", "画像内テキスト依存の低さ", "japanese", 5,
                      _status_for(frac), frac, detail, fb)


_DATE_ISO = re.compile(r"\d{4}-\d{2}-\d{2}|\d{4}/\d{1,2}/\d{1,2}")
_DATE_JP = re.compile(r"\d{4}年\d{1,2}月\d{1,2}日")
_DATE_ERA = re.compile(r"(令和|平成|昭和)\s*\d{1,2}年\d{1,2}月\d{1,2}日")
_PHONE = re.compile(r"0\d{1,4}-\d{1,4}-\d{4}|\+81[-\s]?\d{1,4}[-\s]?\d{1,4}[-\s]?\d{4}|0\d{9,10}")
_TIME_TAG = re.compile(r"<time[^>]+datetime\s*=", re.IGNORECASE)
_TEL_LINK = re.compile(r"href\s*=\s*[\"']tel:", re.IGNORECASE)


def check_datetime_readability(ctx: Ctx) -> ItemResult:
    text = ctx.page.text
    iso = len(_DATE_ISO.findall(text))
    jp = len(_DATE_JP.findall(text))
    era = len(_DATE_ERA.findall(text))
    time_tags = len(_TIME_TAG.findall(ctx.main.text))
    phones_text = len(_PHONE.findall(text))
    tel_links = len(_TEL_LINK.findall(ctx.main.text))
    total_dates = iso + jp + era
    parts: list[float] = []
    notes: list[str] = []
    if total_dates:
        friendly = min(total_dates, iso + time_tags)
        parts.append(friendly / total_dates)
        notes.append(f"日付 {total_dates} 件中、機械可読（ISO 形式または time 要素の datetime）{friendly} 件"
                     f"（和暦 {era} 件、和式表記 {jp} 件）")
    total_phones = phones_text + tel_links
    if total_phones:
        intl = len(re.findall(r"\+81", text))
        friendly_p = min(total_phones, tel_links + intl)
        parts.append(friendly_p / total_phones)
        notes.append(f"電話番号 {total_phones} 件中、tel: リンクまたは国際形式 {friendly_p} 件")
    if not parts:
        return ItemResult("J6", "日付・電話番号の機械可読性", "japanese", 6, UNKNOWN, None,
                          "本文に日付・電話番号が見当たらないため判定できません",
                          "対象が無いため判定できません。")
    frac = sum(parts) / len(parts)
    fb = ("日付と電話番号が機械可読な形で書かれています。" if frac >= 0.99 else
          "日付は <time datetime=\"2026-12-07\"> のように ISO 形式を併記し、電話番号は tel: リンクか +81 形式にすると、"
          "エージェントが和暦や表記ゆれで誤読しません。")
    return ItemResult("J6", "日付・電話番号の機械可読性", "japanese", 6,
                      _status_for(frac), round(frac, 3), "、".join(notes), fb)


_COMMERCE_HINTS = ("カート", "ショッピング", "購入する", "お買い物", "checkout", "add-to-cart",
                   "shopping-cart", "商品一覧")
_COMMERCE_TYPES = {"Product", "Offer", "OnlineStore", "Store", "ProductGroup"}


def check_commerce_pages(ctx: Ctx) -> ItemResult:
    text = ctx.page.text
    is_commerce = any(h in text or h in ctx.main.text for h in _COMMERCE_HINTS) \
        or bool(_COMMERCE_TYPES & set(ctx.page.ld_json_types))
    if not is_commerce:
        return ItemResult("J7", "日本 EC 必須ページへの導線（特商法等）", "japanese", 5, UNKNOWN, None,
                          "コマースサイトの兆候がないため、この項目は判定しません",
                          "EC サイトでないため判定対象外です。")
    link_blob = "\n".join(f"{href} {label}" for href, label in ctx.page.links)
    has_tokushoho = "特定商取引法" in link_blob or "特商法" in link_blob
    has_privacy = "プライバシーポリシー" in link_blob or "プライバシー" in link_blob
    has_contact = "お問い合わせ" in link_blob or "contact" in link_blob.lower()
    has_returns = "返品" in link_blob or "返金" in link_blob
    frac = (0.5 if has_tokushoho else 0.0) + (0.2 if has_privacy else 0.0) \
        + (0.2 if has_contact else 0.0) + (0.1 if has_returns else 0.0)
    found = [name for name, ok in (("特定商取引法", has_tokushoho), ("プライバシーポリシー", has_privacy),
                                   ("お問い合わせ", has_contact), ("返品・返金", has_returns)) if ok]
    detail = f"EC 必須ページへのリンク: {', '.join(found) if found else '見当たらない'}"
    fb = ("特商法などの必須ページへトップから辿れます。" if has_tokushoho and frac >= 0.99 else
          "特定商取引法に基づく表記のページへのリンクをトップページから辿れる場所に置いてください。"
          "エージェントは購入前にこのページで販売条件を確認します。")
    return ItemResult("J7", "日本 EC 必須ページへの導線（特商法等）", "japanese", 5,
                      _status_for(frac), round(frac, 3), detail, fb)


ALL_CHECKS = [
    check_llms_txt,
    check_robots_ai,
    check_structured_data,
    check_semantic_html,
    check_meta_ogp,
    check_sitemap,
    check_form_labels,
    check_captcha,
    check_content_in_html,
    check_token_efficiency,
    check_lang_ja,
    check_charset,
    check_jp_forms,
    check_jp_captcha,
    check_image_text,
    check_datetime_readability,
    check_commerce_pages,
]

TOTAL_WEIGHT = sum(
    {"G1": 8, "G2": 8, "G3": 7, "G4": 8, "G5": 5, "G6": 4, "G7": 6, "G8": 4, "G9": 5, "G10": 5,
     "J1": 5, "J2": 5, "J3": 10, "J4": 4, "J5": 5, "J6": 6, "J7": 5}.values()
)
