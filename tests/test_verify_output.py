"""Tests for the independent post-anonymization PHI residual scanner.

Covers the gaps left by ``test_manifest.py`` (which exercised only the
strict-OCR false-green guards): the metadata residual path, SQ recursion,
the value-cleanliness helpers, the happy pixel-OCR path via a fake
pytesseract (no system tesseract binary required), the ``VerificationResult``
status/conclusive/coverage logic, sampling, the empty-directory case, and a
regression guard locking the CF-18 HIPAA Safe-Harbor category corrections
((R) catch-all, not (Q); device serial numbers are (M), not (N)).
"""
from __future__ import annotations

from pathlib import Path

import pytest
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import UID, ExplicitVRLittleEndian, generate_uid

from dcm_anon import verify_output as vo
from dcm_anon.verify_output import (
    INDEPENDENT_PHI_TAGS,
    Residual,
    VerificationResult,
    scan_outputs,
)


# --------------------------------------------------------------------------- #
# Fixtures / helpers
# --------------------------------------------------------------------------- #
def _base_dataset(path: Path, *, num_frames: int = 1) -> FileDataset:
    """A minimal, schema-valid CT object with pixel data but no PHI tags."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sop_uid = generate_uid()
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = UID("1.2.840.10008.5.1.4.1.1.2")
    meta.MediaStorageSOPInstanceUID = UID(sop_uid)
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = FileDataset(str(path), Dataset(), file_meta=meta, preamble=b"\0" * 128)
    ds.SOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    ds.SOPInstanceUID = sop_uid
    ds.Modality = "CT"
    ds.Rows = 4
    ds.Columns = 4
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 12
    ds.HighBit = 11
    ds.PixelRepresentation = 0
    if num_frames > 1:
        ds.NumberOfFrames = str(num_frames)
    ds.PixelData = b"\x00\x00" * (4 * 4 * num_frames)
    return ds


def _write_clean(path: Path, *, num_frames: int = 1) -> Path:
    """Write a DICOM with no residual PHI in the independent tag list."""
    ds = _base_dataset(path, num_frames=num_frames)
    ds.save_as(path, enforce_file_format=True)
    return path


def _write_dirty(path: Path) -> Path:
    """Write a DICOM whose top-level tags still carry PHI."""
    ds = _base_dataset(path)
    ds.PatientName = "DOE^JOHN"
    ds.PatientID = "MRN-12345"
    ds.AccessionNumber = "ACC-98765"
    ds.save_as(path, enforce_file_format=True)
    return path


def _write_clean_with_dirty_sequence(path: Path) -> Path:
    """Top-level clean, but PHI survives inside a nested sequence item."""
    ds = _base_dataset(path)
    item = Dataset()
    item.AccessionNumber = "REF-ACC-11111"  # (0008,0050), in the PHI list
    ds.RequestAttributesSequence = Sequence([item])
    ds.save_as(path, enforce_file_format=True)
    return path


def _write_shifted_dates_with_dirty_name(path: Path) -> Path:
    """A retained-dates output: real (shifted) StudyDate present, plus a PHI name
    that MUST still be caught — date retention must not blind the scan to names."""
    ds = _base_dataset(path)
    ds.StudyDate = "20240312"      # intentionally retained (shifted) date
    ds.PatientName = "DOE^JOHN"    # genuine residual PHI
    ds.save_as(path, enforce_file_format=True)
    return path


def test_retained_dates_not_flagged_but_names_still_are(tmp_path: Path) -> None:
    _write_shifted_dates_with_dirty_name(tmp_path / "a.dcm")
    res = scan_outputs(tmp_path, dates_retained=True)
    cats = {r.hipaa_category for r in res.residuals}
    # Shifted dates are intentional under Retain-Modified-Dates: not residuals.
    assert not any(c.startswith("(C)") for c in cats)
    # The name is real PHI and independence over names is preserved.
    assert any(c.startswith("(A)") for c in cats)


def test_dates_flagged_by_default(tmp_path: Path) -> None:
    _write_shifted_dates_with_dirty_name(tmp_path / "a.dcm")
    res = scan_outputs(tmp_path)  # dates_retained defaults to False
    assert any(r.hipaa_category.startswith("(C)") for r in res.residuals)


class _FakeTesseract:
    """Stand-in for pytesseract: a usable version probe + scripted OCR text."""

    def __init__(self, text: str) -> None:
        self._text = text

    def get_tesseract_version(self) -> str:
        return "5.3.0"

    def image_to_string(self, _image: object) -> str:
        return self._text


# --------------------------------------------------------------------------- #
# Metadata residual path
# --------------------------------------------------------------------------- #
def test_dirty_metadata_is_flagged(tmp_path: Path) -> None:
    _write_dirty(tmp_path / "a.dcm")
    result = scan_outputs(tmp_path)
    assert result.files_scanned == 1
    assert not result.passed
    assert result.conclusive  # it DID scan a file; the failure is real PHI
    flagged = {r.tag_label for r in result.residuals}
    assert "PatientName" in flagged
    assert "PatientID" in flagged
    assert "AccessionNumber" in flagged
    assert all(r.layer == "metadata" for r in result.residuals)
    assert "FAILED" in result.status


def test_clean_output_passes(tmp_path: Path) -> None:
    _write_clean(tmp_path / "clean.dcm")
    result = scan_outputs(tmp_path)
    assert result.residuals == []
    assert result.passed
    assert result.status == "PASSED (no PHI residuals detected)"


def test_phi_inside_sequence_is_flagged(tmp_path: Path) -> None:
    """SQ recursion: a manifest must not read passed=True while PHI hides in a
    nested dataset."""
    _write_clean_with_dirty_sequence(tmp_path / "seq.dcm")
    result = scan_outputs(tmp_path)
    assert not result.passed
    assert any(r.tag_label == "AccessionNumber" for r in result.residuals)


def test_value_excerpt_is_truncated(tmp_path: Path) -> None:
    ds = _base_dataset(tmp_path / "long.dcm")
    ds.PatientComments = "X" * 200
    ds.save_as(tmp_path / "long.dcm", enforce_file_format=True)
    result = scan_outputs(tmp_path)
    excerpt = next(r.value_excerpt for r in result.residuals if r.tag_label == "PatientComments")
    assert len(excerpt) == 64


# --------------------------------------------------------------------------- #
# Cleanliness helpers
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("placeholder", ["", " ", "ANON", "anon", "19000101", "0"])
def test_placeholders_are_clean(placeholder: str) -> None:
    clean, excerpt = vo._value_is_clean(placeholder, "PatientName")
    assert clean
    assert excerpt == ""


@pytest.mark.parametrize("residual", ["ANONYMOUS", "REMOVED", "Smith^John"])
def test_freetext_words_are_flagged_not_silently_cleaned(residual: str) -> None:
    """The accept-set is restricted to the exact placeholders the tool emits.
    Words it never writes (ANONYMOUS / REMOVED) must be FLAGGED, not waved
    through by a loose string match — that is the false-green the independent
    scan exists to prevent."""
    clean, excerpt = vo._value_is_clean(residual, "PatientName")
    assert not clean
    assert excerpt == residual


def test_none_value_is_clean() -> None:
    assert vo._value_is_clean(None, "PatientName") == (True, "")


def test_deid_pseudonym_is_clean() -> None:
    assert vo._is_deid_pseudonym("ANON^DEADBEEF")
    assert vo._is_deid_pseudonym("DEID-0123ABCD")
    # A real-looking value must NOT be mistaken for a synthetic pseudonym.
    assert not vo._is_deid_pseudonym("ANONYMOUS DONOR")
    clean, _ = vo._value_is_clean("ANON^DEADBEEF", "PatientID")
    assert clean


def test_uid_remap_accepted_only_for_uid_labels() -> None:
    uid_like = "1.2.826.0.1.3680043.8.498.1234567890"
    assert vo._is_uid_remapped(uid_like)
    assert not vo._is_uid_remapped("MRN-12345")
    # The UID heuristic only applies to tags whose label mentions UID; a plain
    # value of UID shape on a non-UID tag is still flagged.
    clean_uid_tag, _ = vo._value_is_clean(uid_like, "ReferencedSOPInstanceUID")
    assert clean_uid_tag
    flagged, _ = vo._value_is_clean(uid_like, "PatientID")
    assert not flagged


# --------------------------------------------------------------------------- #
# Pixel-OCR happy path (fake pytesseract; no system binary needed)
# --------------------------------------------------------------------------- #
def test_pixel_ocr_flags_burned_in_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_clean(tmp_path / "pix.dcm")
    fake = _FakeTesseract("Patient DOB 1990-01-01 MRN 123456789")
    monkeypatch.setattr(vo, "_try_pytesseract", lambda: fake)
    result = scan_outputs(tmp_path, pixel_ocr=True, strict_ocr=True)
    pixel_hits = [r for r in result.residuals if r.layer == "pixel"]
    assert pixel_hits
    assert all(r.tag == "(pixel)" for r in pixel_hits)
    assert all(r.tag_label == "BurnedInPixelText" for r in pixel_hits)
    # CF-18: burned-in text is the (R) catch-all, never the wrong (Q).
    assert all(r.hipaa_category.startswith("(R)") for r in pixel_hits)
    assert result.pixel_ocr_enabled and result.pixel_ocr_available


def test_pixel_ocr_multiframe_selects_mid_slice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3-frame volume: the scanner OCRs the middle slice (ndim==3 branch)."""
    _write_clean(tmp_path / "vol.dcm", num_frames=3)
    fake = _FakeTesseract("no phi here")
    monkeypatch.setattr(vo, "_try_pytesseract", lambda: fake)
    result = scan_outputs(tmp_path, pixel_ocr=True, strict_ocr=True)
    assert result.pixel_ocr_available
    assert [r for r in result.residuals if r.layer == "pixel"] == []


