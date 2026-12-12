"""Language tripwires: detection, negation, register. Stdlib only.

These are heuristics, not understanding. Detection is script/keyword
based; register checks flag surface markers only. A clean result never
proves correct keigo, dialect, or tone -- owner corrections are gold.
"""
import re

LANGS = ("ja", "en", "ar", "zh", "fr", "es", "ko", "it", "de", "hi")

NEGATION = {
    "ja": ["しない", "しません", "ではない", "じゃない", "ないで", "禁止", "不可", "NG", "避け"],
    "en": ["do not", "don't", "never", "no ", "not ", "avoid", "without", "cannot", "can't"],
    "ar": ["لا ", "لن ", "ليس", "ممنوع", "بدون", "ما نعملش", "مانعملش", "مش "],
    "zh": ["不", "没有", "不要", "禁止", "避免", "无"],
    "fr": ["ne ", "pas", "jamais", "sans", "éviter", "interdit"],
    "es": ["no ", "nunca", "sin ", "evitar", "prohibido"],
    "ko": ["하지 마", "아니", "금지", "없이"],
    "it": ["non ", "mai", "senza", "evitare"],
    "de": ["nicht", "nie", "ohne", "vermeiden"],
    "hi": ["नहीं", "मत ", "बिना", "कभी नहीं"],
}
# Tunisian dialect awareness markers (surface forms only).
TUNISIAN_MARKERS = ["برشا", "توة", "شنوة", "علاش", "كيفاش", "باش ", "مانعملش", "ما نعملش", "يزي", "صحيت"]

_FR = {"le", "la", "les", "de", "des", "nous", "vous", "est", "pour", "avec", "merci"}
_ES = {"el", "la", "los", "las", "de", "nosotros", "usted", "es", "para", "con", "gracias"}
_EN = {"the", "we", "you", "please", "and", "for", "with", "will", "decision"}
_IT = {"il", "la", "di", "noi", "lei", "è", "per", "con", "grazie"}
_DE = {"der", "die", "das", "wir", "sie", "ist", "für", "mit", "danke", "bitte"}


def detect_language(text):
    """Return (lang, confidence, basis). Script first, stopwords second."""
    t = text or ""
    if re.search(r"[\uac00-\ud7a3]", t):
        return "ko", 0.95, "hangul"
    if re.search(r"[\u0900-\u097f]", t):
        return "hi", 0.95, "devanagari"
    if re.search(r"[\u3040-\u30ff]", t):
        return "ja", 0.95, "kana"
    if re.search(r"[\u0600-\u06ff]", t):
        dialect = any(m in t for m in TUNISIAN_MARKERS)
        return "ar", 0.9, "arabic-script+tunisian-marker" if dialect else "arabic-script"
    if re.search(r"[\u4e00-\u9fff]", t):
        return "zh", 0.85, "han-no-kana"
    words = set(re.findall(r"[a-zà-ÿ']+", t.lower()))
    scores = {"fr": len(words & _FR), "es": len(words & _ES), "en": len(words & _EN), "it": len(words & _IT), "de": len(words & _DE)}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return "en", 0.3, "default-low-confidence"
    return best, min(0.9, 0.5 + 0.1 * scores[best]), "stopwords"


def has_negation(text, lang=None):
    lang = lang or detect_language(text)[0]
    low = (text or "").lower()
    return any(cue.lower() in low for cue in NEGATION.get(lang, []))


def register_check(text, lang=None, target="business"):
    """Flag surface register issues. Returns list of flags (empty=clean)."""
    lang = lang or detect_language(text)[0]
    flags = []
    if lang == "ja":
        plain = bool(re.search(r"(だ。|である。|する。|した。|だね|じゃん)", text))
        polite = bool(re.search(r"(です|ます|ください|お願い)", text))
        keigo = bool(re.search(r"(いただけ|申し上げ|恐れ入|ご確認|ご対応|拝見|伺い)", text))
        if target == "business" and plain and not polite:
            flags.append("ja-plain-form-in-business")
        if target == "keigo" and not keigo:
            flags.append("ja-keigo-markers-absent")
        if "—" in text or "―" in text:
            flags.append("ja-em-dash-ai-feel")
    elif lang == "en":
        if target == "business" and re.search(r"\b(hey|gonna|wanna|yeah)\b", text, re.I):
            flags.append("en-casual-in-business")
    elif lang == "ar":
        if any(m in text for m in TUNISIAN_MARKERS) and target == "business":
            flags.append("ar-tunisian-dialect-in-business-msa-expected")
    elif lang in ("fr", "es", "it", "de"):
        informal = {"fr": r"\b(tu|te|ton)\b", "es": r"\b(tú|te|tu)\b",
                    "it": r"\b(tu|te|tuo)\b", "de": r"\b(du|dich|dein)\b"}[lang]
        if target == "business" and re.search(informal, text, re.I):
            flags.append(f"{lang}-informal-address-in-business")
    elif lang == "ko":
        if target == "business" and re.search(r"(해줘|야|어\.|아\.)", text) and not re.search(r"(주세요|입니다|합니다|세요)", text):
            flags.append("ko-informal-in-business")
    elif lang == "hi":
        if target == "business" and re.search(r"\b(तुम|तू)\b", text):
            flags.append("hi-informal-address-in-business")
    elif lang == "zh":
        if target == "business" and re.search(r"(你好啊|啦|嘛)", text):
            flags.append("zh-casual-particle-in-business")
    return flags
