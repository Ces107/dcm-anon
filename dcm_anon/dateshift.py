"""Consistent per-patient date shifting (PS3.15 Retain Longitudinal Temporal
Information — Modified Dates Option, CID 7050 code 113107).

The default profile *removes* dates, which destroys the time axis a longitudinal
or multi-visit cohort is built on. This module instead **shifts** every DA/DT
value by a single, deterministic, per-patient offset (derived by
:meth:`UIDMapper.date_offset_days` from the salt), so that:

- intervals between a patient's studies are preserved exactly (visit 2 minus
  visit 1 is unchanged), and
- the absolute calendar position is moved by an amount no one can recover
  without the salt.

This is a GDPR-oriented pseudonymisation control. It is deliberately NOT applied
under the default (date-removing) profile, and it is incompatible with HIPAA
Safe Harbor, which mandates removal of dates more specific than the year
(§164.514(b)(2)(i)(C)) — the CLI/manifest say so rather than over-claiming.

The shift operates by VR (DA, DT), recursing into sequences, so it reaches
date elements the flat tag table does not enumerate (deny-by-default for dates,
the same posture the rest of the pipeline takes).
"""
from __future__ import annotations

from datetime import date, timedelta

from pydicom.dataset import Dataset

# VRs that carry a calendar date we can shift. TM (time-of-day) is NOT shifted:
# a wall-clock time is not on the longitudinal axis and shifting it buys nothing.
_DATE_VR = "DA"
_DATETIME_VR = "DT"


def _shift_da(value: str, offset_days: int) -> str | None:
    """Shift a DICOM DA value (``YYYYMMDD``). Return the shifted string, or
    ``None`` if the value is empty / not a parseable date (left untouched)."""
    text = value.strip()
    if len(text) < 8 or not text[:8].isdigit():
        return None
    try:
        base = date(int(text[:4]), int(text[4:6]), int(text[6:8]))
    except ValueError:
        return None
    shifted = base + timedelta(days=offset_days)
    return f"{shifted.year:04d}{shifted.month:02d}{shifted.day:02d}"


def _shift_dt(value: str, offset_days: int) -> str | None:
    """Shift the date portion of a DICOM DT value (``YYYYMMDD`` prefix plus an
    optional ``HHMMSS.FFFFFF&ZZXX`` tail). The time/timezone tail is preserved
    verbatim; only the calendar date moves."""
    text = value.strip()
    shifted_date = _shift_da(text[:8], offset_days)
    if shifted_date is None:
        return None
    return shifted_date + text[8:]


def _shift_element_value(value: object, vr: str, offset_days: int) -> object | None:
    """Shift a single element value (handling multi-valued DA/DT). Return the new
    value, or ``None`` if nothing parseable was found (caller leaves it as-is)."""
    shifter = _shift_da if vr == _DATE_VR else _shift_dt

    if isinstance(value, (list, tuple)):
        out: list[str] = []
        changed = False
        for member in value:
            new = shifter(str(member), offset_days)
            if new is None:
                out.append(str(member))
            else:
                out.append(new)
                changed = True
        return out if changed else None

    return shifter(str(value), offset_days)


def shift_dates(ds: Dataset, offset_days: int) -> list[str]:
    """Shift every DA/DT element in *ds* (recursing into sequences) by
    *offset_days*. In-place. Returns audit entries in the
    ``"GGGG,EEEE:SHIFT(VR)"`` form used by ``pipeline._format_touch``.

    A zero offset still rewrites the values to themselves and is logged, so the
    audit shows the option ran (a per-patient offset of 0 is a legitimate draw).
    """
    touched: list[str] = []
    for elem in ds:
        if elem.VR == "SQ" and elem.value:
            for item in elem.value:
                if isinstance(item, Dataset):
                    touched.extend(shift_dates(item, offset_days))
            continue
        if elem.VR not in (_DATE_VR, _DATETIME_VR):
            continue
        if elem.value in (None, ""):
            continue
        new_value = _shift_element_value(elem.value, elem.VR, offset_days)
        if new_value is None:
            continue
        elem.value = new_value
        touched.append(f"{elem.tag.group:04X},{elem.tag.element:04X}:SHIFT({elem.VR})")
    return touched


__all__ = ["shift_dates"]