def test_pixel_ocr_on_object_without_pixels_is_noop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A non-image object (e.g. an SR) has no pixel_array: the pixel layer is a
    no-op, not a failure."""
    path = tmp_path / "nopix.dcm"
    ds = _base_dataset(path)
    del ds.PixelData
    ds.save_as(path, enforce_file_format=True)
    fake = _FakeTesseract("1990-01-01")
    monkeypatch.setattr(vo, "_try_pytesseract", lambda: fake)
    result = scan_outputs(tmp_path, pixel_ocr=True, strict_ocr=True)
    assert [r for r in result.residuals if r.layer == "pixel"] == []
    assert not result.pixel_ocr_failed


def test_pixel_ocr_clean_image_no_residuals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_clean(tmp_path / "pix.dcm")
    fake = _FakeTesseract("AXIAL CHEST WINDOW")  # no PHI-shaped tokens
    monkeypatch.setattr(vo, "_try_pytesseract", lambda: fake)
    result = scan_outputs(tmp_path, pixel_ocr=True, strict_ocr=True)
    assert result.passed
    assert result.pixel_ocr_enabled


# --------------------------------------------------------------------------- #
# VerificationResult logic (pure)
# --------------------------------------------------------------------------- #
def test_zero_files_scanned_is_inconclusive() -> None:
    r = VerificationResult(
        sample_size=0, files_scanned=0, files_total=0,
        metadata_tags_checked_per_file=len(INDEPENDENT_PHI_TAGS),
        pixel_ocr_enabled=False, pixel_ocr_available=False,
    )
    assert not r.conclusive
    assert not r.passed
    assert r.status == "INCONCLUSIVE (0 files scanned)"
    assert r.coverage_fraction == 0.0


def test_degraded_pixel_layer_is_inconclusive() -> None:
    r = VerificationResult(
        sample_size=1, files_scanned=1, files_total=1,
        metadata_tags_checked_per_file=len(INDEPENDENT_PHI_TAGS),
        pixel_ocr_enabled=True, pixel_ocr_available=True, pixel_ocr_failed=True,
    )
    assert not r.conclusive
    assert r.status == "INCONCLUSIVE (pixel scan degraded)"


def test_sampled_pass_does_not_read_as_full_attestation() -> None:
    r = VerificationResult(
        sample_size=1, files_scanned=1, files_total=10,
        metadata_tags_checked_per_file=len(INDEPENDENT_PHI_TAGS),
        pixel_ocr_enabled=False, pixel_ocr_available=False,
    )
    assert r.passed
    assert r.status == "PASSED on sample (1 of 10 files)"
    assert r.coverage_fraction == 0.1


def test_residuals_make_status_failed() -> None:
    residual = Residual(
        file="x.dcm", tag="0010,0010", tag_label="PatientName",
        hipaa_category="(A) Names", value_excerpt="DOE^JOHN", layer="metadata",
    )
    r = VerificationResult(
        sample_size=1, files_scanned=1, files_total=1,
        metadata_tags_checked_per_file=len(INDEPENDENT_PHI_TAGS),
        pixel_ocr_enabled=False, pixel_ocr_available=False, residuals=[residual],
    )
    assert not r.passed
    assert r.status == "FAILED (PHI residuals detected)"
    assert r.as_dict()["residuals_count"] == 1
    assert residual.as_dict()["tag_label"] == "PatientName"


# --------------------------------------------------------------------------- #
# Sampling, empty dir
# --------------------------------------------------------------------------- #
def test_sampling_limits_files_scanned(tmp_path: Path) -> None:
    _write_clean(tmp_path / "a.dcm")
    _write_clean(tmp_path / "b.dcm")
    _write_clean(tmp_path / "c.dcm")
    result = scan_outputs(tmp_path, sample_size=2)
    assert result.files_total == 3
    assert result.files_scanned == 2
    assert "PASSED on sample (2 of 3 files)" == result.status


def test_empty_directory_is_inconclusive(tmp_path: Path) -> None:
    result = scan_outputs(tmp_path)
    assert result.files_total == 0
    assert not result.conclusive
    assert result.status == "INCONCLUSIVE (0 files scanned)"


def test_unreadable_file_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "garbage.dcm").write_bytes(b"not a dicom file")
    _write_clean(tmp_path / "ok.dcm")
    result = scan_outputs(tmp_path)
    # The garbage file is silently skipped; the valid one is scanned.
    assert result.files_total == 2
    assert result.files_scanned == 1
    assert result.passed


# --------------------------------------------------------------------------- #
# CF-18 regression guard — lock the HIPAA Safe-Harbor category corrections
# --------------------------------------------------------------------------- #
_VALID_HIPAA_LETTERS = {chr(c) for c in range(ord("A"), ord("R") + 1)}


def test_no_phi_tag_uses_wrong_q_catchall() -> None:
    """(Q) is full-face photos; the catch-all is (R). No PHI tag may be (Q)."""
    for _g, _e, label, category in INDEPENDENT_PHI_TAGS:
        assert not category.startswith("(Q)"), f"{label} mislabelled {category!r}"


def test_every_category_letter_is_valid() -> None:
    for _g, _e, label, category in INDEPENDENT_PHI_TAGS:
        assert category[0] == "(" and category[2] == ")", category
        letter = category[1]
        assert letter in _VALID_HIPAA_LETTERS, f"{label}: bad letter {letter!r}"


def test_device_serial_number_is_category_m() -> None:
    """Device identifiers/serial numbers are (M); (N) is URLs."""
    match = next(
        cat for _g, _e, lbl, cat in INDEPENDENT_PHI_TAGS if lbl == "DeviceSerialNumber"
    )
    assert match.startswith("(M)")
