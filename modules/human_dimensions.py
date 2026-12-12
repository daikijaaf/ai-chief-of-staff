"""Human dimensions registry: languages, religions, countries/cultures,
academic disciplines, life/industry domains, collection sources.

General knowledge only, source-labeled, uncertainty-flagged. NEVER infer
an individual's language, nationality, religion, culture, or any other
dimension from name, appearance, or group signals. Dimensions apply to
a person only as self-declared. Stdlib only; heuristics, not understanding.
"""
LANGS={
 "en": {
  "name": "English",
  "script": "Latin",
  "register": "formal/informal, directness varies by country"
 },
 "fr": {
  "name": "French",
  "script": "Latin",
  "register": "vous/tu distinction; formal default in business"
 },
 "ar": {
  "name": "Arabic",
  "script": "Arabic",
  "register": "MSA for business; dialects (incl. Tunisian) for rapport; right-to-left"
 },
 "ja": {
  "name": "Japanese",
  "script": "Kanji/Kana",
  "register": "keigo levels; indirect requests; plain vs polite never mixed"
 },
 "zh": {
  "name": "Chinese",
  "script": "Han",
  "register": "Simplified/Traditional by region; honorifics light, titles matter"
 },
 "ko": {
  "name": "Korean",
  "script": "Hangul",
  "register": "speech levels (jondaenmal); age/status-sensitive address"
 },
 "es": {
  "name": "Spanish",
  "script": "Latin",
  "register": "usted/tu by country and formality"
 },
 "it": {
  "name": "Italian",
  "script": "Latin",
  "register": "Lei/tu distinction; formal default with strangers"
 },
 "de": {
  "name": "German",
  "script": "Latin",
  "register": "Sie/du distinction; direct, precise business style"
 },
 "hi": {
  "name": "Hindi",
  "script": "Devanagari",
  "register": "aap/tum/tu levels; Hinglish common in business"
 }
}
NEGATION={"en": ["do not", "never", "avoid", "without"], "fr": ["ne ", "pas", "jamais", "sans", "éviter"], "ar": ["لا ", "لن ", "ممنوع", "بدون"], "ja": ["しない", "ではない", "禁止", "避け"], "zh": ["不", "没有", "不要", "禁止"], "ko": ["하지 마", "아니", "금지", "없이"], "es": ["no ", "nunca", "sin ", "evitar"], "it": ["non ", "mai", "senza", "evitare"], "de": ["nicht", "nie", "ohne", "vermeiden"], "hi": ["नहीं", "मत ", "बिना", "कभी नहीं"]}
KIND_MARKERS={"en": {"action": ["please review", "please send", "action:"], "question": ["could you confirm", "what is", "?"], "decision": ["we decided", "decision:"], "risk": ["risk:", "may delay", "concern"], "commitment": ["we will deliver", "i promise"], "watchlist": ["monitor", "watch "]}, "fr": {"action": ["veuillez vérifier", "veuillez envoyer"], "question": ["pouvez-vous confirmer", "quel est", "?"], "decision": ["nous avons décidé"], "risk": ["risque:", "peut retarder"], "commitment": ["nous livrerons"], "watchlist": ["surveiller"]}, "ar": {"action": ["يرجى مراجعة", "يرجى إرسال"], "question": ["هل يمكنك تأكيد", "ما هو", "؟"], "decision": ["قررنا"], "risk": ["خطر:", "قد يتأخر"], "commitment": ["سنسلّم"], "watchlist": ["مراقبة"]}, "ja": {"action": ["確認してください", "送ってください"], "question": ["確認いただけますか", "ですか", "？"], "decision": ["決定しました"], "risk": ["リスク：", "遅れる可能性"], "commitment": ["必ず納品します"], "watchlist": ["監視"]}, "zh": {"action": ["检查", "发送"], "question": ["能否确认", "是什么", "？"], "decision": ["我们决定"], "risk": ["风险：", "可能延迟"], "commitment": ["交付报告"], "watchlist": ["监控"]}, "ko": {"action": ["확인해 주세요", "보내 주세요"], "question": ["확인해 주시겠습니까", "무엇입니까", "?"], "decision": ["결정했습니다"], "risk": ["위험:", "지연될 수"], "commitment": ["납품하겠습니다"], "watchlist": ["모니터링"]}, "es": {"action": ["por favor revise", "por favor envíe"], "question": ["podría confirmar", "cuál es", "?"], "decision": ["decidimos"], "risk": ["riesgo:", "puede retrasar"], "commitment": ["entregaremos"], "watchlist": ["vigilar"]}, "it": {"action": ["si prega di verificare", "si prega di inviare"], "question": ["può confermare", "qual è", "?"], "decision": ["abbiamo deciso"], "risk": ["rischio:", "può ritardare"], "commitment": ["consegneremo"], "watchlist": ["monitorare"]}, "de": {"action": ["bitte prüfen", "bitte senden"], "question": ["können sie bestätigen", "was ist", "?"], "decision": ["wir haben entschieden"], "risk": ["risiko:", "kann sich verzögern"], "commitment": ["wir liefern"], "watchlist": ["überwachen"]}, "hi": {"action": ["जांचें", "भेजें"], "question": ["क्या आप पुष्टि कर सकते हैं", "क्या है", "?"], "decision": ["निर्णय लिया"], "risk": ["जोखिम:", "देरी हो सकती"], "commitment": ["वितरित करेंगे"], "watchlist": ["निगरानी"]}}
TEMPLATES={"action": {"en": "Please review the budget by Friday.", "fr": "Veuillez vérifier le budget avant vendredi.", "ar": "يرجى مراجعة الميزانية قبل يوم الجمعة.", "ja": "金曜日までに予算を確認してください。", "zh": "请在周五之前检查预算。", "ko": "금요일까지 예산을 확인해 주세요.", "es": "Por favor revise el presupuesto antes del viernes.", "it": "Si prega di verificare il budget entro venerdì.", "de": "Bitte prüfen Sie das Budget bis Freitag.", "hi": "कृपया शुक्रवार तक बजट की जांचें।"}, "question": {"en": "Could you confirm the deadline?", "fr": "Pouvez-vous confirmer la date limite ?", "ar": "هل يمكنك تأكيد الموعد النهائي؟", "ja": "締切を確認いただけますか？", "zh": "能否确认截止日期？", "ko": "마감일을 확인해 주시겠습니까?", "es": "¿Podría confirmar la fecha límite?", "it": "Può confermare la scadenza?", "de": "Können Sie die Frist bestätigen?", "hi": "क्या आप समय सीमा की पुष्टि कर सकते हैं?"}, "decision": {"en": "We decided to launch in March.", "fr": "Nous avons décidé de lancer en mars.", "ar": "قررنا الإطلاق في مارس.", "ja": "3月に開始することを決定しました。", "zh": "我们决定在三月推出。", "ko": "3월에 출시하기로 결정했습니다.", "es": "Decidimos lanzar en marzo.", "it": "Abbiamo deciso di lanciare a marzo.", "de": "Wir haben entschieden, im März zu starten.", "hi": "हमने मार्च में लॉन्च करने का निर्णय लिया।"}, "risk": {"en": "Risk: delivery may delay by two weeks.", "fr": "Risque : la livraison peut retarder de deux semaines.", "ar": "خطر: قد يتأخر التسليم أسبوعين.", "ja": "リスク：納品が2週間遅れる可能性があります。", "zh": "风险：交付可能延迟两周。", "ko": "위험: 납품이 2주 지연될 수 있습니다.", "es": "Riesgo: la entrega puede retrasar dos semanas.", "it": "Rischio: la consegna può ritardare di due settimane.", "de": "Risiko: Die Lieferung kann sich um zwei Wochen verzögern.", "hi": "जोखिम: डिलीवरी में दो सप्ताह की देरी हो सकती है।"}, "commitment": {"en": "We will deliver the report on Monday.", "fr": "Nous livrerons le rapport lundi.", "ar": "سنسلّم التقرير يوم الاثنين.", "ja": "月曜日に報告書を必ず納品します。", "zh": "我们将在周一交付报告。", "ko": "월요일에 보고서를 납품하겠습니다.", "es": "Entregaremos el informe el lunes.", "it": "Consegneremo il rapporto lunedì.", "de": "Wir liefern den Bericht am Montag.", "hi": "हम सोमवार को रिपोर्ट वितरित करेंगे।"}, "watchlist": {"en": "Monitor competitor pricing weekly.", "fr": "Surveiller les prix des concurrents chaque semaine.", "ar": "مراقبة أسعار المنافسين أسبوعيا.", "ja": "競合価格を毎週監視してください。", "zh": "每周监控竞争对手价格。", "ko": "경쟁사 가격을 매주 모니터링하세요.", "es": "Vigilar los precios de la competencia semanalmente.", "it": "Monitorare i prezzi dei concorrenti settimanalmente.", "de": "Überwachen Sie die Wettbewerbspreise wöchentlich.", "hi": "प्रतिस्पर्धी कीमतों की साप्ताहिक निगरानी करें।"}, "none": {"en": "The weather is pleasant today.", "fr": "Le temps est agréable aujourd'hui.", "ar": "الطقس لطيف اليوم.", "ja": "今日は良い天気です。", "zh": "今天天气很好。", "ko": "오늘 날씨가 좋습니다.", "es": "El clima es agradable hoy.", "it": "Il tempo è piacevole oggi.", "de": "Das Wetter ist heute angenehm.", "hi": "आज मौसम सुहावना है।"}}
RELIGIONS={
 "buddhism": {
  "holidays": [
   "Vesak",
   "Magha Puja",
   "Asalha Puja",
   "Uposatha days (lunar)"
  ],
  "etiquette": "Temples: modest dress, shoes off, do not point feet at Buddha images or monks; monks may not touch money or women (Theravada).",
  "dietary": "Many monks/observant laypeople vegetarian; varies widely by country and school. Never assume.",
  "observance": "Meditation, merit-making, alms; calendar lunar in many countries."
 },
 "shinto": {
  "holidays": [
   "New Year (Hatsumode)",
   "Setsubun",
   "Shichi-Go-San",
   "local matsuri festivals"
  ],
  "etiquette": "Shrines: bow at torii, purify hands/mouth at temizuya, bow twice-clap twice-bow once at hall; quiet respect.",
  "dietary": "No general dietary prohibition; festival foods seasonal.",
  "observance": "Kami veneration, shrine visits at life milestones; often combined with Buddhist practice in Japan."
 },
 "christianity": {
  "holidays": [
   "Christmas",
   "Easter",
   "Good Friday",
   "Lent",
   "Advent",
   "local saints' days"
  ],
  "etiquette": "Churches: modest dress in some traditions, silence during services; denominations differ greatly.",
  "dietary": "Some fast in Lent; some abstain from alcohol/meat on Fridays. Never assume.",
  "observance": "Sunday worship for most; Saturday for some. Calendar Gregorian; Orthodox Easter differs."
 },
 "judaism": {
  "holidays": [
   "Shabbat (weekly)",
   "Passover",
   "Rosh Hashanah",
   "Yom Kippur",
   "Sukkot",
   "Hanukkah"
  ],
  "etiquette": "Synagogues: head covering often expected for men; do not schedule work/meetings on Shabbat for observant partners without asking.",
  "dietary": "Kosher observance varies; pork/shellfish avoided by observant; ask, never assume.",
  "observance": "Hebrew calendar; holidays begin at sunset; fasting on Yom Kippur."
 },
 "islam": {
  "holidays": [
   "Ramadan",
   "Eid al-Fitr",
   "Eid al-Adha",
   "Mawlid (varies)"
  ],
  "etiquette": "Mosques: shoes off, modest dress, gender-separated prayer areas; greetings and handshakes vary, follow the other person's lead.",
  "dietary": "Halal observance varies; pork and alcohol avoided by observant; Ramadan fasting dawn-sunset.",
  "observance": "Hijri lunar calendar; Friday congregational prayer; five daily prayers for observant."
 },
 "hinduism": {
  "holidays": [
   "Diwali",
   "Holi",
   "Navaratri",
   "Janmashtami",
   "regional festivals"
  ],
  "etiquette": "Temples: shoes off, modest dress, do not touch deities; left hand considered unclean for giving/receiving.",
  "dietary": "Many vegetarian; beef avoided by many; fasting days vary. Never assume.",
  "observance": "Puja, festivals by lunar calendar; practices vary greatly by region and family."
 }
}
DISCIPLINES=["mathematics", "physics", "chemistry", "biology", "medicine-health", "earth-science", "astronomy", "computer-science", "engineering", "economics", "business", "law", "political-science", "sociology", "psychology", "anthropology", "history", "philosophy", "linguistics", "literature", "art", "music", "education", "agriculture", "environment"]
DOMAINS=["sports", "food-cuisine", "fashion", "architecture", "transport-logistics", "energy", "space", "oceans", "climate-disasters", "military-security-studies", "media-entertainment", "games", "crafts-manufacturing", "construction", "real-estate", "tourism", "parenting-family", "aging-death-grief"]
DIMENSIONS={
 "language": "self-declared or text-observed only",
 "nationality-citizenship": "self-declared only; never infer from name/appearance",
 "religion": "self-declared only; general literacy never applied to an individual",
 "culture": "general country/region knowledge with uncertainty; individual varies",
 "academic-discipline": "self-declared or work-observed",
 "region-locality": "self-declared or general knowledge",
 "generation-age-cohort": "self-declared only; no stereotyping",
 "occupation-profession": "self-declared or work-observed",
 "industry": "work-observed",
 "family-structure": "self-declared only",
 "urban-rural": "self-declared or general knowledge",
 "accessibility-needs": "self-declared only; accommodate, never diagnose",
 "socioeconomic-context": "general knowledge only; never infer individual status"
}
SOURCES={
 "news-social": {
  "route": "hourly browser collection (existing cron)",
  "license_gate": "headlines/URLs only, no full-text republication",
  "provenance": "source URL + timestamp + hash"
 },
 "books-public-domain": {
  "route": "Project Gutenberg / national libraries",
  "license_gate": "public-domain or explicit license verified per work",
  "provenance": "work, edition, license, URL"
 },
 "academic-open-access": {
  "route": "arXiv / PubMed Central / DOAJ",
  "license_gate": "per-paper license (CC variants) recorded; no paywall bypass",
  "provenance": "DOI, license, version"
 },
 "wikipedia-wikidata": {
  "route": "Wikipedia/Wikidata dumps and APIs",
  "license_gate": "CC BY-SA attribution + share-alike on derived text; facts labeled general knowledge",
  "provenance": "page, revision, retrieved date"
 },
 "code-open-source": {
  "route": "GitHub/public repos",
  "license_gate": "repo license file required; copyleft obligations tracked",
  "provenance": "repo, commit, license"
 },
 "public-datasets": {
  "route": "government/open data portals, Kaggle public",
  "license_gate": "dataset license + personal-data check before ingest",
  "provenance": "dataset, version, license"
 },
 "video-audio-image": {
  "route": "public platforms/APIs",
  "license_gate": "per-item license (CC/public domain) verified; no scraping against terms",
  "provenance": "item URL, creator, license"
 },
 "government-statistics": {
  "route": "national statistics offices, World Bank, UN",
  "license_gate": "official terms; cite source and vintage",
  "provenance": "agency, table, vintage date"
 }
}
_REGION_NOTES={"East Asia": "Business: formality, titles, and group harmony matter; gift-giving norms vary; confirm dietary needs individually.", "Southeast Asia": "Business: relationship-first, face-saving communication; religious diversity high; confirm holidays locally.", "South Asia": "Business: hierarchy and relationship matter; festival calendar dense; dietary diversity high, ask individually.", "Middle East": "Business: relationship and hospitality central; Friday/weekend and Ramadan schedules affect timing; follow counterpart's lead on greetings.", "North Africa": "Business: relationship and hospitality; French/Arabic code-switching common; Ramadan timing matters.", "Europe": "Business: punctuality and directness vary north-south; August holidays in south; privacy law strict.", "North America": "Business: direct, time-conscious; diversity high, never generalize individuals.", "Central America": "Business: relationship and personal trust; Spanish formal address default.", "Caribbean": "Business: relationship-oriented; island logistics and hurricane season affect plans.", "South America": "Business: relationship-first, flexible time in some contexts; formal address default.", "West Africa": "Business: respect for elders/hierarchy, relationship-first; religious diversity; confirm local holidays.", "East Africa": "Business: relationship and community; mobile-money ecosystems strong in places.", "Central Africa": "Business: relationship-first; French widely used in business.", "Southern Africa": "Business: diversity high; confirm language and holiday calendars locally.", "Oceania": "Business: egalitarian style in AU/NZ; Pacific island contexts relationship and church/community central.", "Central Asia": "Business: hospitality and hierarchy; Russian still a business lingua franca in places.", "Caucasus": "Business: hospitality central; toast/feast culture in Georgia; confirm local norms.", "Europe/Asia": "Business: formality and hierarchy; confirm current legal/sanctions constraints before any work."}
_COUNTRIES=[["Japan", "East Asia", "ja", "shinto,buddhism"], ["China", "East Asia", "zh", "buddhism"], ["South Korea", "East Asia", "ko", "buddhism,christianity"], ["North Korea", "East Asia", "ko", "buddhism"], ["Taiwan", "East Asia", "zh", "buddhism"], ["Mongolia", "East Asia", "", "buddhism"], ["Hong Kong", "East Asia", "zh,en", "buddhism,christianity"], ["Thailand", "Southeast Asia", "", "buddhism"], ["Myanmar", "Southeast Asia", "", "buddhism"], ["Laos", "Southeast Asia", "fr", "buddhism"], ["Cambodia", "Southeast Asia", "fr", "buddhism"], ["Vietnam", "Southeast Asia", "fr", "buddhism,christianity"], ["Singapore", "Southeast Asia", "en,zh", "buddhism,christianity,islam,hinduism"], ["Malaysia", "Southeast Asia", "en,zh", "islam,buddhism,hinduism,christianity"], ["Indonesia", "Southeast Asia", "", "islam,christianity,hinduism,buddhism"], ["Philippines", "Southeast Asia", "en,es", "christianity,islam"], ["Brunei", "Southeast Asia", "en", "islam,buddhism"], ["India", "South Asia", "hi,en", "hinduism,islam,christianity,buddhism"], ["Nepal", "South Asia", "hi", "hinduism,buddhism"], ["Sri Lanka", "South Asia", "", "buddhism,hinduism,islam,christianity"], ["Bangladesh", "South Asia", "en", "islam,hinduism"], ["Pakistan", "South Asia", "en", "islam,hinduism,christianity"], ["Bhutan", "South Asia", "en", "buddhism,hinduism"], ["Maldives", "South Asia", "", "islam"], ["Afghanistan", "Central Asia", "", "islam"], ["Iran", "Middle East", "", "islam"], ["Turkey", "Middle East", "", "islam"], ["Saudi Arabia", "Middle East", "ar", "islam"], ["United Arab Emirates", "Middle East", "ar,en", "islam,hinduism,christianity"], ["Qatar", "Middle East", "ar,en", "islam,hinduism,christianity"], ["Kuwait", "Middle East", "ar", "islam"], ["Oman", "Middle East", "ar", "islam"], ["Bahrain", "Middle East", "ar", "islam"], ["Yemen", "Middle East", "ar", "islam"], ["Iraq", "Middle East", "ar", "islam,christianity"], ["Syria", "Middle East", "ar,fr", "islam,christianity"], ["Lebanon", "Middle East", "ar,fr,en", "islam,christianity"], ["Jordan", "Middle East", "ar", "islam,christianity"], ["Palestine", "Middle East", "ar", "islam,christianity"], ["Israel", "Middle East", "ar,en", "judaism,islam,christianity"], ["Egypt", "North Africa", "ar", "islam,christianity"], ["Libya", "North Africa", "ar,it", "islam"], ["Tunisia", "North Africa", "ar,fr", "islam,judaism"], ["Algeria", "North Africa", "ar,fr", "islam"], ["Morocco", "North Africa", "ar,fr,es", "islam,judaism"], ["Sudan", "North Africa", "ar,en", "islam,christianity"], ["Kazakhstan", "Central Asia", "", "islam,christianity"], ["Uzbekistan", "Central Asia", "", "islam"], ["Turkmenistan", "Central Asia", "", "islam"], ["Kyrgyzstan", "Central Asia", "", "islam"], ["Tajikistan", "Central Asia", "", "islam"], ["Azerbaijan", "Caucasus", "", "islam"], ["Georgia", "Caucasus", "", "christianity"], ["Armenia", "Caucasus", "", "christianity"], ["Russia", "Europe/Asia", "", "christianity,islam,buddhism,judaism"], ["United Kingdom", "Europe", "en", "christianity,islam,hinduism,judaism,buddhism"], ["Ireland", "Europe", "en", "christianity"], ["France", "Europe", "fr", "christianity,islam,judaism,buddhism"], ["Belgium", "Europe", "fr,de", "christianity,islam"], ["Netherlands", "Europe", "en", "christianity,islam"], ["Luxembourg", "Europe", "fr,de", "christianity"], ["Monaco", "Europe", "fr,it", "christianity"], ["Switzerland", "Europe", "de,fr,it", "christianity,islam"], ["Germany", "Europe", "de", "christianity,islam,judaism"], ["Austria", "Europe", "de", "christianity,islam"], ["Liechtenstein", "Europe", "de", "christianity"], ["Spain", "Europe", "es", "christianity,islam"], ["Portugal", "Europe", "", "christianity"], ["Italy", "Europe", "it", "christianity,islam"], ["San Marino", "Europe", "it", "christianity"], ["Vatican City", "Europe", "it", "christianity"], ["Malta", "Europe", "en,it", "christianity"], ["Poland", "Europe", "", "christianity"], ["Czechia", "Europe", "de", "christianity"], ["Slovakia", "Europe", "", "christianity"], ["Hungary", "Europe", "de", "christianity,judaism"], ["Romania", "Europe", "fr", "christianity"], ["Bulgaria", "Europe", "", "christianity,islam"], ["Greece", "Europe", "", "christianity"], ["Croatia", "Europe", "", "christianity"], ["Serbia", "Europe", "", "christianity,islam"], ["Bosnia and Herzegovina", "Europe", "", "islam,christianity"], ["Albania", "Europe", "it", "islam,christianity"], ["North Macedonia", "Europe", "", "christianity,islam"], ["Montenegro", "Europe", "", "christianity,islam"], ["Slovenia", "Europe", "it,de", "christianity"], ["Ukraine", "Europe", "", "christianity,judaism,islam"], ["Belarus", "Europe", "", "christianity"], ["Lithuania", "Europe", "", "christianity"], ["Latvia", "Europe", "de", "christianity"], ["Estonia", "Europe", "", "christianity"], ["Finland", "Europe", "en", "christianity"], ["Sweden", "Europe", "en", "christianity,islam"], ["Norway", "Europe", "en", "christianity"], ["Denmark", "Europe", "en,de", "christianity"], ["Iceland", "Europe", "en", "christianity"], ["Cyprus", "Europe", "en", "christianity,islam"], ["United States", "North America", "en,es", "christianity,judaism,islam,hinduism,buddhism"], ["Canada", "North America", "en,fr", "christianity,islam,hinduism,judaism,buddhism"], ["Mexico", "North America", "es", "christianity"], ["Guatemala", "Central America", "es", "christianity"], ["Honduras", "Central America", "es", "christianity"], ["El Salvador", "Central America", "es", "christianity"], ["Nicaragua", "Central America", "es", "christianity"], ["Costa Rica", "Central America", "es", "christianity"], ["Panama", "Central America", "es,en", "christianity"], ["Cuba", "Caribbean", "es", "christianity"], ["Dominican Republic", "Caribbean", "es", "christianity"], ["Puerto Rico", "Caribbean", "es,en", "christianity"], ["Haiti", "Caribbean", "fr", "christianity"], ["Jamaica", "Caribbean", "en", "christianity"], ["Trinidad and Tobago", "Caribbean", "en,hi", "christianity,hinduism,islam"], ["Guyana", "South America", "en,hi", "christianity,hinduism,islam"], ["Suriname", "South America", "", "christianity,hinduism,islam"], ["Colombia", "South America", "es", "christianity"], ["Venezuela", "South America", "es", "christianity"], ["Ecuador", "South America", "es", "christianity"], ["Peru", "South America", "es", "christianity"], ["Bolivia", "South America", "es", "christianity"], ["Chile", "South America", "es", "christianity"], ["Argentina", "South America", "es,it", "christianity,judaism"], ["Uruguay", "South America", "es", "christianity"], ["Paraguay", "South America", "es,de", "christianity"], ["Brazil", "South America", "", "christianity"], ["Senegal", "West Africa", "fr", "islam,christianity"], ["Mali", "West Africa", "fr", "islam"], ["Burkina Faso", "West Africa", "fr", "islam,christianity"], ["Niger", "West Africa", "fr", "islam"], ["Chad", "Central Africa", "fr,ar", "islam,christianity"], ["Cameroon", "Central Africa", "fr,en", "christianity,islam"], ["Ivory Coast", "West Africa", "fr", "islam,christianity"], ["Guinea", "West Africa", "fr", "islam,christianity"], ["Benin", "West Africa", "fr", "christianity,islam"], ["Togo", "West Africa", "fr", "christianity,islam"], ["Nigeria", "West Africa", "en", "islam,christianity"], ["Ghana", "West Africa", "en", "christianity,islam"], ["Mauritania", "West Africa", "ar,fr", "islam"], ["Djibouti", "East Africa", "fr,ar", "islam"], ["Somalia", "East Africa", "ar,it", "islam"], ["Ethiopia", "East Africa", "en", "christianity,islam"], ["Eritrea", "East Africa", "it,en", "christianity,islam"], ["Kenya", "East Africa", "en", "christianity,islam,hinduism"], ["Uganda", "East Africa", "en", "christianity,islam"], ["Tanzania", "East Africa", "en", "christianity,islam"], ["Rwanda", "East Africa", "fr,en", "christianity,islam"], ["Burundi", "East Africa", "fr,en", "christianity"], ["Zambia", "Southern Africa", "en", "christianity"], ["Zimbabwe", "Southern Africa", "en", "christianity"], ["South Africa", "Southern Africa", "en", "christianity,islam,hinduism,judaism"], ["Mozambique", "Southern Africa", "", "christianity,islam"], ["Angola", "Southern Africa", "", "christianity"], ["Madagascar", "Southern Africa", "fr", "christianity,islam"], ["Mauritius", "Southern Africa", "fr,en,hi", "hinduism,christianity,islam"], ["DR Congo", "Central Africa", "fr", "christianity"], ["Republic of Congo", "Central Africa", "fr", "christianity"], ["Gabon", "Central Africa", "fr", "christianity,islam"], ["Equatorial Guinea", "Central Africa", "es,fr", "christianity"], ["Comoros", "East Africa", "ar,fr", "islam"], ["Seychelles", "East Africa", "fr,en", "christianity,hinduism,islam"], ["Australia", "Oceania", "en", "christianity,islam,hinduism,buddhism,judaism"], ["New Zealand", "Oceania", "en", "christianity,hinduism,islam,buddhism"], ["Fiji", "Oceania", "en,hi", "christianity,hinduism,islam"], ["Papua New Guinea", "Oceania", "en", "christianity"], ["Solomon Islands", "Oceania", "en", "christianity"], ["Vanuatu", "Oceania", "en,fr", "christianity"], ["Samoa", "Oceania", "en", "christianity"], ["Tonga", "Oceania", "en", "christianity"], ["Kiribati", "Oceania", "en", "christianity"], ["Micronesia", "Oceania", "en", "christianity"], ["Marshall Islands", "Oceania", "en", "christianity"], ["Palau", "Oceania", "en", "christianity"], ["Nauru", "Oceania", "en", "christianity"], ["Tuvalu", "Oceania", "en", "christianity"]]

