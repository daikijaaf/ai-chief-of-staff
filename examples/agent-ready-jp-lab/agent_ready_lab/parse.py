"""Static HTML parsing with html.parser (standard library only).

No JavaScript is executed. What this module extracts is exactly what
an agent receives in the initial HTML response: title, meta tags,
headings, landmarks, links, images, forms and the visible text. If a
page keeps its content out of the initial HTML, that absence is itself
one of the measured findings (check G9).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from html.parser import HTMLParser

_SKIP_TEXT_TAGS = {"script", "style", "noscript", "template", "svg"}
_VOID = {"meta", "link", "img", "input", "br", "hr", "source", "wbr"}


@dataclass
class Field:
    tag: str
    type: str = "text"
    name: str = ""
    id: str = ""
    autocomplete: str = ""
    inputmode: str = ""
    pattern: str = ""
    maxlength: str = ""
    placeholder: str = ""
    aria_label: str = ""
    aria_labelledby: str = ""
    wrapped_in_label: bool = False
    label_text: str = ""
    options: list = field(default_factory=list)  # for <select>


@dataclass
class Form:
    action: str = ""
    method: str = ""
    fields: list = field(default_factory=list)


@dataclass
class Page:
    html_lang: str = ""
    title: str = ""
    meta: dict = field(default_factory=dict)  # name/property -> content
    headings: list = field(default_factory=list)  # (level, text)
    landmarks: set = field(default_factory=set)
    links: list = field(default_factory=list)  # (href, text)
    images: list = field(default_factory=list)  # (src, alt or None)
    forms: list = field(default_factory=list)
    ld_json_blocks: list = field(default_factory=list)  # raw strings
    ld_json_types: list = field(default_factory=list)
    has_microdata: bool = False
    text: str = ""
    captcha_markers: list = field(default_factory=list)

    @property
    def all_fields(self) -> list:
        out = []
        for form in self.forms:
            out.extend(form.fields)
        return out


_CAPTCHA_PATTERNS = (
    "recaptcha",
    "g-recaptcha",
    "hcaptcha",
    "h-captcha",
    "challenges.cloudflare.com",
    "turnstile",
    "funcaptcha",
    "arkoselabs",
    "geetest",
)


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self._stack: list[str] = []
        self._text_parts: list[str] = []
        self._heading_level: int | None = None
        self._heading_parts: list[str] = []
        self._title_parts: list[str] | None = None
        self._label_for: dict[str, str] = {}
        self._label_parts: list[str] | None = None
        self._label_for_attr: str = ""
        self._in_label = 0
        self._form: Form | None = None
        self._select: Field | None = None
        self._option_parts: list[str] | None = None
        self._ld_parts: list[str] | None = None
        self._link_href: str | None = None
        self._link_parts: list[str] | None = None

    # -- helpers ------------------------------------------------------
    def _attrs(self, attrs) -> dict:
        return {k.lower(): (v or "") for k, v in attrs}

    # -- tag handling -------------------------------------------------
    def handle_starttag(self, tag, attrs):
        a = self._attrs(attrs)
        p = self.page
        if tag not in _VOID:
            self._stack.append(tag)
        if tag == "html":
            p.html_lang = a.get("lang", "")
        elif tag == "title":
            self._title_parts = []
        elif tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                p.meta[key.lower()] = a.get("content", "")
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading_level = int(tag[1])
            self._heading_parts = []
        elif tag in ("header", "nav", "main", "footer", "aside", "article", "section"):
            p.landmarks.add(tag)
        elif tag == "a":
            self._link_href = a.get("href", "")
            self._link_parts = []
        elif tag == "img":
            p.images.append((a.get("src", ""), a.get("alt")))
        elif tag == "form":
            self._form = Form(action=a.get("action", ""), method=a.get("method", ""))
            p.forms.append(self._form)
        elif tag == "label":
            self._in_label += 1
            self._label_parts = []
            self._label_for_attr = a.get("for", "")
        elif tag in ("input", "select", "textarea"):
            if self._form is not None:
                fld = Field(
                    tag=tag,
                    type=(a.get("type", "text") if tag == "input" else tag).lower(),
                    name=a.get("name", ""),
                    id=a.get("id", ""),
                    autocomplete=a.get("autocomplete", ""),
                    inputmode=a.get("inputmode", ""),
                    pattern=a.get("pattern", ""),
                    maxlength=a.get("maxlength", ""),
                    placeholder=a.get("placeholder", ""),
                    aria_label=a.get("aria-label", ""),
                    aria_labelledby=a.get("aria-labelledby", ""),
                    wrapped_in_label=self._in_label > 0,
                )
                self._form.fields.append(fld)
                if tag == "select":
                    self._select = fld
        elif tag == "option":
            self._option_parts = []
        elif tag == "script":
            if a.get("type", "").strip().lower() == "application/ld+json":
                self._ld_parts = []
        if "itemscope" in a:
            p.has_microdata = True
        blob = " ".join(a.values()).lower()
        for marker in _CAPTCHA_PATTERNS:
            if marker in blob and marker not in p.captcha_markers:
                p.captcha_markers.append(marker)
        if a.get("role", "").lower() in ("banner", "navigation", "main", "contentinfo"):
            p.landmarks.add("role:" + a["role"].lower())

    def handle_endtag(self, tag):
        p = self.page
        if tag in self._stack:
            while self._stack and self._stack[-1] != tag:
                self._stack.pop()
            if self._stack:
                self._stack.pop()
        if tag == "title" and self._title_parts is not None:
            p.title = "".join(self._title_parts).strip()
            self._title_parts = None
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading_level is not None:
            text = " ".join("".join(self._heading_parts).split())
            p.headings.append((self._heading_level, text))
            self._heading_level = None
        elif tag == "a" and self._link_parts is not None:
            text = " ".join("".join(self._link_parts).split())
            p.links.append((self._link_href or "", text))
            self._link_href = None
            self._link_parts = None
        elif tag == "label":
            self._in_label = max(0, self._in_label - 1)
            if self._label_parts is not None and self._label_for_attr:
                self._label_for[self._label_for_attr] = " ".join(
                    "".join(self._label_parts).split()
                )
            self._label_parts = None
            self._label_for_attr = ""
        elif tag == "option" and self._option_parts is not None:
            if self._select is not None:
                self._select.options.append(" ".join("".join(self._option_parts).split()))
            self._option_parts = None
        elif tag == "select":
            self._select = None
        elif tag == "form":
            self._form = None
        elif tag == "script" and self._ld_parts is not None:
            raw = "".join(self._ld_parts)
            p.ld_json_blocks.append(raw)
            try:
                data = json.loads(raw)
                for node in data if isinstance(data, list) else [data]:
                    if isinstance(node, dict):
                        t = node.get("@type")
                        if isinstance(t, str):
                            p.ld_json_types.append(t)
                        elif isinstance(t, list):
                            p.ld_json_types.extend(x for x in t if isinstance(x, str))
                        for sub in node.get("@graph", []) if isinstance(node, dict) else []:
                            if isinstance(sub, dict) and isinstance(sub.get("@type"), str):
                                p.ld_json_types.append(sub["@type"])
            except (ValueError, TypeError):
                pass
            self._ld_parts = None

    def handle_data(self, data):
        if self._ld_parts is not None:
            self._ld_parts.append(data)
            return
        if self._title_parts is not None:
            self._title_parts.append(data)
        if self._heading_level is not None:
            self._heading_parts.append(data)
        if self._link_parts is not None:
            self._link_parts.append(data)
        if self._label_parts is not None:
            self._label_parts.append(data)
        if self._option_parts is not None:
            self._option_parts.append(data)
        if not any(t in _SKIP_TEXT_TAGS for t in self._stack):
            self._text_parts.append(data)

    def close(self):
        super().close()
        for form in self.page.forms:
            for fld in form.fields:
                if fld.id and fld.id in self._label_for:
                    fld.label_text = self._label_for[fld.id]
        self.page.text = " ".join(" ".join(self._text_parts).split())


def parse_html(html: str) -> Page:
    parser = _Parser()
    parser.feed(html)
    parser.close()
    return parser.page
