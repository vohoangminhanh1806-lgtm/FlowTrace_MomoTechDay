"""Định dạng hiển thị dùng chung."""
import math

import pandas as pd

from engine import STATUS, STATUS_COLOR


def vnd(x) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{x:,.0f} đ".replace(",", ".")


def signed_vnd(x) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return ("+" if x > 0 else "") + vnd(x)


def dt(x) -> str:
    return "—" if pd.isna(x) else pd.Timestamp(x).strftime("%d/%m/%Y %H:%M")


def status_label(code: str) -> str:
    return STATUS.get(code, code)


def badge(code: str) -> str:
    c = STATUS_COLOR.get(code, "#64748b")
    return (f'<span style="background:{c}1a;color:{c};border:1px solid {c}55;border-radius:999px;'
            f'padding:2px 10px;font-size:0.85rem;font-weight:600">{status_label(code)}</span>')


def severity(score: float) -> tuple[str, str]:
    if score >= 0.7:
        return "Cao", "#dc2626"
    if score >= 0.45:
        return "Trung bình", "#f59e0b"
    return "Thấp", "#64748b"


def pct(a, b) -> str:
    return f"{(a / b * 100):.0f}%" if b else "—"
