"""Deterministic per-patient date shifting (PS3.15 Retain Modified Dates).

The headline guarantee for longitudinal cohorts: a patient's studies are all
moved by the SAME offset, so inter-study intervals survive while the absolute
calendar position is hidden. These tests pin that property plus the fail-safes
(salt required, provenance stamped, verifier not tripped by retained dates).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from pydicom import dcmread

from dcm_anon import UIDMapper, anonymize_file, main
from dcm_anon.dateshift import shift_dates
from dcm_anon.pipeline import AnonymizationConfig, anonymize_path
from tests.conftest import _make_synthetic_dcm

_SALT = "cohort-A-secret"


def _variant(path: Path, **attrs: object) -> Path:
    _make_synthetic_dcm(path)
    ds = dcmread(path)
    for key, value in attrs.items():
        setattr(ds, key, value)
    ds.save_as(path, enforce_file_format=True)
    return path


def _anon(src: Path, dst: Path, **kwargs: object) -> Path:
    anonymize_file(src, dst, UIDMapper(salt=_SALT), date_shift=True, **kwargs)  # type: ignore[arg-type]
    return dst


class TestDeterministicOffset:
    def test_offset_is_stable_per_patient(self) -> None:
        m = UIDMapper(salt=_SALT)
        assert m.date_offset_days("MRN-1", 365) == m.date_offset_days("MRN-1", 365)

    def test_offset_within_window(self) -> None:
        m = UIDMapper(salt=_SALT)
        for key in ("MRN-1", "MRN-2", "MRN-3", "abc", "999"):
            assert -30 <= m.date_offset_days(key, 30) <= 30

    def test_distinct_patients_generally_differ(self) -> None:
        m = UIDMapper(salt=_SALT)
        offsets = {m.date_offset_days(f"MRN-{i}", 365) for i in range(20)}
        assert len(offsets) > 1

    def test_offset_requires_salt(self) -> None:
        with pytest.raises(ValueError):
            UIDMapper().date_offset_days("MRN-1", 365)


class TestShiftedDatesInOutput:
    def test_dates_shifted_not_removed(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm", PatientID="MRN-1", StudyDate="20231105")
        out = _anon(src, tmp_path / "out.dcm")
        ds = dcmread(out)
        assert "StudyDate" in ds and ds.StudyDate  # present, not blanked
        m = UIDMapper(salt=_SALT)
        offset = m.date_offset_days("MRN-1", 365)
        expected = date(2023, 11, 5).toordinal() + offset
        assert date(*_ymd(str(ds.StudyDate))).toordinal() == expected

    def test_interval_between_studies_preserved(self, tmp_path: Path) -> None:
        a = _variant(tmp_path / "a.dcm", PatientID="MRN-7", StudyDate="20230101")
        b = _variant(tmp_path / "b.dcm", PatientID="MRN-7", StudyDate="20230131")  # +30d
        oa = dcmread(_anon(a, tmp_path / "oa.dcm"))
        ob = dcmread(_anon(b, tmp_path / "ob.dcm"))
        delta = date(*_ymd(str(ob.StudyDate))).toordinal() - date(*_ymd(str(oa.StudyDate))).toordinal()
        assert delta == 30

    def test_datetime_time_tail_preserved(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm", PatientID="MRN-1",
                       AcquisitionDateTime="20231105131415.000000")
        ds = dcmread(_anon(src, tmp_path / "out.dcm"))
        assert str(ds.AcquisitionDateTime)[8:].startswith("131415")

    def test_provenance_code_113107_written(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm", PatientID="MRN-1")
        ds = dcmread(_anon(src, tmp_path / "out.dcm"))
        codes = {item.CodeValue for item in ds.DeidentificationMethodCodeSequence}
        assert "113107" in codes


class TestFailSafes:
    def test_anonymize_file_requires_salt(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm")
        with pytest.raises(ValueError):
            anonymize_file(src, tmp_path / "out.dcm", UIDMapper(), date_shift=True)

    def test_cli_date_shift_without_salt_is_usage_error(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm")
        rc = main([str(src), str(tmp_path / "out"), "--date-shift", "--quiet"])
        assert rc == 2

    def test_cli_date_shift_with_salt_succeeds(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm", StudyDescription="Chest CT")
        rc = main([str(src), str(tmp_path / "out"),
                   "--date-shift", "--salt", _SALT, "--quiet"])
        assert rc == 0

    def test_cli_date_shift_with_hipaa_manifest_is_rejected(self, tmp_path: Path) -> None:
        # Retaining dates under a Safe-Harbor manifest would be a false claim.
        src = _variant(tmp_path / "in.dcm", StudyDescription="Chest CT")
        rc = main([str(src), str(tmp_path / "out"), "--date-shift", "--salt", _SALT,
                   "--manifest-mode", "hipaa", "--quiet"])
        assert rc == 2

    def test_cli_date_shift_with_gdpr_manifest_is_allowed(self, tmp_path: Path) -> None:
        src = _variant(tmp_path / "in.dcm", StudyDescription="Chest CT")
        rc = main([str(src), str(tmp_path / "out"), "--date-shift", "--salt", _SALT,
                   "--manifest-mode", "gdpr", "--verify-output", "--quiet"])
        assert rc == 0


class TestPipelineInteg:
    def test_path_level_shift_consistent_across_directory(self, tmp_path: Path) -> None:
        src = tmp_path / "in"
        src.mkdir()
        _variant(src / "v1.dcm", PatientID="MRN-9", StudyDate="20200101")
        _variant(src / "v2.dcm", PatientID="MRN-9", StudyDate="20200301")
        cfg = AnonymizationConfig(salt=_SALT, date_shift=True)
        anonymize_path(src, tmp_path / "out", config=cfg)
        d1 = dcmread(tmp_path / "out" / "v1.dcm")
        d2 = dcmread(tmp_path / "out" / "v2.dcm")
        # 2020 is a leap year: Jan 1 -> Mar 1 is 60 days.
        delta = date(*_ymd(str(d2.StudyDate))).toordinal() - date(*_ymd(str(d1.StudyDate))).toordinal()
        assert delta == 60

    def test_nested_sequence_dates_are_shifted(self, tmp_path: Path) -> None:
        offset = 10
        from pydicom.dataset import Dataset
        from pydicom.sequence import Sequence
        ds = Dataset()
        item = Dataset()
        item.StudyDate = "20230101"
        ds.RequestAttributesSequence = Sequence([item])
        touched = shift_dates(ds, offset)
        assert str(ds.RequestAttributesSequence[0].StudyDate) == "20230111"
        assert any("SHIFT(DA)" in t for t in touched)


def _ymd(da: str) -> tuple[int, int, int]:
    return int(da[:4]), int(da[4:6]), int(da[6:8])
