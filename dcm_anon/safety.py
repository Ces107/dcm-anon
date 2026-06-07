"""Fail-closed safety gates.

A header de-identifier structurally CANNOT clear three high-risk channels, and
silently certifying them as clean is the worst failure mode (Cegedim-class false
assurance):

- **Burned-in pixel PHI** — name/DOB/MRN rendered into the pixels. The
  BurnedInAnnotation flag is optional and unreliable, so risk is driven off the
  modality / SOP Class, not the flag.
- **Recognizable face** — a head CT/MR reconstructs an identifiable face
  (Schwarz, NEJM 2019); metadata de-identification alone is insufficient.
- **Encapsulated documents** — the PDF/CDA byte stream is opaque to attribute
  scrubbing; its interior is never inspected.

When any of these is present and not explicitly waived, the tool must refuse to
report a clean / de-identified status (manifest FAILED + nonzero exit), pointing
the user at the right tool (pixel redaction, defacing) rather than emitting a
green manifest over residual PHI.
"""
from __future__ import annotations

import unicodedata
from typing import Final

from pydicom.dataset import Dataset

RISK_BURNED_IN: Final = "burned_in_pixels"
RISK_FACE: Final = "recognizable_face"
RISK_ENCAPSULATED: Final = "encapsulated_document"
RISK_SR_CONTENT: Final = "structured_report_content"

_SR_CONTENT_SEQUENCE_TAG: Final = 0x0040A730

# Secondary Capture SOP Class family (screenshots / scanned docs / dose reports).
_SECONDARY_CAPTURE_PREFIX: Final = "1.2.840.10008.5.1.4.1.1.7"
_ENCAPSULATED_SOP_CLASSES: Final[frozenset[str]] = frozenset({
    "1.2.840.10008.5.1.4.1.1.104.1",  # Encapsulated PDF
    "1.2.840.10008.5.1.4.1.1.104.2",  # Encapsulated CDA
    "1.2.840.10008.5.1.4.1.1.104.3",  # Encapsulated STL
    "1.2.840.10008.5.1.4.1.1.104.4",  # Encapsulated OBJ
    "1.2.840.10008.5.1.4.1.1.104.5",  # Encapsulated MTL
})
_ENCAPSULATED_DOCUMENT_TAG: Final = 0x00420011
# Modalities whose pixels routinely carry burned-in PHI (flag unreliable).
_BURNED_IN_SUSPECT_MODALITIES: Final[frozenset[str]] = frozenset(
    {"US", "SC", "XC", "OT", "OAM", "GM", "ECG", "DOC"}
)
# Modalities that produce volumetric data from which a face can be reconstructed.
_FACE_MODALITIES: Final[frozenset[str]] = frozenset({"CT", "MR", "PT", "NM"})

# Cranio-facial terms across the languages a European cohort actually labels with
# (EN/ES/FR/DE/IT/PT), accent-stripped so "CRÁNEO"/"CRÂNE"/"SCHÄDEL" all match.
# Substring matching, so stems ("CRANI", "CEREBR") cover their inflections.
_FACE_KEYWORDS: Final[tuple[str, ...]] = (
    # English
    "HEAD", "BRAIN", "SKULL", "CRANI", "FACE", "FACIAL", "SINUS", "ORBIT", "TMJ",
    "IAC", "NEURO", "CEREBR", "PITUITARY", "SELLA", "MAXILL", "MANDIBL",
    "NASOPHARYN", "PAROTID", "TEMPORAL BONE", "PETROUS", "ENCEPHAL",
    # Spanish
    "CABEZA", "CRANE", "CRANEO", "CEREBRO", "ENCEFAL", "CARA", "SENO", "ORBITA",
    "MAXILAR", "MANDIBUL", "HIPOFIS", "FACIAL",
    # French
    "TETE", "CERVEAU", "VISAGE", "ORBITE", "MAXILLAIRE", "FACE",
    # German
    "KOPF", "SCHADEL", "GEHIRN", "HIRN", "GESICHT", "NEBENHOHLE", "KIEFER",
    # Italian
    "TESTA", "CRANIO", "CERVELLO", "VISO", "SENI PARANASALI",
    # Portuguese
    "CABECA", "ROSTO", "ENCEFALO",
)

