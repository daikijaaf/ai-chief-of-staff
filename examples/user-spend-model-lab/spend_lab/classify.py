"""Rule-based classification of a purchase description to a v2 leaf.

A leaf is item x purchase form. Classification runs in two steps:

1. Item: the record's item/store text is matched against item names
   (and a small alias table). Parenthesised qualifiers in item names
   are stripped for matching, so "米" matches the item 米 and
   "牛肉（国産）" also answers to 牛肉（輸入）only when 輸入 appears;
   the longest matching item name wins.
2. Form: channel keywords are evaluated in a fixed priority (recurring
   / automatic first, the v1 discipline), then the payment keyword
   picks the concrete form inside the channel. If the detected form
   does not exist for the item, the classifier falls back to the item's
   closest form (same channel if possible) and says so in the result.

No match for the item returns unclassified. The classifier never
invents an item.
"""

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HIERARCHY_PATH = PROJECT_ROOT / "data" / "hierarchy.json"

ALIASES = {
    "動画配信サブスクリプション": ["動画配信", "ネットフリックス", "サブスク動画"],
    "スマートフォン月額料金": ["スマホ料金", "携帯料金"],
    "携帯電話通信料": ["スマホ料金", "携帯料金", "通信料"],
    "ゲーム内課金": ["ガチャ", "ゲーム課金"],
    "電気料金": ["電気代"],
    "都市ガス料金": ["ガス代", "都市ガス"],
    "水道料金": ["水道代"],
    "家賃": ["賃貸家賃"],
    "電子書籍（買い切り）": ["電子書籍"],
    "書籍（紙）": ["本", "書籍"],
    "新聞定期購読": ["新聞"],
    "スポーツジム月会費": ["ジム"],
    "生命保険料": ["生命保険", "保険料"],
    "自動車保険": ["自動車保険"],
    "ガソリン": ["給油"],
    "鉄道運賃": ["電車賃", "電車代"],
    "ギフトカード・プリペイド購入": ["ギフトカード"],
    "温泉・公衆浴場": ["温泉"],
    "宿泊料": ["宿泊"],
    "理美容サービス": ["美容室", "理容室"],
    "外来診療": ["診察"],
    "映画・演劇入場料": ["映画チケット", "映画"],
    "テーマパーク入場料": ["テーマパーク"],
    "洗濯・台所洗剤": ["洗剤"],
    "調理済みデリバリー食品": ["デリバリー"],
}

AUTO_KEYWORDS = ["自動更新", "口座振替", "自動引落", "月額", "サブスク", "月会費", "年会費", "定期購読", "保険料", "保険", "家賃", "受信料", "年払い", "年額"]
BILL_KEYWORDS = ["電気料金", "電気代", "ガス料金", "ガス代", "水道料金", "水道代", "通信料", "料金"]
APP_KEYWORDS = ["アプリ内", "ゲーム内", "アプリで注文", "デリバリー", "モバイルオーダー"]
EC_KEYWORDS = ["amazon", "楽天", "ネットスーパー", "オンライン", "予約サイト", "ecサイト", "通販", "ネットで", "ブラウザ", "公式サイト"]
FACE_KEYWORDS = ["レストラン", "食堂", "病院", "歯科", "美容室", "理容", "施設", "温泉", "教室", "クリニック", "店内飲食"]


def load_hierarchy(path=HIERARCHY_PATH):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _core_name(name):
    return re.sub(r"（.*?）", "", name)


def _match_item(text, hierarchy):
    best = None
    for item in hierarchy["items"]:
        candidates = [item["name"], _core_name(item["name"])] + ALIASES.get(item["name"], [])
        for cand in candidates:
            if cand and cand in text:
                if best is None or len(cand) > len(best[1]):
                    best = (item, cand)
    return best[0] if best else None


def _payment_of(text):
    if "口座振替" in text or "自動引落" in text or "引落" in text:
        return "bank"
    if "qr" in text or "電子マネー" in text or "コード決済" in text or "ペイ" in text:
        return "qr"
    if "現金" in text or "代引" in text or "コンビニ払い" in text:
        return "cash"
    if "アプリストア" in text or "プラットフォーム" in text:
        return "platform"
    return "card"


def _detect_form(text, item):
    payment = _payment_of(text)
    if "定期便" in text or "定期購入" in text:
        return "teiki_card"
    if "コンビニ払い" in text:
        return "conv_cash"
    if any(k in text for k in AUTO_KEYWORDS) or any(k in text for k in BILL_KEYWORDS):
        if "年額" in text or "年払い" in text:
            return "bank_year" if payment == "bank" else "auto_year"
        return {"bank": "auto_bank", "card": "auto_card", "platform": "auto_platform"}.get(payment, "auto_card")
    if any(k in text for k in APP_KEYWORDS):
        if "チケット" in text or "乗車" in text or "切符" in text:
            return "app_ticket"
        if "デリバリー" in text or "注文" in text:
            return "app_order"
        return "app_inapp"
    if any(k.lower() in text for k in EC_KEYWORDS):
        if "予約" in text:
            return "ec_reserve"
        return {"cash": "ec_cash", "qr": "ec_qr"}.get(payment, "ec_card")
    if any(k in text for k in FACE_KEYWORDS):
        return {"cash": "face_cash", "qr": "face_qr"}.get(payment, "face_card")
    return {"cash": "store_cash", "qr": "store_qr"}.get(payment, "store_card")


def classify_record(record, hierarchy):
    """Return {'item': id or None, 'leaf': id or None, 'form': ...}."""
    text = (record.get("item", "") + " " + record.get("store", "")).lower()
    # the item name is matched against the item text first: store names
    # often contain a different item's name (a classroom, a shop type),
    # and letting them win misclassifies the purchase itself.
    item = _match_item(record.get("item", "").lower(), hierarchy) or _match_item(text, hierarchy)
    if item is None:
        return {"item": None, "leaf": None, "form": None, "form_fallback": False}
    leaves_by_form = {}
    for leaf in hierarchy["leaves"]:
        if leaf["item"] == item["id"]:
            leaves_by_form[leaf["form"]] = leaf
    detected = _detect_form(text, item)
    if detected in leaves_by_form:
        return {"item": item["id"], "leaf": leaves_by_form[detected]["id"], "form": detected, "form_fallback": False}
    # fallback: same channel as the detected form, else the item's first form
    channel_of = {}
    for leaf in hierarchy["leaves"]:
        channel_of[leaf["form"]] = leaf["attributes"]["channel"]["value"]
    detected_channel = None
    for leaf in hierarchy["leaves"]:
        if leaf["form"] == detected:
            detected_channel = channel_of[detected]
            break
    for form, leaf in leaves_by_form.items():
        if channel_of.get(form) == detected_channel:
            return {"item": item["id"], "leaf": leaf["id"], "form": form, "form_fallback": True}
    first = next(iter(leaves_by_form.values()))
    return {"item": item["id"], "leaf": first["id"], "form": first["form"], "form_fallback": True}
