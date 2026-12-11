"""Multilingual labeled-data generator (2026-12-12).

Local template generation, no API. Languages: en, ar, zh, fr, es
(Japanese already covered by japanese-supplement-set.json and the
external sets). Each language gets a tuning set and a held-out set
with disjoint topics AND disjoint template phrasings, so held-out
scores measure whether extractor patterns generalize across wording,
not memorized templates. Template data is easier than natural chat;
scores here are an upper bound, not field accuracy.

Regenerate: python3 eval/multilingual_generate.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ["action", "decision", "question", "risk", "commitment",
         "watchlist", None]

# topic slots: (tuning topics, heldout topics) per language
TOPICS = {
    "en": (["the budget draft", "the hiring plan", "the shipping schedule",
            "the vendor contract", "the launch checklist", "the pricing page",
            "the support rota", "the data migration", "the office move",
            "the training session", "the audit report", "the roadmap review"],
           ["the invoice batch", "the design mockup", "the server upgrade",
            "the partner agreement", "the marketing brief", "the QA cycle",
            "the travel policy", "the inventory count", "the demo script",
            "the security review", "the onboarding guide", "the sales forecast"]),
    "ar": (["مسودة الميزانية", "خطة التوظيف", "جدول الشحن", "عقد المورد",
            "قائمة الإطلاق", "صفحة التسعير", "جدول الدعم", "ترحيل البيانات",
            "نقل المكتب", "جلسة التدريب", "تقرير التدقيق", "مراجعة خارطة الطريق"],
           ["دفعة الفواتير", "نموذج التصميم", "ترقية الخادم", "اتفاقية الشريك",
            "موجز التسويق", "دورة الجودة", "سياسة السفر", "جرد المخزون",
            "نص العرض", "مراجعة الأمن", "دليل الانضمام", "توقعات المبيعات"]),
    "zh": (["预算草案", "招聘计划", "出货日程", "供应商合同", "发布清单", "定价页面",
            "支持排班", "数据迁移", "办公室搬迁", "培训课程", "审计报告", "路线图评审"],
           ["发票批次", "设计稿", "服务器升级", "合作伙伴协议", "营销简报", "质量周期",
            "差旅政策", "库存盘点", "演示脚本", "安全审查", "入职指南", "销售预测"]),
    "fr": (["le projet de budget", "le plan de recrutement",
            "le calendrier d'expédition", "le contrat fournisseur",
            "la liste de lancement", "la page de tarification",
            "le planning de support", "la migration de données",
            "le déménagement du bureau", "la session de formation",
            "le rapport d'audit", "la revue de feuille de route"],
           ["le lot de factures", "la maquette de design",
            "la mise à niveau du serveur", "l'accord partenaire",
            "le brief marketing", "le cycle qualité",
            "la politique de voyage", "l'inventaire",
            "le script de démo", "la revue de sécurité",
            "le guide d'intégration", "les prévisions de ventes"]),
    "es": (["el borrador de presupuesto", "el plan de contratación",
            "el calendario de envíos", "el contrato del proveedor",
            "la lista de lanzamiento", "la página de precios",
            "el turno de soporte", "la migración de datos",
            "la mudanza de oficina", "la sesión de formación",
            "el informe de auditoría", "la revisión de la hoja de ruta"],
           ["el lote de facturas", "la maqueta de diseño",
            "la actualización del servidor", "el acuerdo con el socio",
            "el resumen de marketing", "el ciclo de calidad",
            "la política de viajes", "el inventario",
            "el guion de la demo", "la revisión de seguridad",
            "la guía de incorporación", "la previsión de ventas"]),
}

# templates[kind] = [tuning variants], [heldout variants]; {t}=topic
TEMPLATES = {
    "en": {
        "action": (["Please review {t} before Friday.",
                    "Action: update {t} today."],
                   ["Could someone check {t} this afternoon?",
                    "Please send {t} to the team."]),
        "decision": (["Decision: we approved {t}.",
                      "We decided to proceed with {t}."],
                     ["It was agreed that {t} moves forward.",
                      "Final decision on {t} is confirmed."]),
        "question": (["When will {t} be ready?",
                      "Question: who owns {t}?"],
                     ["Do we know the status of {t}?",
                      "What is blocking {t}?"]),
        "risk": (["Risk: {t} may slip by a week.",
                  "Concern: {t} could miss the deadline."],
                 ["There is a risk that {t} fails review.",
                  "{t} might delay the whole launch."]),
        "commitment": (["I will finish {t} by Thursday.",
                        "I commit to delivering {t}."],
                       ["You have my word on {t}.",
                        "I'll have {t} ready tomorrow."]),
        "watchlist": (["Watch: {t} metrics this week.",
                       "Let's monitor {t} after release."],
                      ["Keep an eye on {t} for now.",
                       "Let's track {t} daily."]),
        None: (["Thanks for the update on {t}!",
                "Nice work on {t} everyone."],
               ["The meeting about {t} was fun.",
                "Lunch after the {t} discussion?"]),
    },
    "ar": {
        "action": (["يرجى مراجعة {t} قبل يوم الجمعة.",
                    "إجراء: تحديث {t} اليوم."],
                   ["من فضلك أرسل {t} إلى الفريق.",
                    "هل يمكنك التحقق من {t} اليوم؟"]),
        "decision": (["قرار: وافقنا على {t}.",
                      "قررنا المضي قدمًا في {t}."],
                     ["تم الاتفاق على المضي في {t}.",
                      "القرار النهائي بشأن {t} مؤكد."]),
        "question": (["متى سيكون {t} جاهزًا؟",
                      "سؤال: من المسؤول عن {t}؟"],
                     ["هل نعرف حالة {t}؟",
                      "ما الذي يعيق {t}؟"]),
        "risk": (["خطر: قد يتأخر {t} أسبوعًا.",
                  "قلق: قد يفوت {t} الموعد النهائي."],
                 ["هناك خطر أن يفشل {t} في المراجعة.",
                  "قد يؤخر {t} الإطلاق بالكامل."]),
        "commitment": (["سأنهي {t} بحلول يوم الخميس.",
                        "أتعهد بتسليم {t}."],
                       ["أعدك بإنهاء {t} غدًا.",
                        "سأجهز {t} غدًا."]),
        "watchlist": (["مراقبة: مؤشرات {t} هذا الأسبوع.",
                       "دعنا نراقب {t} بعد الإطلاق."],
                      ["لنراقب {t} يوميًا.",
                       "تابع {t} في الوقت الحالي."]),
        None: (["شكرًا على التحديث بشأن {t}!",
                "عمل رائع في {t} يا فريق."],
               ["كان الاجتماع حول {t} ممتعًا.",
                "غداء بعد مناقشة {t}؟"]),
    },
    "zh": {
        "action": (["请在周五前审查{t}。",
                    "行动：今天更新{t}。"],
                   ["请把{t}发给团队。",
                    "你能今天检查一下{t}吗？"]),
        "decision": (["决定：我们批准了{t}。",
                      "我们决定推进{t}。"],
                     ["已达成一致，推进{t}。",
                      "关于{t}的最终决定已确认。"]),
        "question": (["{t}什么时候准备好？",
                      "问题：谁负责{t}？"],
                     ["我们知道{t}的状态吗？",
                      "什么在阻碍{t}？"]),
        "risk": (["风险：{t}可能会延迟一周。",
                  "担忧：{t}可能会错过截止日期。"],
                 ["{t}有无法通过审查的风险。",
                  "{t}可能会推迟整个发布。"]),
        "commitment": (["我会在周四前完成{t}。",
                        "我承诺交付{t}。"],
                       ["我保证明天完成{t}。",
                        "我明天会准备好{t}。"]),
        "watchlist": (["关注：本周{t}的指标。",
                       "让我们在发布后监控{t}。"],
                      ["让我们每天跟踪{t}。",
                       "暂时盯着{t}。"]),
        None: (["感谢关于{t}的更新！",
                "大家在{t}上做得很好。"],
               ["关于{t}的会议很有趣。",
                "讨论{t}后一起吃午饭吗？"]),
    },
    "fr": {
        "action": (["Veuillez examiner {t} avant vendredi.",
                    "Action : mettre à jour {t} aujourd'hui."],
                   ["Merci d'envoyer {t} à l'équipe.",
                    "Pouvez-vous vérifier {t} aujourd'hui ?"]),
        "decision": (["Décision : nous avons approuvé {t}.",
                      "Nous avons décidé de poursuivre {t}."],
                     ["Il a été convenu de poursuivre {t}.",
                      "La décision finale sur {t} est confirmée."]),
        "question": (["Quand {t} sera-t-il prêt ?",
                      "Question : qui est responsable de {t} ?"],
                     ["Connaissons-nous le statut de {t} ?",
                      "Qu'est-ce qui bloque {t} ?"]),
        "risk": (["Risque : {t} pourrait glisser d'une semaine.",
                  "Inquiétude : {t} pourrait manquer l'échéance."],
                 ["Il y a un risque que {t} échoue à la revue.",
                  "{t} pourrait retarder tout le lancement."]),
        "commitment": (["Je terminerai {t} d'ici jeudi.",
                        "Je m'engage à livrer {t}."],
                       ["Je vous promets {t} pour demain.",
                        "Je préparerai {t} demain."]),
        "watchlist": (["Surveillance : les indicateurs de {t} cette semaine.",
                       "Surveillons {t} après le lancement."],
                      ["Suivons {t} chaque jour.",
                       "Gardons un œil sur {t} pour le moment."]),
        None: (["Merci pour la mise à jour sur {t} !",
                "Beau travail sur {t} tout le monde."],
               ["La réunion sur {t} était agréable.",
                "Déjeuner après la discussion sur {t} ?"]),
    },
    "es": {
        "action": (["Por favor revisa {t} antes del viernes.",
                    "Acción: actualizar {t} hoy."],
                   ["Por favor envía {t} al equipo.",
                    "¿Puedes comprobar {t} hoy?"]),
        "decision": (["Decisión: aprobamos {t}.",
                      "Decidimos seguir adelante con {t}."],
                     ["Se acordó seguir adelante con {t}.",
                      "La decisión final sobre {t} está confirmada."]),
        "question": (["¿Cuándo estará listo {t}?",
                      "Pregunta: ¿quién es responsable de {t}?"],
                     ["¿Sabemos el estado de {t}?",
                      "¿Qué está bloqueando {t}?"]),
        "risk": (["Riesgo: {t} podría retrasarse una semana.",
                  "Preocupación: {t} podría perder la fecha límite."],
                 ["Existe el riesgo de que {t} no pase la revisión.",
                  "{t} podría retrasar todo el lanzamiento."]),
        "commitment": (["Terminaré {t} antes del jueves.",
                        "Me comprometo a entregar {t}."],
                       ["Te prometo {t} para mañana.",
                        "Prepararé {t} mañana."]),
        "watchlist": (["Seguimiento: indicadores de {t} esta semana.",
                       "Vigilemos {t} después del lanzamiento."],
                      ["Sigamos {t} cada día.",
                       "Mantengamos un ojo en {t} por ahora."]),
        None: (["¡Gracias por la actualización sobre {t}!",
                "Buen trabajo con {t} equipo."],
               ["La reunión sobre {t} fue agradable.",
                "¿Almuerzo después de hablar de {t}?"]),
    },
}


def build(split_index):
    rows = []
    for lang, (tuning_topics, heldout_topics) in TOPICS.items():
        topics = tuning_topics if split_index == 0 else heldout_topics
        for i, topic in enumerate(topics):
            for kind in KINDS:
                variants = TEMPLATES[lang][kind][split_index]
                line = variants[i % len(variants)].format(t=topic)
                rows.append({"line": line, "kind": kind, "lang": lang})
    # dedup within split, keep first
    seen, out = set(), []
    for row in rows:
        if row["line"] not in seen:
            seen.add(row["line"])
            out.append(row)
    return out


if __name__ == "__main__":
    tuning, heldout = build(0), build(1)
    overlap = {r["line"] for r in tuning} & {r["line"] for r in heldout}
    assert not overlap, overlap
    for name, rows in (("multilingual-tuning-set", tuning),
                       ("multilingual-heldout-set", heldout)):
        (HERE / f"{name}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
        print(name, len(rows))
