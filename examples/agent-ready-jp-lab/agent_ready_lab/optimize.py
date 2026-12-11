"""Optimization: mechanically fix what a static edit can fix.

The diagnosis (checks.py) says what is wrong; this module produces the
other half of an Ora-style service: a corrected copy of the page plus
an auditable list of what was changed, what the installation pack
covers, and what still needs a human.

Ground rules (also stated in the README):

- Insertions and attribute additions only. Existing elements are never
  deleted, reordered or rewritten, and visible body text is never
  changed, so the fixed page renders like the original.
- Every fix is recorded as a Change with the check it addresses and a
  ``draft`` flag when the inserted content is inferred (meta
  description, alt text, labels): inferred content is a draft that a
  human must review before publishing.
- What a static edit cannot reach (CAPTCHA removal, server-side
  rendering, robots.txt policy, form redesign) is never faked: it is
  reported separately as 手作業が必要な項目 with a reason.
- The before/after effect is measured by re-running the same 17
  checks on the fixed HTML under the same external conditions
  (robots.txt / llms.txt / sitemap as fetched), plus a third scenario
  that also applies the installation pack, labelled as a simulation.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

from . import checks
from .fetch import FetchResult, fetch, sibling_url
from .generate import _site_name, build_llms_draft
from .parse import Page, parse_html
from .score import Report, probe_sitemap
from .tokens import kana_ratio

# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


@dataclass
class Change:
    item: str  # check id this fix addresses, e.g. "J1"
    kind: str  # 属性追加 / 要素挿入 / 属性値変更 / 宣言書き換え
    target: str  # what was edited, in words
    detail: str  # what was done
    draft: bool = False  # True when the inserted content is inferred
    examples: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"item": self.item, "kind": self.kind, "target": self.target,
                "detail": self.detail, "draft": self.draft,
                "examples": self.examples}


@dataclass
class ManualItem:
    item: str
    name: str
    reason: str

    def to_dict(self) -> dict:
        return {"item": self.item, "name": self.name, "reason": self.reason}


@dataclass
class OptimizeResult:
    html: str
    changes: list
    manual: list  # filled in by the caller once the after-diagnosis exists
    review: list  # strings: things a human should look at (not auto-fixed)
    converted_from: str = ""  # legacy charset the output was converted from
    declaration_added: bool = False  # a charset declaration was inserted

    @property
    def result_charset(self) -> str:
        return "utf-8"

    def to_dict(self) -> dict:
        return {"changes": [c.to_dict() for c in self.changes],
                "manual": [m.to_dict() for m in self.manual],
                "review": self.review,
                "converted_from": self.converted_from,
                "declaration_added": self.declaration_added}


# ---------------------------------------------------------------------------
# Source-level editor: locate tags and text runs, then splice insertions.
# ---------------------------------------------------------------------------

_VOID = {"meta", "link", "img", "input", "br", "hr", "source", "wbr",
         "area", "base", "col", "embed", "track", "param"}
_NO_TEXT_RUN = {"script", "style", "textarea"}


@dataclass
class _Tag:
    start: int
    raw: str
    attrs: dict
    stack: tuple = ()

    @property
    def end(self) -> int:
        return self.start + len(self.raw)


@dataclass
class _TextRun:
    start: int
    end: int
    text: str  # decoded, stripped
    stack: tuple = ()
    consumed: bool = False


class _Editor(HTMLParser):
    """Collect positions of everything the fixes need, in document order."""

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=False)
        self.source = source
        self._line_starts = [0] + [m.end() for m in re.finditer("\n", source)]
        self.stack: list[str] = []
        self.html_tag: _Tag | None = None
        self.head_open_end: int | None = None
        self.head_close_start: int | None = None
        self.title_close_end: int | None = None
        self.body_close_start: int | None = None
        self.meta_tags: list[_Tag] = []
        self.fields: list[dict] = []  # {tag:_Tag, end:int, stack:tuple, run:_TextRun|None}
        self.images: list[dict] = []  # {tag:_Tag, last_heading:str}
        self.ids: set[str] = set()
        self._form_depth = 0
        self._run: dict | None = None
        self.last_run: _TextRun | None = None
        self._last_heading = ""
        self._heading_parts: list | None = None
        self._pending_field: dict | None = None  # select/textarea awaiting its end tag

    # -- positions ----------------------------------------------------
    def _abs(self) -> int:
        line, col = self.getpos()
        return self._line_starts[line - 1] + col

    def _flush_run(self) -> None:
        if self._run is not None:
            text = " ".join("".join(self._run["parts"]).split())
            if text:
                self.last_run = _TextRun(self._run["start"], self._run["end"],
                                         text, self._run["stack"])
            self._run = None

    def _extend_run(self, start: int, raw_len: int, text: str) -> None:
        if any(t in _NO_TEXT_RUN for t in self.stack):
            self._flush_run()
            return
        if self._run is not None and self._run["end"] == start:
            self._run["end"] = start + raw_len
            self._run["parts"].append(text)
        else:
            self._flush_run()
            self._run = {"start": start, "end": start + raw_len,
                         "parts": [text], "stack": tuple(self.stack)}

    # -- parser events --------------------------------------------------
    def handle_data(self, data):
        start = self._abs()
        self._extend_run(start, len(data), data)
        if self._heading_parts is not None:
            self._heading_parts.append(data)

    def handle_entityref(self, name):
        start = self._abs()
        raw = f"&{name};"
        self._extend_run(start, len(raw), unescape(raw))
        if self._heading_parts is not None:
            self._heading_parts.append(unescape(raw))

    def handle_charref(self, name):
        start = self._abs()
        raw = f"&#{name};"
        self._extend_run(start, len(raw), unescape(raw))
        if self._heading_parts is not None:
            self._heading_parts.append(unescape(raw))

    def _attrs(self, attrs) -> dict:
        return {k.lower(): (v or "") for k, v in attrs}

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs, self_closing=False)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs, self_closing=True)

    def _start(self, tag, attrs, self_closing: bool):
        self._flush_run()
        a = self._attrs(attrs)
        start = self._abs()
        raw = self.get_starttag_text() or ""
        t = _Tag(start, raw, a, tuple(self.stack))
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "html" and self.html_tag is None:
            self.html_tag = t
        elif tag == "head":
            self.head_open_end = t.end
        elif tag == "meta":
            self.meta_tags.append(t)
        elif tag == "form":
            self._form_depth += 1
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading_parts = []
        if tag in ("input", "select", "textarea") and self._form_depth > 0:
            rec = {"tag": t, "end": t.end, "stack": tuple(self.stack),
                   "run": self.last_run, "name": tag}
            self.fields.append(rec)
            if tag in ("select", "textarea") and not self_closing:
                self._pending_field = rec
        elif tag == "img":
            self.images.append({"tag": t, "last_heading": self._last_heading})
        if not self_closing and tag not in _VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        self._flush_run()
        start = self._abs()
        gt = self.source.find(">", start)
        end = gt + 1 if gt >= 0 else len(self.source)
        if tag == "head":
            self.head_close_start = start
        elif tag == "title":
            self.title_close_end = end
        elif tag == "body":
            self.body_close_start = start
        elif tag == "form":
            self._form_depth = max(0, self._form_depth - 1)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading_parts is not None:
            self._last_heading = " ".join("".join(self._heading_parts).split())
            self._heading_parts = None
        if self._pending_field is not None and tag == self._pending_field["name"]:
            self._pending_field["end"] = end
            self._pending_field = None
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()


def _apply_edits(source: str, edits: list) -> str:
    """Apply (start, end, replacement, seq) splices back to front."""
    out = source
    for start, end, replacement, _seq in sorted(edits, key=lambda e: (-e[0], -e[3])):
        out = out[:start] + replacement + out[end:]
    return out


def _escape_attr(value: str) -> str:
    return (value.replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def _attr_insert_pos(tag: _Tag) -> int:
    """Absolute position just before the closing > (or />) of a start tag."""
    if tag.raw.rstrip().endswith("/>"):
        return tag.end - 2
    return tag.end - 1


def _replace_attr_value(tag: _Tag, name: str, new_value: str):
    """Return an edit replacing the value of attribute *name* in the raw tag."""
    pattern = re.compile(
        r"(" + re.escape(name) + r"\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s>]+)",
        re.IGNORECASE)
    m = pattern.search(tag.raw)
    if not m:
        return None
    return (tag.start + m.start(2), tag.start + m.end(2),
            f'"{_escape_attr(new_value)}"')


# ---------------------------------------------------------------------------
# Semantic inference for form fields (shared wording with checks.py where
# the check itself defines the concept; the romaji aliases are this
# module's own inference table for real-world Japanese forms).
# ---------------------------------------------------------------------------

_SEMANTICS = [
    ("furigana", re.compile(r"(ふりがな|フリガナ|furigana|kana|カナ)", re.IGNORECASE)),
    ("postal", re.compile(r"(郵便|〒|zip|postal|yuubin|yubin|zipcode)", re.IGNORECASE)),
    ("prefecture", re.compile(r"(都道府県|todoufuken|todofuken|todouhuken|(^|[^a-z])pref)", re.IGNORECASE)),
    ("tel", re.compile(r"(電話|(^|[^a-z])tel([^a-z]|$)|phone|denwa)", re.IGNORECASE)),
    ("email", re.compile(r"(e-?mail|メール|(^|[^a-z])mail([^a-z]|$))", re.IGNORECASE)),
    ("address", re.compile(r"(住所|address|jusho|juusho|jyuusho)", re.IGNORECASE)),
    ("name", re.compile(r"(氏名|名前|お名前|フルネーム|(^|[^a-z])name([^a-z]|$)|namae)", re.IGNORECASE)),
    ("password", re.compile(r"(パスワード|password|passwd)", re.IGNORECASE)),
    ("company", re.compile(r"(会社名|勤務先|company)", re.IGNORECASE)),
]

_CANONICAL_LABEL = {
    "furigana": "ふりがな", "postal": "郵便番号", "prefecture": "都道府県",
    "tel": "電話番号", "email": "メールアドレス", "address": "住所",
    "name": "氏名", "password": "パスワード", "company": "会社名",
}

_AUTOCOMPLETE = {
    "postal": "postal-code", "tel": "tel", "email": "email",
    "name": "name", "address": "street-address", "prefecture": "address-level1",
}

_INPUTMODE = {"postal": "numeric", "tel": "tel", "email": "email"}


def infer_semantics(blob: str) -> str | None:
    for key, pattern in _SEMANTICS:
        if pattern.search(blob or ""):
            return key
    return None


def _field_blob(page_field, run_text: str = "") -> str:
    return " ".join([page_field.name, page_field.id, page_field.label_text,
                     page_field.placeholder, run_text])


_LABEL_TAIL = re.compile(r"[：:※＊*]+$")
_NOT_LABEL_TAGS = {"a", "button", "label", "option", "script", "style",
                   "h1", "h2", "h3", "h4", "h5", "h6", "title"}


def _label_like(text: str) -> str | None:
    """Return a cleaned label candidate from nearby text, or None."""
    t = _LABEL_TAIL.sub("", (text or "").strip()).strip()
    if not t or len(t) > 24:
        return None
    if any(p in t for p in ("。", "、", "！", "？", "…", "\n")):
        return None
    return t


# ---------------------------------------------------------------------------
# Individual fixes. Each appends edits and Change records.
# ---------------------------------------------------------------------------


def _fix_lang(ed: _Editor, page: Page, edits: list, changes: list, seq: list) -> None:
    if ed.html_tag is None:
        return
    if kana_ratio(page.text) < 0.02:
        return  # not a Japanese-dominant page: J1 is 判定不能, nothing to fix
    lang = ed.html_tag.attrs.get("lang", "").strip()
    if lang.lower().startswith("ja"):
        return
    if not lang:
        pos = ed.html_tag.start + len("<html")
        edits.append((pos, pos, ' lang="ja"', seq[0])); seq[0] += 1
        changes.append(Change("J1", "属性追加", "<html> 要素",
                              "本文が日本語のため lang=\"ja\" を追加しました"))
    else:
        edit = _replace_attr_value(ed.html_tag, "lang", "ja")
        if edit:
            edits.append((*edit, seq[0])); seq[0] += 1
            changes.append(Change("J1", "属性値変更", "<html> 要素",
                                  f"lang=\"{lang}\" を本文の言語に合わせて lang=\"ja\" に変更しました"))


_META_CHARSET_RE = re.compile(r"charset\s*=\s*[\"']?\s*([a-zA-Z0-9_\-]+)", re.IGNORECASE)


def _declared_from_html(html: str) -> str:
    m = _META_CHARSET_RE.search(html[:4096])
    return m.group(1) if m else ""


def _fix_charset(ed: _Editor, declared: str, edits: list, changes: list,
                 seq: list, result: "OptimizeResult") -> None:
    declared_l = (declared or "").strip().lower()
    if declared_l in ("utf-8", "utf8"):
        return
    charset_meta = None
    for t in ed.meta_tags:
        if "charset" in t.attrs:
            charset_meta = t
            break
        if t.attrs.get("http-equiv", "").lower() == "content-type" \
                and "charset" in t.attrs.get("content", "").lower():
            charset_meta = t
            break
    if declared_l == "":
        # No declaration anywhere: insert one (the output is written as UTF-8).
        pos = ed.head_open_end or (ed.html_tag.end if ed.html_tag else 0)
        edits.append((pos, pos, '\n<meta charset="utf-8">', seq[0])); seq[0] += 1
        result.declaration_added = True
        changes.append(Change("J2", "要素挿入", "<head> 内",
                              "文字コードの宣言がなかったため <meta charset=\"utf-8\"> を挿入しました"
                              "（出力ファイルは UTF-8 で書き出します）"))
        return
    result.converted_from = declared_l
    if charset_meta is not None and "charset" in charset_meta.attrs:
        edit = _replace_attr_value(charset_meta, "charset", "utf-8")
        if edit:
            edits.append((*edit, seq[0])); seq[0] += 1
    elif charset_meta is not None:
        # http-equiv form: rewrite charset=... inside the content value.
        m = re.search(r"(charset\s*=\s*)[a-zA-Z0-9_\-]+", charset_meta.raw, re.IGNORECASE)
        if m:
            edits.append((charset_meta.start + m.start(), charset_meta.start + m.end(),
                          m.group(1) + "utf-8", seq[0])); seq[0] += 1
    else:
        pos = ed.head_open_end or (ed.html_tag.end if ed.html_tag else 0)
        edits.append((pos, pos, '\n<meta charset="utf-8">', seq[0])); seq[0] += 1
        result.review.append(
            "文字コードは HTTP ヘッダーで宣言されていました。HTML 側に "
            "<meta charset=\"utf-8\"> を挿入しましたが、サーバーの Content-Type "
            "ヘッダーも UTF-8 に変更が必要です。")
    changes.append(Change("J2", "宣言書き換え", "文字コード宣言",
                          f"文字コード {declared_l} を UTF-8 に変換しました"
                          "（本文は既に復号済みの文字列を UTF-8 で書き出します）"))


def _draft_description(page: Page) -> str:
    text = " ".join(page.text.split())
    if len(text) <= 120:
        return text
    cut = text[:120]
    idx = cut.rfind("。")
    if idx >= 40:
        return cut[:idx + 1]
    return cut + "…"


def _fix_meta(ed: _Editor, page: Page, edits: list, changes: list, seq: list) -> None:
    desc = page.meta.get("description", "").strip()
    inserts = []
    draft_desc = ""
    if not desc:
        draft_desc = _draft_description(page)
        if draft_desc:
            inserts.append(f'<meta name="description" content="{_escape_attr(draft_desc)}">')
    if not page.meta.get("og:title") and page.title.strip():
        inserts.append(f'<meta property="og:title" content="{_escape_attr(page.title.strip())}">')
    if not page.meta.get("og:description"):
        og_desc = desc or draft_desc
        if og_desc:
            inserts.append(f'<meta property="og:description" content="{_escape_attr(og_desc)}">')
    if not inserts:
        return
    if ed.title_close_end is not None:
        pos = ed.title_close_end
    elif ed.head_open_end is not None:
        pos = ed.head_open_end
    elif ed.html_tag is not None:
        pos = ed.html_tag.end
    else:
        pos = 0
    edits.append((pos, pos, "\n" + "\n".join(inserts), seq[0])); seq[0] += 1
    if not desc:
        changes.append(Change("G5", "要素挿入", "<head> 内",
                              "meta description がなかったため、本文の冒頭から抽出した下書きを挿入しました",
                              draft=True, examples=[draft_desc]))
    if len(inserts) > (0 if desc else 1):
        changes.append(Change("G5", "要素挿入", "<head> 内",
                              "不足していた og:title / og:description を、ページタイトルと説明文から補いました",
                              draft=True))


def _fix_json_ld(ed: _Editor, page: Page, url: str, edits: list,
                 changes: list, seq: list, review: list) -> None:
    valid = 0
    for raw in page.ld_json_blocks:
        try:
            json.loads(raw)
            valid += 1
        except (ValueError, TypeError):
            pass
    if valid:
        return
    if page.ld_json_blocks:
        review.append("解釈できない JSON-LD ブロックが残っています。構文エラーの修正は"
                      "内容の確認が必要なため自動では行っていません。")
    graph = []
    webpage = {"@type": "WebPage", "name": page.title.strip() or _site_name(page)}
    if url:
        webpage["url"] = url
    if kana_ratio(page.text) >= 0.02:
        webpage["inLanguage"] = "ja"
    desc = page.meta.get("description", "").strip()
    if desc:
        webpage["description"] = desc
    graph.append(webpage)
    blob = page.text + "\n" + (ed.source if ed else "")
    is_commerce = any(h in blob for h in checks._COMMERCE_HINTS) \
        or bool(checks._COMMERCE_TYPES & set(page.ld_json_types))
    if is_commerce:
        graph.append({"@type": "Organization", "name": _site_name(page),
                      **({"url": url} if url else {})})
    data = {"@context": "https://schema.org", "@graph": graph}
    payload = json.dumps(data, ensure_ascii=True, indent=2).replace("</", "<\\/")
    script = f'\n<script type="application/ld+json">\n{payload}\n</script>'
    if ed.head_close_start is not None:
        pos = ed.head_close_start
    elif ed.body_close_start is not None:
        pos = ed.body_close_start
    else:
        pos = len(ed.source)
    edits.append((pos, pos, script, seq[0])); seq[0] += 1
    types = ", ".join(n["@type"] for n in graph)
    changes.append(Change("G3", "要素挿入", "</head> 直前",
                          f"構造化データがなかったため、ページのタイトル・見出しから "
                          f"最小の JSON-LD（{types}）を生成して挿入しました",
                          draft=True))


def _fix_forms(ed: _Editor, page: Page, edits: list, changes: list,
               seq: list, review: list) -> None:
    page_fields = page.all_fields
    if len(page_fields) != len(ed.fields):
        review.append("フォーム項目の対応付けに失敗したため、フォームの自動修正は行っていません。")
        return
    label_changes: list[str] = []
    ac_changes: list[str] = []
    im_changes: list[str] = []
    used_ids = set(ed.ids)
    counter = 0
    for rec, pf in zip(ed.fields, page_fields):
        tag = rec["tag"]
        run: _TextRun | None = rec["run"]
        run_label = _label_like(run.text) if run else None
        blob = _field_blob(pf, run.text if run else "")
        semantics = infer_semantics(blob)
        if pf.tag == "select" and not semantics:
            pref_hits = sum(1 for o in pf.options
                            if any(p in o for p in checks._PREFECTURES))
            if pref_hits >= 10:
                semantics = "prefecture"
        has_label = bool(pf.label_text or pf.wrapped_in_label
                         or pf.aria_label or pf.aria_labelledby)
        additions: list[str] = []
        wrapped = False
        if not has_label and pf.type not in ("hidden", "submit", "button", "reset", "image"):
            can_wrap = (
                run is not None and not run.consumed and run_label
                and run.stack == rec["stack"]
                and not any(t in _NOT_LABEL_TAGS for t in run.stack)
                and ed.source[run.end:tag.start].strip() == ""
            )
            if can_wrap:
                fid = pf.id
                if not fid:
                    counter += 1
                    while f"arl-field-{counter}" in used_ids:
                        counter += 1
                    fid = f"arl-field-{counter}"
                    used_ids.add(fid)
                    additions.append(f'id="{fid}"')
                edits.append((run.start, run.start, f'<label for="{fid}">', seq[0])); seq[0] += 1
                edits.append((rec["end"], rec["end"], "</label>", seq[0])); seq[0] += 1
                run.consumed = True
                wrapped = True
                label_changes.append(f"{run_label}（label 要素で関連付け）")
            else:
                aria = run_label or pf.placeholder.strip() or _CANONICAL_LABEL.get(semantics or "")
                if aria:
                    additions.append(f'aria-label="{_escape_attr(aria)}"')
                    label_changes.append(f"{aria}（aria-label で補完）")
                else:
                    review.append(
                        f"フォーム項目（name=\"{pf.name or pf.id or pf.type}\"）のラベルを"
                        "推定できませんでした。人の確認が必要です。")
        if semantics and not pf.autocomplete and semantics in _AUTOCOMPLETE \
                and pf.type not in ("hidden", "submit", "button", "reset", "image"):
            additions.append(f'autocomplete="{_AUTOCOMPLETE[semantics]}"')
            ac_changes.append(f"{_CANONICAL_LABEL[semantics]} → {_AUTOCOMPLETE[semantics]}")
        if semantics and not pf.inputmode and semantics in _INPUTMODE \
                and pf.tag == "input" and pf.type in ("text", "tel", "email", ""):
            additions.append(f'inputmode="{_INPUTMODE[semantics]}"')
            im_changes.append(f"{_CANONICAL_LABEL[semantics]} → inputmode=\"{_INPUTMODE[semantics]}\"")
        if additions:
            pos = _attr_insert_pos(tag)
            edits.append((pos, pos, " " + " ".join(additions), seq[0])); seq[0] += 1
    if label_changes:
        changes.append(Change(
            "G7", "属性追加・要素挿入", "フォーム項目",
            f"label の無い項目 {len(label_changes)} 件に、近傍テキストや項目名から推定した "
            "ラベルを補完しました", draft=True, examples=label_changes[:10]))
    if ac_changes:
        changes.append(Change(
            "G7", "属性追加", "フォーム項目",
            f"個人情報系の項目 {len(ac_changes)} 件に autocomplete を推定して付与しました",
            draft=True, examples=ac_changes[:10]))
    if im_changes:
        changes.append(Change(
            "J3", "属性追加", "フォーム項目",
            f"全角/半角の入力制約として {len(im_changes)} 件に inputmode を補完しました",
            draft=True, examples=im_changes[:10]))


_FILENAME_DROP = {"img", "image", "pic", "bn", "sp", "pc", "photo_img"}
_GENERIC_HEADINGS = {"詳細はこちら", "詳しくはこちら", "もっと見る", "一覧",
                     "こちら", "トップ", "メニュー"}


def _alt_from_filename(src: str) -> str | None:
    base = src.split("?")[0].split("#")[0].rstrip("/").rsplit("/", 1)[-1]
    if "." in base:
        base = base.rsplit(".", 1)[0]
    if not base:
        return None
    if re.fullmatch(r"[0-9a-fA-F]{16,}", base):
        return None  # hash-like file name carries no meaning
    tokens = []
    for t in re.split(r"[-_\s]+", base):
        if not t or t.isdigit() or t.lower() in _FILENAME_DROP:
            continue
        if re.fullmatch(r"[A-Za-z]{0,2}\d+", t):
            continue  # b10, ab123: a counter, not a word
        tokens.append(t)
    text = " ".join(tokens).strip()
    if len(text) < 3:
        return None
    # Require at least one real word: 3+ latin letters or any Japanese.
    if not re.search(r"[A-Za-z]{3,}|\u3040-\u30ff\u4e00-\u9fff", text):
        return None
    return text


def _alt_from_heading(heading: str) -> str | None:
    t = (heading or "").strip()
    if len(t) < 3 or t in _GENERIC_HEADINGS or t.endswith("はこちら"):
        return None
    return t


def _fix_images(ed: _Editor, page: Page, edits: list, changes: list,
                seq: list, review: list) -> None:
    if len(page.images) != len(ed.images):
        return
    fixed: list[str] = []
    skipped: list[str] = []
    for rec, (src, alt) in zip(ed.images, page.images):
        if alt is not None:
            continue
        candidate = (rec["tag"].attrs.get("title") or "").strip() \
            or _alt_from_filename(src) \
            or _alt_from_heading(rec["last_heading"])
        if not candidate:
            skipped.append(src or "(src なし)")
            continue
        pos = _attr_insert_pos(rec["tag"])
        edits.append((pos, pos, f' alt="{_escape_attr(candidate)}"', seq[0])); seq[0] += 1
        fixed.append(f"{src} → {candidate}")
    if fixed:
        changes.append(Change(
            "G4", "属性追加", "画像",
            f"alt の無い画像 {len(fixed)} 件に、ファイル名・近傍の見出し・title 属性から"
            "推定した下書き alt を補完しました", draft=True, examples=fixed[:10]))
    if skipped:
        review.append(
            f"alt の下書きを推定できなかった画像が {len(skipped)} 件あります"
            f"（例: {', '.join(skipped[:5])}）。装飾画像かどうかを含め、人の確認が必要です。")


# ---------------------------------------------------------------------------
# Manual separation: what a static edit cannot reach.
# ---------------------------------------------------------------------------

_MANUAL_REASONS = {
    "G4": "見出し構造（h1 の設置・階層）やランドマーク要素の追加は、ページのテンプレート改修が必要です。要素の並べ替えや新設は自動修正の対象外としています。",
    "G6": "サイトマップは全ページの URL 一覧から作る必要があり、トップページだけでは生成できません。サーバー側での設置作業が必要です。",
    "G8": "CAPTCHA の撤廃は、不正対策の方針判断と実装変更を伴います。エージェント向けの別経路（API 等）の併設を含め、人の判断が必要です。",
    "G9": "本文を初期 HTML に含めるには、サーバー側レンダリング（SSR）や静的化というレンダリング方式の変更が必要です。",
    "G10": "トークン効率の改善は、不要なスクリプトや重複マークアップの削減というテンプレート改修が必要です。属性の追加だけでは届きません。",
    "J3": "ふりがな欄の追加や都道府県の選択式化は、フォームの設計変更（項目の追加・置き換え）であり、送信データの仕様にも影響します。",
    "J4": "日本語 CAPTCHA の撤廃は、不正対策の方針判断と実装変更を伴います。",
    "J5": "画像の中にしか無い文字情報を本文テキストにも併記するには、コンテンツ自体の書き換えが必要です。",
    "J6": "日付・電話番号の表記（ISO 形式の併記、tel: リンク化）は、テンプレートまたはコンテンツの改修が必要です。",
    "J7": "特定商取引法などの必須ページへの導線追加は、ナビゲーションの改修です。ページ自体が無い場合は作成も必要です。",
    "G3": "構造化データの拡充（商品・料金などの事実の型付け）は、正確さの確認が必要なため最小構成までを自動化し、残りは手作業としています。",
    "G5": "og:image など画像アセットを伴うメタ情報は、用意する画像の確認が必要なため自動では追加していません。",
    "G7": "label 要素による恒久的な関連付けや、推定できなかった項目のラベル付けは、デザイン確認を含め手作業としています。",
}

_PACK_ITEMS = {
    "G1": "設置パックの llms.txt を公開することで対応します（内容は下書きであり、公開前の確認が必要です）。",
    "G2": "設置パックの robots.txt 提案を運営者が判断して適用することで対応します。方針の決定自体は自動化しません。",
}


def derive_manual(after_items: list) -> tuple[list, list]:
    """Split not-yet-passing items into (pack-covered, manual)."""
    pack, manual = [], []
    for item in after_items:
        if item.fraction is None or item.fraction >= 0.99:
            continue
        if item.id in _PACK_ITEMS:
            pack.append(ManualItem(item.id, item.name, _PACK_ITEMS[item.id]))
        elif item.id in _MANUAL_REASONS:
            manual.append(ManualItem(item.id, item.name, _MANUAL_REASONS[item.id]))
        else:
            manual.append(ManualItem(item.id, item.name,
                                     "静的 HTML の属性追加・挿入では届かない項目です。"))
    return pack, manual


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def optimize_html(html: str, *, url: str = "",
                  declared_charset: str = "") -> OptimizeResult:
    """Return the mechanically fixed copy of *html* plus the change list."""
    if not declared_charset:
        declared_charset = _declared_from_html(html)
    page = parse_html(html)
    ed = _Editor(html)
    ed.feed(html)
    ed.close()
    result = OptimizeResult(html=html, changes=[], manual=[], review=[])
    edits: list = []
    changes: list[Change] = []
    seq = [0]
    _fix_lang(ed, page, edits, changes, seq)
    _fix_charset(ed, declared_charset, edits, changes, seq, result)
    _fix_meta(ed, page, edits, changes, seq)
    _fix_json_ld(ed, page, url, edits, changes, seq, result.review)
    _fix_forms(ed, page, edits, changes, seq, result.review)
    _fix_images(ed, page, edits, changes, seq, result.review)
    result.html = _apply_edits(html, edits)
    result.changes = changes
    return result


# ---------------------------------------------------------------------------
# Local re-diagnosis (same 17 checks, caller-supplied external conditions)
# ---------------------------------------------------------------------------


def diagnose_parts(url: str, html: str, *, declared_charset: str,
                   robots: FetchResult, llms: FetchResult,
                   sitemap: str, sitemap_detail: str = "") -> Report:
    page = parse_html(html)
    main = FetchResult(url=url, final_url=url, status=200, text=html,
                       raw=html.encode("utf-8"), declared_charset=declared_charset,
                       used_codec="utf-8")
    ctx = checks.Ctx(page=page, main=main, robots=robots, llms=llms,
                     sitemap=sitemap, sitemap_detail=sitemap_detail)
    items = [fn(ctx) for fn in checks.ALL_CHECKS]
    applicable = [i for i in items if i.fraction is not None]
    applicable_weight = sum(i.weight for i in applicable)
    earned = round(sum(i.points for i in applicable), 2)
    score = round(100 * earned / applicable_weight) if applicable_weight else None
    return Report(url=url, final_url=url,
                  fetched_at=datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                  http_status=200, user_agent="(local re-diagnosis)",
                  items=items, earned=earned, applicable_weight=applicable_weight,
                  score=score, html_bytes=len(main.raw), text_chars=len(page.text))


def _fetch_context(url: str):
    from .score import FetchFailed
    main = fetch(url)
    if main.error or main.status is None or main.status >= 400:
        raise FetchFailed(url, main.status, main.error or f"HTTP {main.status}")
    robots = fetch(sibling_url(url, "robots.txt"))
    llms = fetch(sibling_url(url, "llms.txt"))
    sitemap_state, sitemap_detail = probe_sitemap(
        url, robots.text if robots.ok else "")
    return main, robots, llms, sitemap_state, sitemap_detail


# ---------------------------------------------------------------------------
# robots.txt proposal
# ---------------------------------------------------------------------------


def _robots_summary(robots_text: str, status) -> tuple[list, list]:
    """Return (blocked, allowed) AI bot lists for the current policy."""
    if status == 404 or not robots_text:
        return [], list(checks.AI_BOTS)
    groups = checks.parse_robots(robots_text)
    blocked = [b for b in checks.AI_BOTS if checks._bot_blocked(groups, b)]
    allowed = [b for b in checks.AI_BOTS if b not in blocked]
    return blocked, allowed


def apply_robots_proposal(robots_text: str) -> str:
    """Return the robots.txt text after applying proposal A (allow all
    major AI crawlers on the top page). Deterministic: bots that have
    their own group get its Disallow: / rewritten to Allow: /; bots
    blocked only by a wildcard group get a specific Allow group
    appended. Used both to render the diff and to simulate the
    after-pack diagnosis, so the two can never disagree."""
    groups = checks.parse_robots(robots_text or "")
    blocked = [b for b in checks.AI_BOTS if checks._bot_blocked(groups, b)]
    if not blocked:
        return robots_text
    specific = {}
    for agents, _rules in groups:
        for a in agents:
            specific.setdefault(a.lower(), True)
    lines = (robots_text or "").splitlines()
    to_append: list[str] = []
    for bot in blocked:
        if bot.lower() in specific:
            # rewrite this bot's "Disallow: /" lines (only the exact "/")
            in_group = False
            for i, line in enumerate(lines):
                stripped = line.split("#", 1)[0].strip()
                if ":" not in stripped:
                    continue
                key, _, value = stripped.partition(":")
                key, value = key.strip().lower(), value.strip()
                if key == "user-agent":
                    in_group = any(a.strip().lower() == bot.lower()
                                   for a in value.split(","))
                elif key == "disallow" and in_group and value == "/":
                    lines[i] = "Allow: /"
                    in_group = False
        else:
            to_append.append(bot)
    out = "\n".join(lines).rstrip("\n")
    if to_append:
        block = "\n\n".join(f"User-agent: {b}\nAllow: /" for b in to_append)
        out = (out + "\n\n" + block) if out else block
    return out + "\n"


def build_robots_proposal(url: str, robots: FetchResult) -> str:
    """Render the robots.txt proposal (a draft; the policy decision
    itself belongs to the site operator)."""
    blocked, allowed = _robots_summary(robots.text, robots.status)
    lines = []
    lines.append("# robots.txt への AI クローラー方針の提案（下書き）")
    lines.append("# このファイルは提案です。方針の決定はサイト運営者が行ってください。")
    lines.append(f"# 対象: {url}")
    if robots.status == 404 or not robots.text:
        lines.append("# 現行: robots.txt がありません（全てのクローラーが制限なく取得できますが、方針の明示もありません）")
    else:
        lines.append(f"# 現行: AI クローラー {len(checks.AI_BOTS)} 種中 {len(allowed)} 種がトップページを取得可能")
        if blocked:
            lines.append(f"# 拒否されているもの: {', '.join(blocked)}")
    lines.append("")
    if not blocked and robots.text:
        lines.append("# 提案: 主要な AI クローラーは拒否されていません。変更は不要です。")
        lines.append("# 任意: 方針を明示したい場合は、以下のグループを追記すると意図が明確になります。")
        lines.append("")
        for bot in checks.AI_BOTS:
            lines.append(f"User-agent: {bot}")
            lines.append("Allow: /")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"
    proposed = apply_robots_proposal(robots.text or "")
    lines.append("# 提案A（エージェント経由の流入を受け入れる場合）: 以下のとおり変更します。")
    lines.append("#   - 固有グループで拒否されているボットは、その Disallow: / を Allow: / に書き換えます")
    lines.append("#   - ワイルドカードで拒否されているボットは、固有の Allow グループを追記します")
    lines.append("# 提案B（現状維持）: 何も変更しません。拒否されているボット経由のエージェントは")
    lines.append("#   このサイトの内容を取得できないままになります。")
    lines.append("")
    lines.append("# --- 差分（- が現行、+ が提案Aの適用後） ---")
    import difflib
    before_lines = (robots.text or "").splitlines()
    after_lines = proposed.splitlines()
    for line in difflib.unified_diff(before_lines, after_lines,
                                     lineterm="", n=1):
        if line.startswith(("---", "+++")):
            continue
        lines.append("# " + line)
    lines.append("")
    lines.append("# --- 提案Aを適用した robots.txt 全文 ---")
    lines.append(proposed.rstrip("\n"))
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Effect measurement
# ---------------------------------------------------------------------------


@dataclass
class EffectReport:
    url: str
    final_url: str
    fetched_at: str
    before: Report
    after_html: Report
    after_pack: Report
    optimization: OptimizeResult
    pack_items: list
    llms_draft: str = ""
    robots_proposal: str = ""

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "final_url": self.final_url,
            "fetched_at": self.fetched_at,
            "before": self.before.to_dict(),
            "after_html": self.after_html.to_dict(),
            "after_pack": self.after_pack.to_dict(),
            "optimization": self.optimization.to_dict(),
            "pack_items": [m.to_dict() for m in self.pack_items],
            "notes": [
                "after_html は、取得したトップページの HTML に自動修正だけを適用し、"
                "robots.txt / llms.txt / サイトマップの条件を実測時と同じにして再診断した値です。",
                "after_pack は、設置パック（llms.txt の公開と robots.txt 提案Aの適用）を"
                "併せて適用したと仮定したシミュレーションです。実際のサイトには何も変更していません。",
            ],
        }


def measure_effect(url: str) -> EffectReport:
    """Fetch *url*, diagnose, optimize, and re-diagnose. Raises FetchFailed."""
    main, robots, llms, sitemap_state, sitemap_detail = _fetch_context(url)
    final_url = main.final_url or url
    before = diagnose_parts(final_url, main.text,
                            declared_charset=main.declared_charset,
                            robots=robots, llms=llms,
                            sitemap=sitemap_state, sitemap_detail=sitemap_detail)
    opt = optimize_html(main.text, url=final_url,
                        declared_charset=main.declared_charset)
    after_charset = "utf-8" if (opt.converted_from or opt.declaration_added) \
        else main.declared_charset
    after_html = diagnose_parts(final_url, opt.html, declared_charset=after_charset,
                                robots=robots, llms=llms,
                                sitemap=sitemap_state, sitemap_detail=sitemap_detail)
    # Pack scenario: llms.txt published (draft built from the original
    # page) and robots proposal A applied. Sitemap is not part of the
    # pack (it needs the full URL list) and stays as measured.
    page = parse_html(main.text)
    draft = build_llms_draft(final_url, page)
    llms2 = FetchResult(url=sibling_url(final_url, "llms.txt"),
                        status=200, text=draft)
    proposed = apply_robots_proposal(robots.text if robots.ok else "")
    robots2 = FetchResult(url=sibling_url(final_url, "robots.txt"),
                          status=200, text=proposed)
    after_pack = diagnose_parts(final_url, opt.html, declared_charset=after_charset,
                                robots=robots2, llms=llms2,
                                sitemap=sitemap_state, sitemap_detail=sitemap_detail)
    pack_items, manual = derive_manual(after_html.items)
    # Items the pack covers are not "manual"; derive against after_html
    # so the manual list reflects the page-level fix only.
    opt.manual = manual
    return EffectReport(url=url, final_url=final_url,
                        fetched_at=before.fetched_at, before=before,
                        after_html=after_html, after_pack=after_pack,
                        optimization=opt, pack_items=pack_items,
                        llms_draft=draft,
                        robots_proposal=build_robots_proposal(final_url, robots))


# ---------------------------------------------------------------------------
# Rendering and the installation pack
# ---------------------------------------------------------------------------

_STATUS_LABEL = {"pass": "合格", "partial": "一部", "fail": "不合格", "unknown": "判定不能"}


def render_effect_markdown(effect: EffectReport) -> str:
    lines = []
    lines.append(f"# 最適化の効果測定: {effect.final_url}")
    lines.append("")
    lines.append(f"- 取得: {effect.fetched_at}")
    lines.append(f"- スコア: 診断時 **{effect.before.score}** → HTML 自動修正後 "
                 f"**{effect.after_html.score}** → 設置パック適用後（想定） "
                 f"**{effect.after_pack.score}**")
    lines.append("")
    lines.append("after_html は自動修正だけを適用し、外部条件（robots.txt / llms.txt / "
                 "サイトマップ）は実測時と同じにして再診断した値です。after_pack は設置パック"
                 "（llms.txt の公開と robots.txt 提案Aの適用）まで適用したと仮定した"
                 "シミュレーションであり、実際のサイトには何も変更していません。")
    lines.append("")
    lines.append("| 項目 | 区分 | 診断時 | 修正後 | パック適用後（想定） |")
    lines.append("| --- | --- | ---: | ---: | ---: |")
    after_by_id = {i.id: i for i in effect.after_html.items}
    pack_by_id = {i.id: i for i in effect.after_pack.items}
    for item in effect.before.items:
        def pts(rep_item):
            if rep_item is None or rep_item.fraction is None:
                return "判定不能"
            return f"{rep_item.points:g}/{rep_item.weight}"
        lines.append(f"| {item.id} {item.name} | "
                     f"{'一般' if item.category == 'general' else '日本語特化'} | "
                     f"{pts(item)} | {pts(after_by_id.get(item.id))} | "
                     f"{pts(pack_by_id.get(item.id))} |")
    lines.append("")
    lines.append(render_changes_markdown(effect.optimization,
                                         effect.pack_items))
    return "\n".join(lines).rstrip() + "\n"


def render_changes_markdown(opt: OptimizeResult, pack_items: list | None = None) -> str:
    lines = []
    lines.append("## 適用した自動修正")
    lines.append("")
    if opt.converted_from:
        lines.append(f"- 文字コードを {opt.converted_from} から UTF-8 に変換しています。")
    if not opt.changes:
        lines.append("- 自動修正の対象はありませんでした。")
    for c in opt.changes:
        draft = "（下書き・推定）" if c.draft else ""
        lines.append(f"- [{c.item}] {c.kind}: {c.target} — {c.detail}{draft}")
        for ex in c.examples:
            lines.append(f"  - {ex}")
    lines.append("")
    if pack_items:
        lines.append("## 設置パックで対応する項目")
        lines.append("")
        for m in pack_items:
            lines.append(f"- [{m.item}] {m.name}: {m.reason}")
        lines.append("")
    lines.append("## 手作業が必要な項目")
    lines.append("")
    if not opt.manual:
        lines.append("- 残っている項目はありません。")
    for m in opt.manual:
        lines.append(f"- [{m.item}] {m.name}: {m.reason}")
    if opt.review:
        lines.append("")
        lines.append("## 人の確認が必要な点（自動修正していないもの）")
        lines.append("")
        for r in opt.review:
            lines.append(f"- {r}")
    return "\n".join(lines).rstrip() + "\n"


def write_pack(url: str, out_dir) -> dict:
    """Build the installation pack for *url* under *out_dir*.

    Files: llms.txt (draft), robots-proposal.txt, page-optimized.html,
    changes.md, effect.md, effect.json. Returns a summary dict.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    effect = measure_effect(url)
    (out / "llms.txt").write_text(effect.llms_draft, encoding="utf-8")
    (out / "robots-proposal.txt").write_text(
        effect.robots_proposal, encoding="utf-8")
    (out / "page-optimized.html").write_text(
        effect.optimization.html, encoding="utf-8")
    (out / "changes.md").write_text(
        "# 変更点と残作業\n\n" + render_changes_markdown(
            effect.optimization, effect.pack_items), encoding="utf-8")
    (out / "effect.md").write_text(render_effect_markdown(effect), encoding="utf-8")
    (out / "effect.json").write_text(
        json.dumps(effect.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    return {"url": url, "final_url": effect.final_url,
            "before": effect.before.score,
            "after_html": effect.after_html.score,
            "after_pack": effect.after_pack.score,
            "changes": len(effect.optimization.changes),
            "manual": len(effect.optimization.manual),
            "out_dir": str(out)}
