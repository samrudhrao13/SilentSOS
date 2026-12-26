import pytest

from silentsos.logic.risk import Risk, assess, is_alert


@pytest.mark.parametrize("signal,second,level,alert", [
    (False, False, Risk.NORMAL, False),
    (False, True, Risk.LOW, False),
    (True, False, Risk.HIGH, True),
    (True, True, Risk.CRITICAL, True),
])
def test_four_risk_rules(signal, second, level, alert):
    a = assess(signal, second, 3.4)
    assert a.level is level and is_alert(a.level) is alert


def test_reasons_match_what_was_seen():
    assert assess(False, False).reasons == []
    assert len(assess(True, False).reasons) == 1 and "head" in assess(True, False).reasons[0]
    low = assess(False, True, 3.4)
    assert len(low.reasons) == 1 and "3.4" in low.reasons[0]
    assert len(assess(True, True, 3.4).reasons) == 2


def test_low_is_not_an_alert():
    assert not is_alert(Risk.NORMAL) and not is_alert(Risk.LOW)