# Body regions that DEMONSTRABLY do not reconstruct a face. Their presence is the
# positive evidence that lets a face-capable modality clear the gate. Anything
# not on this list (empty, coded, or an unrecognised description) does NOT clear
# it — the gate fails closed, the way a head scan with a blank description must.
# Neck/cervical are deliberately absent: they routinely include the lower face.
_NON_FACE_BODYPARTS: Final[tuple[str, ...]] = (
    "CHEST", "THORAX", "LUNG", "PULMON", "POUMON", "TORAX",
    "ABDOMEN", "ABDOMINAL", "PELVIS", "PELVIC", "PELVI",
    "HEART", "CARDIAC", "CARDIO", "CORONARY", "AORTA", "CORAZON", "COEUR",
    "LIVER", "HIGADO", "FOIE", "LEBER", "KIDNEY", "RENAL", "RINON", "REIN",
    "PROSTATE", "BLADDER", "VEJIGA", "BREAST", "MAMA", "MAMMO", "SEIN",
    "COLON", "BOWEL", "RECTUM", "SPLEEN", "PANCREAS",
    "KNEE", "RODILLA", "GENOU", "KNIE", "ANKLE", "TOBILLO", "FOOT", "PIE", "PIED",
    "HAND", "MANO", "MAIN", "WRIST", "MUNECA", "ELBOW", "CODO", "SHOULDER",
    "HOMBRO", "EPAULE", "HIP", "CADERA", "HANCHE", "FEMUR", "TIBIA", "FIBULA",
    "HUMERUS", "FOREARM", "EXTREMITY", "EXTREMIT", "LEG", "PIERNA", "ARM", "BRAZO",
    "LSPINE", "TSPINE", "LUMBAR", "THORACIC SPINE", "DORSAL", "SACRUM", "COCCYX",
)


def _normalize(text: str) -> str:
    """Upper-case and strip diacritics so accented labels match ASCII keywords."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).upper()


def _attr(ds: Dataset, name: str) -> str:
    return str(getattr(ds, name, "") or "")


def _sop_class(ds: Dataset) -> str:
    return _attr(ds, "SOPClassUID")


def has_burned_in_risk(ds: Dataset) -> bool:
    if _attr(ds, "BurnedInAnnotation").upper() == "YES":
        return True
    if _attr(ds, "Modality").upper() in _BURNED_IN_SUSPECT_MODALITIES:
        return True
    return _sop_class(ds).startswith(_SECONDARY_CAPTURE_PREFIX)


def has_face_risk(ds: Dataset) -> bool:
    """Fail-closed recognizable-face gate for volumetric modalities.

    A header de-identifier cannot remove the face a head CT/MR/PET reconstructs,
    so the dangerous error here is the FALSE NEGATIVE: passing a cranial study
    whose description is blank, coded, or in a language the keyword list missed.
    The old "modality + English keyword" rule did exactly that. This version
    fails closed instead: on a face-capable modality the gate fires UNLESS there
    is positive evidence (an accent-normalised, multilingual body-part match)
    that the study is of a non-cranial region. Ambiguity resolves to risk.
    """
    if _attr(ds, "Modality").upper() not in _FACE_MODALITIES:
        return False
    haystack = _normalize(" ".join(
        _attr(ds, a)
        for a in ("BodyPartExamined", "ProtocolName", "StudyDescription", "SeriesDescription")
    ))
    if any(keyword in haystack for keyword in _FACE_KEYWORDS):
        return True
    if any(region in haystack for region in _NON_FACE_BODYPARTS):
        return False
    # Face-capable modality with no positive non-cranial evidence: fail closed.
    return True


def has_encapsulated_document(ds: Dataset) -> bool:
    return _sop_class(ds) in _ENCAPSULATED_SOP_CLASSES or _ENCAPSULATED_DOCUMENT_TAG in ds


def has_sr_content(ds: Dataset) -> bool:
    """True if the object carries an SR content tree (ContentSequence 0040,A730)
    whose free-text/dates a flat tag table cannot reach."""
    return _SR_CONTENT_SEQUENCE_TAG in ds


def detect_unresolved_risks(
    ds: Dataset,
    *,
    pixels_redacted: bool = False,
    face_cleaned: bool = False,
    sr_scrubbed: bool = False,
    allow_burned_in: bool = False,
    allow_face: bool = False,
    allow_encapsulated: bool = False,
    allow_sr: bool = False,
) -> list[str]:
    """Return the unresolved fail-closed risks for *ds*. Evaluate on the ORIGINAL
    dataset (before scrubbing) so the modality / body-part signals still exist.
    """
    risks: list[str] = []
    if not allow_burned_in and not pixels_redacted and has_burned_in_risk(ds):
        risks.append(RISK_BURNED_IN)
    if not allow_face and not face_cleaned and has_face_risk(ds):
        risks.append(RISK_FACE)
    if not allow_encapsulated and has_encapsulated_document(ds):
        risks.append(RISK_ENCAPSULATED)
    if not allow_sr and not sr_scrubbed and has_sr_content(ds):
        risks.append(RISK_SR_CONTENT)
    return risks
