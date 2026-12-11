"""Build the v2 hierarchy data (data/hierarchy.json).

Design (same method as the author's Content Taxonomy Explorer, scaled up):

  Level 1  nature of the spend   (2: operated by the person / not operated)
  Level 2  domain                (13)
  Level 3  category              (33, each mapped to one FIES mid category)
  Level 4  item                  (~290 concrete items, skeleton taken from
                                  the FIES item classification)
  Level 5  leaf = item x purchase form (channel x payment x decision
                                  combinations that actually exist)

Every leaf carries labels for all 39 attribute groups. Values resolve
through a cascade: BASE defaults -> profile -> item overrides -> form
overrides. Cells in the "skew / orientation" groups have no published
data source; they are marked provisional (仮) with a reason, never left
silently blank. Coverage (filled cells) is 100% by construction and is
verified by the test suite.

The only measured inputs to the model are the anchors in
data/anchors.json. Everything else (base weights, ticket sizes,
attribute labels, coefficients) is an assumption and is labelled as
such. Edit this script and taxonomy_items.py, then re-run; do not edit
the JSON by hand.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

# ---------------------------------------------------------------- groups
# (id, name, labels, provisional_reason or None)
# Groups with a provisional_reason are assumption-only dimensions: every
# cell is filled, but flagged 仮 with that reason.
ATTRIBUTE_GROUPS = [
    ("channel", "購買経路", ["実店舗", "EC", "アプリ内", "対面サービス", "自動更新"], None),
    ("payment", "支払い方法", ["現金", "クレジットカード", "電子マネー・QR", "口座振替", "キャリア・プラットフォーム決済"], None),
    ("frequency", "頻度", ["毎日", "週複数回", "週1回程度", "月複数回", "月1回", "数か月に1回", "年数回", "年1回以下"], None),
    ("purchase_time", "購買時間区分", ["なし（自動）", "短い", "普通", "長い", "旅行級"], None),
    ("use_time", "消費時間", ["なし", "あり・短時間", "あり・中時間", "あり・長時間", "継続的"], None),
    ("decision", "意思決定の型", ["契約", "習慣", "計画", "衝動"], None),
    ("necessity", "生活必需性", ["必須", "準必須", "選択的"], None),
    ("tangibility", "形態", ["有形", "無形", "サービス", "体験"], None),
    ("business_view", "事業側の見方", ["獲得", "維持", "解約リスク", "拡張"], None),
    ("visibility", "支出の自覚", ["自覚的", "半自覚的", "無自覚"], None),
    ("variability", "金額の変動", ["固定", "準固定", "変動"], None),
    ("household", "支出の帰属", ["個人", "世帯共有"], None),
    ("perishability", "保存性", ["生鮮", "日持ち短い", "日持ち長い", "該当なし"], None),
    ("stockability", "ストック性", ["買い置き可", "買い置き不可"], None),
    ("brand_sensitivity", "ブランド感応度", ["高", "中", "低"], None),
    ("price_sensitivity", "価格感応度", ["高", "中", "低"], None),
    ("seasonality", "季節性", ["通年", "季節性あり", "行事連動"], None),
    ("gift_nature", "贈答性", ["自分用中心", "贈答兼用", "贈答中心"], None),
    ("consumption_location", "消費場所", ["自宅", "外出先", "職場・学校", "移動中", "該当なし"], None),
    ("consumption_timing", "消費時間帯", ["朝", "昼", "夜", "不問"], None),
    ("companion", "同伴", ["一人中心", "家族と", "友人・同僚と", "不問"], None),
    ("device", "デバイス", ["スマートフォン", "PC", "なし", "店頭端末"], None),
    ("subscription_form", "契約形態", ["都度購入", "月額", "年額", "定期便"], None),
    ("contract_term", "契約の縛り", ["なし", "期間縛りあり", "解約手続き要"], None),
    ("auto_renewal", "自動更新", ["あり", "なし"], None),
    ("trial", "特典", ["初回特典あり", "なし", "該当なし"], None),
    ("points", "ポイント・還元", ["対象になりやすい", "対象になりにくい"], None),
    ("tax", "税区分", ["軽減税率8%", "標準税率10%", "非課税・不課税"], None),
    ("data_trace", "データの残り方", ["購買データが残る", "残りにくい"], None),
    ("premium", "プレミアム度", ["大衆", "中級", "高級"], None),
    ("age_skew", "年齢偏り", ["若年寄り", "中年寄り", "高齢寄り", "全年齢"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("gender_skew", "性別偏り", ["男性寄り", "女性寄り", "中立"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("income_skew", "所得偏り", ["低所得寄り", "中間", "高所得寄り", "中立"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("urban_rural", "都市・地方", ["都市寄り", "地方寄り", "中立"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("health_orientation", "健康志向", ["高", "中", "低"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("eco_orientation", "環境志向", ["高", "中", "低"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("novelty", "新奇性", ["定番", "トレンド", "ニッチ"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("social_visibility", "他者への見え方", ["見える", "見えにくい"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
    ("supplier_structure", "供給構造", ["大手集中", "分散", "個人・小規模中心"], "公表統計に直接の対応項目がなく、傾向の仮置き"),
]
GROUP_IDS = [g[0] for g in ATTRIBUTE_GROUPS]
PROVISIONAL_GROUPS = {g[0] for g in ATTRIBUTE_GROUPS if g[3]}

BASE = {
    "channel": "実店舗", "payment": "クレジットカード", "frequency": "月複数回",
    "purchase_time": "普通", "use_time": "あり・中時間", "decision": "計画",
    "necessity": "準必須", "tangibility": "有形", "business_view": "獲得",
    "visibility": "自覚的", "variability": "変動", "household": "世帯共有",
    "perishability": "該当なし", "stockability": "買い置き可",
    "brand_sensitivity": "中", "price_sensitivity": "中", "seasonality": "通年",
    "gift_nature": "自分用中心", "consumption_location": "自宅",
    "consumption_timing": "不問", "companion": "不問", "device": "なし",
    "subscription_form": "都度購入", "contract_term": "なし", "auto_renewal": "なし",
    "trial": "該当なし", "points": "対象になりやすい", "tax": "標準税率10%",
    "data_trace": "購買データが残る", "premium": "大衆",
    "age_skew": "全年齢", "gender_skew": "中立", "income_skew": "中立",
    "urban_rural": "中立", "health_orientation": "中", "eco_orientation": "中",
    "novelty": "定番", "social_visibility": "見えにくい", "supplier_structure": "分散",
}

# ---------------------------------------------------------------- forms
# A purchase form fixes the form-driven attribute groups. The leaf is
# item x form; only combinations that actually exist are generated.
FORMS = {
    "store_cash": {"label": "実店舗・現金", "attrs": {"channel": "実店舗", "payment": "現金", "decision": "習慣", "device": "なし", "data_trace": "残りにくい", "points": "対象になりにくい", "purchase_time": "普通"}},
    "store_card": {"label": "実店舗・カード", "attrs": {"channel": "実店舗", "payment": "クレジットカード", "decision": "習慣", "device": "店頭端末", "purchase_time": "普通"}},
    "store_qr": {"label": "実店舗・QR/電子マネー", "attrs": {"channel": "実店舗", "payment": "電子マネー・QR", "decision": "衝動", "device": "スマートフォン", "purchase_time": "短い"}},
    "ec_card": {"label": "EC・カード", "attrs": {"channel": "EC", "payment": "クレジットカード", "decision": "計画", "device": "スマートフォン", "purchase_time": "普通"}},
    "ec_qr": {"label": "EC・QR/電子マネー", "attrs": {"channel": "EC", "payment": "電子マネー・QR", "decision": "衝動", "device": "スマートフォン", "purchase_time": "短い"}},
    "ec_cash": {"label": "EC・代引/振込", "attrs": {"channel": "EC", "payment": "現金", "decision": "計画", "device": "PC", "data_trace": "残りにくい", "purchase_time": "普通"}},
    "teiki_card": {"label": "定期便・カード", "attrs": {"channel": "自動更新", "payment": "クレジットカード", "decision": "契約", "device": "スマートフォン", "subscription_form": "定期便", "auto_renewal": "あり", "contract_term": "解約手続き要", "visibility": "無自覚", "purchase_time": "なし（自動）"}},
    "face_cash": {"label": "対面・現金", "attrs": {"channel": "対面サービス", "payment": "現金", "decision": "習慣", "device": "なし", "data_trace": "残りにくい", "points": "対象になりにくい", "purchase_time": "短い"}},
    "face_card": {"label": "対面・カード", "attrs": {"channel": "対面サービス", "payment": "クレジットカード", "decision": "計画", "device": "店頭端末", "purchase_time": "短い"}},
    "face_qr": {"label": "対面・QR/電子マネー", "attrs": {"channel": "対面サービス", "payment": "電子マネー・QR", "decision": "衝動", "device": "スマートフォン", "purchase_time": "短い"}},
    "ec_reserve": {"label": "EC予約・現地利用", "attrs": {"channel": "EC", "payment": "クレジットカード", "decision": "計画", "device": "スマートフォン", "purchase_time": "長い"}},
    "app_order": {"label": "アプリ注文・デリバリー", "attrs": {"channel": "アプリ内", "payment": "キャリア・プラットフォーム決済", "decision": "衝動", "device": "スマートフォン", "purchase_time": "短い"}},
    "app_inapp": {"label": "アプリ内課金", "attrs": {"channel": "アプリ内", "payment": "キャリア・プラットフォーム決済", "decision": "衝動", "device": "スマートフォン", "purchase_time": "短い"}},
    "auto_bank": {"label": "自動更新・口座振替", "attrs": {"channel": "自動更新", "payment": "口座振替", "decision": "契約", "device": "なし", "subscription_form": "月額", "auto_renewal": "あり", "contract_term": "解約手続き要", "visibility": "無自覚", "purchase_time": "なし（自動）", "points": "対象になりにくい"}},
    "auto_card": {"label": "自動更新・カード", "attrs": {"channel": "自動更新", "payment": "クレジットカード", "decision": "契約", "device": "スマートフォン", "subscription_form": "月額", "auto_renewal": "あり", "contract_term": "解約手続き要", "visibility": "無自覚", "purchase_time": "なし（自動）"}},
    "auto_platform": {"label": "自動更新・プラットフォーム決済", "attrs": {"channel": "自動更新", "payment": "キャリア・プラットフォーム決済", "decision": "契約", "device": "スマートフォン", "subscription_form": "月額", "auto_renewal": "あり", "contract_term": "解約手続き要", "visibility": "無自覚", "purchase_time": "なし（自動）"}},
    "conv_cash": {"label": "コンビニ払い・現金", "attrs": {"channel": "実店舗", "payment": "現金", "decision": "契約", "device": "なし", "data_trace": "残りにくい", "points": "対象になりにくい", "purchase_time": "短い", "visibility": "半自覚的"}},
    "app_ticket": {"label": "アプリ購入・モバイルチケット", "attrs": {"channel": "アプリ内", "payment": "キャリア・プラットフォーム決済", "decision": "習慣", "device": "スマートフォン", "purchase_time": "短い"}},
    "auto_year": {"label": "自動更新・年額（カード）", "attrs": {"channel": "自動更新", "payment": "クレジットカード", "decision": "契約", "device": "スマートフォン", "subscription_form": "年額", "auto_renewal": "あり", "contract_term": "解約手続き要", "visibility": "無自覚", "purchase_time": "なし（自動）"}},
    "bank_year": {"label": "年額・口座振替", "attrs": {"channel": "自動更新", "payment": "口座振替", "decision": "契約", "device": "なし", "subscription_form": "年額", "auto_renewal": "あり", "contract_term": "解約手続き要", "visibility": "無自覚", "purchase_time": "なし（自動）", "points": "対象になりにくい"}},
}

# ---------------------------------------------------------------- profiles
# Item-level attribute profiles. Keys not set fall back to BASE.
PROFILES = {
    "fresh": {"frequency": "週複数回", "necessity": "必須", "perishability": "生鮮", "stockability": "買い置き不可", "tax": "軽減税率8%", "price_sensitivity": "高", "use_time": "あり・中時間", "business_view": "維持", "health_orientation": "高"},
    "ingredient": {"frequency": "月複数回", "necessity": "必須", "perishability": "日持ち長い", "tax": "軽減税率8%", "price_sensitivity": "高", "use_time": "あり・中時間", "business_view": "維持"},
    "processed": {"frequency": "週複数回", "necessity": "準必須", "perishability": "日持ち短い", "tax": "軽減税率8%", "use_time": "あり・短時間", "business_view": "維持"},
    "snack": {"frequency": "週複数回", "necessity": "選択的", "perishability": "日持ち長い", "tax": "軽減税率8%", "gift_nature": "贈答兼用", "use_time": "あり・短時間", "age_skew": "若年寄り", "brand_sensitivity": "高"},
    "drink": {"frequency": "週複数回", "necessity": "準必須", "perishability": "日持ち長い", "tax": "軽減税率8%", "use_time": "あり・短時間", "stockability": "買い置き可"},
    "alcohol": {"frequency": "週複数回", "necessity": "選択的", "perishability": "日持ち長い", "use_time": "あり・中時間", "age_skew": "中年寄り", "gender_skew": "男性寄り", "consumption_timing": "夜", "health_orientation": "低"},
    "dining": {"tangibility": "体験", "necessity": "選択的", "consumption_location": "外出先", "consumption_timing": "昼", "companion": "家族と", "use_time": "あり・中時間", "perishability": "該当なし", "stockability": "買い置き不可", "tax": "標準税率10%", "business_view": "獲得", "social_visibility": "見える"},
    "rent": {"tangibility": "サービス", "necessity": "必須", "frequency": "月1回", "use_time": "なし", "variability": "固定", "business_view": "解約リスク", "tax": "非課税・不課税", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし"},
    "housing_service": {"tangibility": "サービス", "necessity": "準必須", "frequency": "年数回", "use_time": "あり・中時間", "purchase_time": "長い", "supplier_structure": "個人・小規模中心", "stockability": "買い置き不可"},
    "utility": {"tangibility": "サービス", "necessity": "必須", "frequency": "月1回", "use_time": "なし", "variability": "準固定", "business_view": "解約リスク", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし", "supplier_structure": "大手集中"},
    "durable": {"necessity": "準必須", "frequency": "年数回", "use_time": "継続的", "purchase_time": "長い", "premium": "中級", "brand_sensitivity": "高", "price_sensitivity": "高", "stockability": "買い置き不可", "supplier_structure": "大手集中"},
    "home_consumable": {"necessity": "必須", "frequency": "月複数回", "perishability": "日持ち長い", "use_time": "なし", "business_view": "維持", "price_sensitivity": "高"},
    "home_goods": {"necessity": "準必須", "frequency": "数か月に1回", "use_time": "継続的", "business_view": "獲得"},
    "home_service": {"tangibility": "サービス", "necessity": "準必須", "frequency": "月複数回", "use_time": "なし", "stockability": "買い置き不可", "supplier_structure": "個人・小規模中心"},
    "apparel": {"necessity": "準必須", "frequency": "月複数回", "use_time": "継続的", "seasonality": "季節性あり", "social_visibility": "見える", "brand_sensitivity": "高", "perishability": "該当なし"},
    "footwear": {"necessity": "準必須", "frequency": "数か月に1回", "use_time": "継続的", "social_visibility": "見える", "perishability": "該当なし"},
    "medical_goods": {"necessity": "必須", "frequency": "月複数回", "use_time": "あり・短時間", "business_view": "維持", "tax": "標準税率10%", "supplier_structure": "大手集中"},
    "medical_service": {"tangibility": "サービス", "necessity": "必須", "frequency": "月複数回", "use_time": "あり・短時間", "stockability": "買い置き不可", "business_view": "維持", "supplier_structure": "個人・小規模中心", "tax": "非課税・不課税"},
    "health_food": {"necessity": "準必須", "frequency": "月複数回", "perishability": "日持ち長い", "tax": "軽減税率8%", "use_time": "あり・短時間", "health_orientation": "高", "age_skew": "高齢寄り", "premium": "中級"},
    "transport": {"tangibility": "サービス", "necessity": "必須", "frequency": "週複数回", "use_time": "あり・短時間", "consumption_location": "移動中", "stockability": "買い置き不可", "business_view": "維持"},
    "auto": {"tangibility": "サービス", "necessity": "必須", "frequency": "月複数回", "use_time": "あり・中時間", "consumption_location": "移動中", "stockability": "買い置き不可", "urban_rural": "地方寄り", "business_view": "維持"},
    "telecom": {"tangibility": "サービス", "necessity": "必須", "frequency": "月1回", "use_time": "なし", "variability": "固定", "business_view": "解約リスク", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし", "supplier_structure": "大手集中", "trial": "初回特典あり"},
    "tuition": {"tangibility": "サービス", "necessity": "準必須", "frequency": "月1回", "use_time": "あり・長時間", "variability": "固定", "business_view": "解約リスク", "tax": "非課税・不課税", "stockability": "買い置き不可", "household": "世帯共有", "age_skew": "若年寄り"},
    "learning": {"tangibility": "サービス", "necessity": "準必須", "frequency": "月複数回", "use_time": "あり・中時間", "business_view": "解約リスク", "stockability": "買い置き不可", "age_skew": "若年寄り"},
    "leisure_goods": {"necessity": "選択的", "frequency": "月複数回", "use_time": "あり・中時間", "business_view": "獲得", "gift_nature": "贈答兼用"},
    "leisure_durable": {"necessity": "選択的", "frequency": "年数回", "use_time": "継続的", "purchase_time": "長い", "premium": "中級", "brand_sensitivity": "高", "stockability": "買い置き不可", "supplier_structure": "大手集中"},
    "print": {"necessity": "選択的", "frequency": "月複数回", "use_time": "あり・中時間", "perishability": "日持ち短い", "age_skew": "中年寄り", "business_view": "維持"},
    "leisure_service": {"tangibility": "体験", "necessity": "選択的", "frequency": "月複数回", "use_time": "あり・長時間", "consumption_location": "外出先", "companion": "家族と", "stockability": "買い置き不可", "social_visibility": "見える", "business_view": "獲得"},
    "digital": {"tangibility": "無形", "necessity": "選択的", "frequency": "月複数回", "use_time": "あり・中時間", "consumption_location": "自宅", "age_skew": "若年寄り", "business_view": "拡張", "novelty": "トレンド", "stockability": "買い置き不可", "perishability": "該当なし", "trial": "初回特典あり"},
    "subscription": {"tangibility": "無形", "necessity": "選択的", "frequency": "月1回", "use_time": "継続的", "variability": "固定", "business_view": "解約リスク", "stockability": "買い置き不可", "perishability": "該当なし", "trial": "初回特典あり", "age_skew": "若年寄り"},
    "personal_care": {"tangibility": "サービス", "necessity": "準必須", "frequency": "月複数回", "use_time": "あり・中時間", "business_view": "維持", "social_visibility": "見える", "supplier_structure": "個人・小規模中心"},
    "insurance": {"tangibility": "サービス", "necessity": "必須", "frequency": "月1回", "use_time": "なし", "variability": "固定", "business_view": "解約リスク", "tax": "非課税・不課税", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし", "supplier_structure": "大手集中"},
    "finance_fee": {"tangibility": "サービス", "necessity": "準必須", "frequency": "年数回", "use_time": "なし", "variability": "固定", "business_view": "解約リスク", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし"},
    "social": {"necessity": "準必須", "frequency": "月複数回", "use_time": "なし", "gift_nature": "贈答中心", "seasonality": "行事連動", "household": "世帯共有", "social_visibility": "見える"},
    "remittance": {"tangibility": "サービス", "necessity": "準必須", "frequency": "月1回", "use_time": "なし", "gift_nature": "贈答中心", "tax": "非課税・不課税", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし"},
    "allowance": {"necessity": "選択的", "frequency": "月1回", "use_time": "なし", "perishability": "該当なし", "stockability": "買い置き不可", "consumption_location": "該当なし"},
    "tobacco": {"necessity": "選択的", "frequency": "週複数回", "perishability": "日持ち長い", "use_time": "あり・短時間", "health_orientation": "低", "price_sensitivity": "低", "brand_sensitivity": "高"},
}

# Default purchase forms per profile (only combinations that exist).
PROFILE_FORMS = {
    "fresh": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr", "teiki_card"],
    "ingredient": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr", "teiki_card"],
    "processed": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr", "teiki_card"],
    "snack": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr"],
    "drink": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr", "teiki_card"],
    "alcohol": ["store_cash", "store_card", "store_qr", "ec_card"],
    "dining": ["face_cash", "face_card", "face_qr", "ec_reserve", "app_order"],
    "rent": ["auto_bank", "auto_card"],
    "housing_service": ["face_card", "face_cash", "ec_card", "ec_reserve"],
    "utility": ["auto_bank", "auto_card", "conv_cash"],
    "durable": ["store_card", "store_cash", "ec_card", "ec_cash"],
    "home_consumable": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr", "teiki_card"],
    "home_goods": ["store_card", "store_cash", "ec_card", "ec_qr"],
    "home_service": ["face_card", "face_cash", "ec_card"],
    "apparel": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr"],
    "footwear": ["store_cash", "store_card", "ec_card"],
    "medical_goods": ["store_cash", "store_card", "store_qr", "ec_card"],
    "medical_service": ["face_cash", "face_card"],
    "health_food": ["store_card", "store_qr", "ec_card", "teiki_card"],
    "transport": ["face_qr", "face_cash", "ec_card", "app_ticket"],
    "auto": ["store_cash", "store_card", "store_qr", "ec_card"],
    "telecom": ["auto_bank", "auto_card", "conv_cash"],
    "tuition": ["auto_bank", "auto_card", "conv_cash", "bank_year"],
    "learning": ["face_card", "face_cash", "ec_card", "auto_card"],
    "leisure_goods": ["store_cash", "store_card", "store_qr", "ec_card", "ec_qr"],
    "leisure_durable": ["store_card", "store_cash", "ec_card", "ec_cash"],
    "print": ["store_cash", "store_card", "ec_card", "auto_card"],
    "leisure_service": ["ec_card", "face_card", "face_cash", "ec_reserve", "auto_card"],
    "digital": ["app_inapp", "ec_card", "ec_qr", "auto_platform"],
    "subscription": ["auto_card", "auto_platform", "auto_bank", "auto_year"],
    "personal_care": ["face_card", "face_cash", "ec_card", "store_card"],
    "insurance": ["auto_bank", "auto_card", "conv_cash", "auto_year", "bank_year"],
    "finance_fee": ["auto_bank", "auto_card"],
    "social": ["store_card", "store_cash", "ec_card", "face_cash"],
    "remittance": ["auto_bank", "store_cash"],
    "allowance": ["store_cash", "auto_bank"],
    "tobacco": ["store_cash", "store_card", "store_qr"],
}

# ---------------------------------------------------------------- structure
LEVEL1 = [
    {"id": "S1", "name": "本人が操作する購買", "definition": "買うかどうか、その都度本人が操作して決める支出。"},
    {"id": "S2", "name": "本人が操作しない継続支出", "definition": "契約に基づいて繰り返し支払われ、本人がその都度操作しない支出。v1で最優先に数えた「継続契約」を第1段に引き上げたもの。"},
]
DOMAINS = [
    ("D1", "食料・飲料", "S1"), ("D2", "住居まわり・日用品", "S1"), ("D3", "被服・身の回り", "S1"),
    ("D4", "交通・移動", "S1"), ("D5", "デジタル・コンテンツ", "S1"), ("D6", "教養・娯楽・体験", "S1"),
    ("D7", "保健・医療・美容", "S1"), ("D8", "教育・学習", "S1"), ("D9", "贈答・交際・その他", "S1"),
    ("D10", "住居・光熱水道（契約）", "S2"), ("D11", "通信・デジタル契約", "S2"),
    ("D12", "金融・保険", "S2"), ("D13", "教育・会員・定期便", "S2"),
]
# category id -> (name, domain)
CATEGORIES = {
    "C1.1": ("生鮮・食材・調味料", "D1"), "C1.2": ("加工食品・菓子・調理食品", "D1"),
    "C1.3": ("飲料・酒類", "D1"), "C1.4": ("外食", "D1"),
    "C2.1": ("日用品・家事雑貨", "D2"), "C2.2": ("家具・家電・寝具", "D2"), "C2.3": ("住まいのサービス", "D2"),
    "C3.1": ("衣類", "D3"), "C3.2": ("履物・被服サービス", "D3"),
    "C4.1": ("公共交通", "D4"), "C4.2": ("自家用車", "D4"), "C4.3": ("長距離移動", "D4"),
    "C5.1": ("アプリ・ゲーム課金", "D5"), "C5.2": ("書籍・デジタルコンテンツ", "D5"), "C5.3": ("ソフトウェア買い切り", "D5"),
    "C6.1": ("観る・聴く", "D6"), "C6.2": ("遊ぶ・出かける", "D6"), "C6.3": ("旅行・宿泊", "D6"),
    "C6.4": ("趣味・スポーツ・ペット用品", "D6"), "C6.5": ("教養娯楽用耐久財", "D6"),
    "C7.1": ("医療", "D7"), "C7.2": ("美容・健康", "D7"),
    "C8.1": ("学校教育", "D8"), "C8.2": ("補習・習い事（都度）", "D8"),
    "C9.1": ("贈答・交際", "D9"), "C9.2": ("仕送り・こづかい・雑費", "D9"),
    "C10.1": ("住居契約", "D10"), "C10.2": ("光熱・水道", "D10"),
    "C11.1": ("通信契約", "D11"), "C11.2": ("デジタルサブスクリプション", "D11"),
    "C12.1": ("保険", "D12"), "C12.2": ("金融・会費", "D12"),
    "C13.1": ("月謝・定期教育", "D13"), "C13.2": ("定期便・定期購読", "D13"), "C13.3": ("会員制サービス", "D13"),
}
DOMAIN_LEVEL1 = {d: s for d, _n, s in DOMAINS}


def _resolve_attrs(profile_name, item_overrides, form_id):
    attrs = dict(BASE)
    attrs.update(PROFILES[profile_name])
    if item_overrides:
        attrs.update(item_overrides)
    attrs.update(FORMS[form_id]["attrs"])
    # consistency rule: an annual-frequency contract is a yearly form,
    # not a monthly one, whatever the payment form says.
    if attrs["frequency"] == "年1回以下" and attrs["subscription_form"] == "月額":
        attrs["subscription_form"] = "年額"
    return attrs


def build():
    from taxonomy_items import ITEMS

    items, leaves = [], []
    for idx, entry in enumerate(ITEMS, start=1):
        name, anchor_mid, cat_id, ticket, weight, profile = entry[:6]
        forms = entry[6] if len(entry) > 6 and entry[6] else PROFILE_FORMS[profile]
        overrides = entry[7] if len(entry) > 7 else None
        cat_name, domain = CATEGORIES[cat_id]
        item_id = f"I{idx:03d}"
        items.append({
            "id": item_id, "name": name, "anchor_mid": anchor_mid, "category": cat_id,
            "category_name": cat_name, "domain": domain, "level1": DOMAIN_LEVEL1[domain],
            "ticket_yen": ticket, "base_weight": weight, "profile": profile,
        })
        for form_id in forms:
            attrs = _resolve_attrs(profile, overrides, form_id)
            leaf_attrs = {}
            for gid in GROUP_IDS:
                value = attrs[gid]
                entry_attr = {"value": value, "provisional": gid in PROVISIONAL_GROUPS}
                if gid in PROVISIONAL_GROUPS:
                    entry_attr["reason"] = dict((g[0], g[3]) for g in ATTRIBUTE_GROUPS)[gid]
                leaf_attrs[gid] = entry_attr
            leaves.append({
                "id": f"{item_id}-{form_id}", "name": f"{name}（{FORMS[form_id]['label']}）",
                "item": item_id, "item_name": name, "form": form_id, "form_label": FORMS[form_id]["label"],
                "category": cat_id, "domain": domain, "level1": DOMAIN_LEVEL1[domain],
                "anchor_mid": anchor_mid, "ticket_yen": ticket, "base_weight": weight,
                "attributes": leaf_attrs,
            })
    total_cells = len(leaves) * len(GROUP_IDS)
    provisional_cells = sum(1 for leaf in leaves for a in leaf["attributes"].values() if a["provisional"])
    hierarchy = {
        "title": "ユーザー購買タクソノミー v2: 月にどこで、どのように、時間とお金を使っているか",
        "version": "2.0",
        "design_note": "階層×属性×係数配分×再計算検証という設計は、著者の既存モデル Content Taxonomy Explorer と同じ方法による。リーフは「品目×購買形態」で、経路・支払い・意思決定の実在する組み合わせだけを分けた。",
        "level1": LEVEL1,
        "domains": [{"id": d, "name": n, "level1": s} for d, n, s in DOMAINS],
        "categories": [{"id": cid, "name": n, "domain": d, "level1": DOMAIN_LEVEL1[d]} for cid, (n, d) in sorted(CATEGORIES.items())],
        "attribute_groups": [
            {"id": gid, "name": name, "labels": labels, "provisional_reason": reason}
            for gid, name, labels, reason in ATTRIBUTE_GROUPS
        ],
        "forms": FORMS,
        "items": items,
        "leaves": leaves,
        "counts": {
            "level1": len(LEVEL1), "domains": len(DOMAINS), "categories": len(CATEGORIES),
            "items": len(items), "leaves": len(leaves),
            "attribute_groups": len(ATTRIBUTE_GROUPS),
            "attribute_labels": sum(len(g[2]) for g in ATTRIBUTE_GROUPS),
            "attribute_cells": total_cells,
            "attribute_cells_filled": total_cells,
            "attribute_cells_provisional": provisional_cells,
        },
    }
    out = PROJECT_ROOT / "data" / "hierarchy.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(hierarchy, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"items={len(items)} leaves={len(leaves)} groups={len(ATTRIBUTE_GROUPS)} cells={total_cells} provisional={provisional_cells}")
    return hierarchy


if __name__ == "__main__":
    build()
