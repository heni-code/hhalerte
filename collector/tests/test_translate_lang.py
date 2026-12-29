import time
from gpa.translate import Translator


class Step:
    def __init__(self, fail=False, tag="X"): self.fail, self.tag, self.calls = fail, tag, 0
    def translate(self, s):
        self.calls += 1
        if self.fail: raise RuntimeError("boom")
        return f"{self.tag}:{s}"


def make(zh_fail=False, budget=1800):
    t = Translator(budget_seconds=budget)
    t._t, t._loaded = Step(tag="FR"), True              # anglais -> français
    t._via["zh"] = Step(fail=zh_fail, tag="EN")          # chinois -> anglais
    return t


def test_chinese_goes_through_english():
    assert make().to_french("你好。", "zh") == "FR:EN:你好。"


def test_chinese_failures_do_not_break_english():
    t = make(zh_fail=True)
    for _ in range(4):
        assert t.to_french("你好", "zh") is None
    assert "zh" in t._broken and t._via["zh"].calls == 3        # coupée après 3 échecs, pour le chinois seulement
    assert t.to_french("Hello.", "en") == "FR:Hello."


def test_budget_is_per_language():
    t = make(budget=0.05)
    assert t.to_french("Hello.", "en") is not None
    time.sleep(0.1)
    assert t.to_french("Hello again.", "en") is None            # budget anglais épuisé…
    assert t.to_french("你好", "zh") is not None                  # …mais pas celui du chinois


def test_missing_model_is_tried_once():
    t = Translator(budget_seconds=60)
    t._t, t._loaded = Step(tag="FR"), True
    t._via["ja"] = None                                          # tentative déjà faite et échouée
    assert t.to_french("こんにちは", "ja") is None
