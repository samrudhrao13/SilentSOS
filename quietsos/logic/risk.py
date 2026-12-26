"""The four risk levels. Pure logic.

  no signal, no second person  -> NORMAL   (nothing is saved)
  second person only           -> LOW      (logged, NO alert, no clip)
  secret signal only           -> HIGH     (alert)
  signal + second person       -> CRITICAL (alert)
"""
from dataclasses import dataclass, field
from enum import Enum


class Risk(str, Enum):
    NORMAL = "NORMAL"
    LOW = "LOW"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class Assessment:
    level: Risk
    reasons: list = field(default_factory=list)


def assess(signal: bool, second_person: bool, second_seconds: float = 0.0) -> Assessment:
    reasons = []
    if signal:
        reasons.append("Secret head-movement sequence detected")
    if second_person:
        reasons.append(f"Second person close to the user for {second_seconds:.1f} s")
    if signal and second_person:
        level = Risk.CRITICAL
    elif signal:
        level = Risk.HIGH
    elif second_person:
        level = Risk.LOW
    else:
        level = Risk.NORMAL
    return Assessment(level, reasons)


def is_alert(level: Risk) -> bool:
    return level in (Risk.HIGH, Risk.CRITICAL)
