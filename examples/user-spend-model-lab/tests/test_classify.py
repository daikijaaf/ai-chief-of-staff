import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: F401,E402  (builds generated artifacts if absent)

from spend_lab import classify  # noqa: E402

HIERARCHY = classify.load_hierarchy()


def rec(item, store=""):
    return classify.classify_record({"item": item, "store": store}, HIERARCHY)


class TestClassify(unittest.TestCase):
    def test_recurring_contract_forms(self):
        r = rec("電気料金", "電力会社（口座振替）")
        self.assertTrue(r["leaf"].endswith("-auto_bank"), r)
        r = rec("動画配信サブスクリプション", "アプリストア自動更新")
        self.assertTrue(r["leaf"].endswith("-auto_platform"), r)

    def test_store_name_does_not_steal_the_item(self):
        # the store text contains 英会話教室, but the purchase is the
        # monthly tuition item, not the one-off classroom item.
        r = rec("子ども英会話月謝", "英会話教室（口座振替）")
        self.assertTrue(r["leaf"].endswith("-auto_bank"), r)
        self.assertFalse(r["form_fallback"], r)

    def test_annual_insurance_form(self):
        r = rec("自動車保険", "保険会社（年払い・カード）")
        self.assertTrue(r["leaf"].endswith("-auto_year"), r)

    def test_gift_card_now_has_a_home(self):
        r = rec("ギフトカード購入", "コンビニ")
        self.assertIsNotNone(r["leaf"], r)

    def test_unknown_item_is_unclassified(self):
        r = rec("謎の物体X", "どこか")
        self.assertIsNone(r["leaf"])


if __name__ == "__main__":
    unittest.main()