def countries():
    out=[]
    for name,region,langs,rels in _COUNTRIES:
        out.append({"country":name,"region":region,
          "languages":[x for x in langs.split(",") if x],
          "religions":[x for x in rels.split(",") if x],
          "culture_customs":_REGION_NOTES.get(region,"Confirm local norms."),
          "etiquette_business":"Confirm holidays, dietary needs, greeting and formality preferences with the individual.",
          "source":"general-knowledge-registry",
          "uncertainty":"high: varies by region/generation/urban-rural/individual; never apply to a person without self-declaration"})
    return out

def country(name):
    for c in countries():
        if c["country"].lower()==name.lower(): return c
    return None

def classify_kind(text, lang):
    """Template-marker extraction tripwire. Returns (kind, confidence)."""
    low=(text or "").lower()
    for kind,markers in KIND_MARKERS.get(lang,{}).items():
        if any(m.lower() in low for m in markers): return kind,0.8
    return "none",0.4

def gap_candidates(observed):
    """Always-evolve: unknown languages/countries/disciplines/domains in
    observed labels become gap candidates for the supervisor loop."""
    known=set(LANGS)|set(DISCIPLINES)|set(DOMAINS)|set(RELIGIONS)|{c[0].lower() for c in _COUNTRIES}
    return sorted({str(o) for o in observed if str(o).lower() not in known})

def counts():
    return {"languages":len(LANGS),"religions":len(RELIGIONS),"countries":len(_COUNTRIES),
             "disciplines":len(DISCIPLINES),"domains":len(DOMAINS),
             "dimensions":len(DIMENSIONS),"sources":len(SOURCES)}
