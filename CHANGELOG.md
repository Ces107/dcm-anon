# Changelog

Changelog for dcm-anon. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [0.7.0] - 2026-06-07

Minor release. Closes the largest functional gap for the declared audience
(longitudinal multi-hospital cohorts) and hardens two safety-critical paths that
a previous keyword-only heuristic could slip through. Guiding principle is
unchanged: every easy-to-verify claim must be exactly true, because it is what
earns trust in the hard-to-verify ones.

### Added
- **Deterministic per-patient date shifting (`--date-shift`).** PS3.15 Retain
  Longitudinal Temporal Information — Modified Dates Option (CID 7050 code
  113107). Every DA/DT value (recursing into sequences) is moved by a single
  per-patient offset derived by HMAC-SHA256 from `--salt`, so a patient's
  studies stay exactly the same number of days apart while the absolute calendar
  position is hidden — the property a longitudinal cohort needs and that date
  *removal* destroyed. Requires `--salt`; window is `--date-shift-max-days`
  (default ±365). Provenance code 113107 is written so the choice is auditable.
  Explicitly **not** HIPAA Safe Harbor (which mandates date removal); for use
  under a GDPR/pseudonymous regime only. New module `dcm_anon/dateshift.py`;
  public API `shift_dates`.
- The independent verifier learns about retained dates (`dates_retained=`): when
  `--date-shift` ran it no longer flags the intentionally-shifted dates, while
  still catching every non-date identifier — independence over names / IDs /
  institutions is unchanged.
- `tests/test_dateshift.py` and new safety-gate / verifier cases.

### Changed
- **Recognizable-face gate is now genuinely fail-closed.** It previously fired
  only when an *English* keyword (HEAD/BRAIN/…) matched the description, so a
  cranial CT/MR with a blank, coded, or non-English description passed — a false
  negative in a safety gate. It now fires on any face-capable modality
  (CT/MR/PET/NM) **unless** there is positive evidence of a non-cranial body
  part (an accent-normalised, multilingual EN/ES/FR/DE/IT/PT match). Ambiguity
  resolves to risk. Clear it as before with `--accept-face-risk`.
- **Independent verifier accept-set tightened.** Free-text words the tool never
  emits (`ANONYMOUS`, `REMOVED`) were dropped from the "clean value" set: they
  could only ever mask a real residual that happened to read that way. The set
  is now restricted to the exact placeholders `dcm_anon` writes plus
  structurally-empty values, so the scan errs toward flagging, not toward a
  false green.

### Fixed
- **README test count is now exact and CI-enforced.** The stale "197 tests"
  claim is replaced with the real test-function count, and
  `tests/test_version_coherence.py` fails the build if the README number ever
  drifts from the suite again. The honesty pitch starts with the easy number.
- README opening now states plainly what the tool does and does **not** buy
  (it does the technical de-identification and the auditable evidence of it; it
  does not establish your Art. 9(2) lawful basis — no tool can), removing the
  apparent contradiction between the CNIL framing and the disclaimer.
- Landing page no longer quotes firm prices for a managed tier that is not yet
  purchasable; pricing will be published when the tier and its DPA ship.

---

## [0.6.1] - 2026-06-01

Patch release. Compliance-citation correctness, independent-verifier test
coverage, and a contact-email change. No behavioural change to the
de-identification pipeline; output is byte-for-byte compatible with 0.6.0.

### Fixed
- **HIPAA Safe-Harbor citation errors in the compliance manifest.** The
  free-text / quasi-identifier catch-all was mislabelled category `(Q)`
  (full-face photographs); the catch-all is `(R)` ("any other unique
  identifying number, characteristic, or code"). Relabelled 11 tags plus the
  burned-in-pixel finding. `DeviceSerialNumber` was `(N)` (URLs); device
  identifiers and serial numbers are `(M)`.
- **Dropped a Recital-26 anonymisation overclaim** from the action-D GDPR
  clause: a schema-preserving dummy neutralises a field but does NOT render the
  dataset anonymous (it stays pseudonymous via the salted-hash UID remap).
  Citation narrowed to GDPR Art. 32(1)(a).

### Changed
- **Qualified the ENS (RD 311/2022) citation:** the tool evidences op.exp.8
  (audit log) and mp.info.6 (document cleaning); mp.info.3 (encryption) is NOT
  implemented and remains the controller's responsibility.
- **Gated EU AI Act Art. 10 applicability:** new manifest disclosure clarifies
  that Art. 10 data-governance obligations bind only the provider of a high-risk
  Annex III system, not anyone who de-identifies.
- Added a machine-readable citation re-verification date (2026-06-01).
- **Contact email is now `dcm.anonimizer@gmail.com`** (project author email,
  SECURITY.md, early-access page).

### Added
- `tests/test_verify_output.py` (27 tests) covering the metadata-residual path,
  sequence recursion, pixel-OCR via a fake engine, and the verifier's
  conclusive/sampled/degraded status logic. `verify_output.py` coverage
  74% → 91%.

---

## [0.6.0] - 2026-05-29

Major release. Inverts the de-identification model to deny-by-default, writes
the PS3.15 provenance attributes the standard mandates, fails CLOSED on the
channels a header de-identifier cannot clear, and removes every false-green path
from the independent verifier. Grounded in a verified review of DICOM PS3.15
Annex E, the EDPB pseudonymisation guidance, and the CNIL Cegedim decision — the
guiding principle is honesty over breadth: every assertion must survive an
auditor opening the first real file.

### Changed (breaking)
- **De-identification is now deny-by-default, not a fixed tag allowlist.** Every
  private (odd-group) element — including private-creator reservations and
  nested private sequences — is removed by default (PS3.15 Basic Profile mandate;
  vendors store PHI in Siemens CSA / GE / Philips private blocks). Opt back in
  with `--keep-private` (which then withholds the Basic Profile conformance code).
- **Independent verification defaults to a full-cohort scan** (was the first 10
  files). A sampled scan renders as "PASSED on sample (N of M)", never as a
  full-cohort attestation.
- **Pinned `pydicom>=3.0`** (the code uses 3.x-only `save_as(enforce_file_format)`).

### Added
- **PS3.15 provenance attributes** on every output: Patient Identity Removed
  (0012,0062)=YES, De-identification Method (0012,0063), and Method Code Sequence
  (0012,0064) carrying ONLY the CID 7050 codes for options actually exercised.
- **Blanket Person-Name (VR PN) sweep** — any PN element not in the known table
  is blanked (names are the commonest residual identifier).
- **File Meta (group 0002) scrub** — Source/Sending/Receiving AE Titles and
  presentation addresses that fingerprint the origin hospital.
- **Fail-closed safety gates** for the channels a header tool cannot clear:
  burned-in pixel PHI (driven off modality/SOP class, not the unreliable
  BurnedInAnnotation flag), recognizable faces in head CT/MR/PET (Schwarz, NEJM
  2019), and encapsulated PDF/CDA documents. Unresolved risks return exit code 3,
  are recorded in the audit JSON, and are disclosed in the manifest. Explicit
  waivers: `--allow-burned-in`, `--accept-face-risk`, `--allow-encapsulated`.
- Coverage of identifiers the prior table missed (Responsible Person/Org,
  Requesting Physician, Reason for Visit, Special Needs, Patient State, Visit
  Comments, RT ROI names, SOP Authorization DateTime, Timezone Offset, ...).
- `python -m dcm_anon` entry point; single-source version (`dcm_anon/_version.py`).

### Fixed
- **Multi-valued UID elements** (e.g. ReferencedSOPInstanceUID in RT-STRUCT / KOS)
  were collapsed to a single hash, silently severing cross-references. Each member
  now remaps independently through the shared UID map.
- **False-green verification paths closed:** a scan of zero files is now
  INCONCLUSIVE not PASSED; `--verify-output` is skipped under `--dry-run`; strict
  pixel-OCR probes the tesseract binary and surfaces numpy/decoder failures
  instead of silently reporting clean.
- The strict-OCR tests are deterministic (monkeypatch) instead of flapping on
  whether the `[ocr]` extra happens to be installed; the `[ocr]` extra now pulls
  `numpy` + `Pillow` (it was dead-on-arrival without them).
- Version drift across `__init__` / pyproject / CHANGELOG / landing page is now
  CI-asserted.

### Security
- Private-attribute leakage (CF-01), SR/encapsulated/burned-in false-green
  (CF-03/04/05) and the deterministic-UID re-identification surface are addressed
  or fenced behind fail-closed gates and honest provenance.

---

## [0.5.0] - 2026-05-27

### Fixed
- **`--no-strict-ocr` CLI flag now wired.** The README documented it but the
  flag was never added to argparse; `scan_outputs(..., strict_ocr=True)` was
  called unconditionally. The flag is now parsed and threaded through, with a
  regression test. Default stays strict (a missing OCR dependency fails loudly
  rather than emitting a falsely-green manifest).
- **`benchmarks/throughput.py` runs on pydicom 3.x.** Replaced the removed
  `Dataset.is_implicit_VR` / `is_little_endian` properties and the removed
  `save_as(write_like_original=...)` kwarg with `enforce_file_format=True`.
  The benchmark now survives a fresh `pip install dcm-anonymizer` against
  pydicom 3.x.
- **GH Pages site (`docs/index.html`) corrected.** Dead PyPI footer link
  (`dcm-anon` → `dcm-anonymizer`) and the hosted-tier pricing reconciled with
  the canonical README/pricing.md tiers (Free 50/mo, Pro €99/mo, Enterprise
  from €1,200/mo).

### DOI note
- Canonical outward DOI is the **concept DOI `10.5281/zenodo.20267651`**
  (resolves to latest = v0.4.0). The version-specific DOI for v0.4.0 is
  `20282264`. Historical entries below that reference `20267652` (v0.3.3)
  are kept for accuracy of history; the live PyPI `[project.urls]` Zenodo
  link should be republished as the concept DOI on the next packaging release.

### Added
- **PDF audit report (`--pdf-report PATH | auto`).** Optional `[pdf]` extra
  (`pip install 'dcm-anonymizer[pdf]'`) adds a professional PDF compliance
  report alongside the existing JSON + Markdown manifest outputs. Pure-Python
  via reportlab; no LaTeX or external binaries required. The PDF carries the
  cover page (regime + SHA-256s), run summary, per-file action table,
  PS3.15 actions with verbatim regulatory citations under the chosen regime,
  regime-specific disclosures, independent output-verification result, and
  the verify-on-an-auditor's-machine command. Works without `--manifest-mode`
  for audit-only PDFs. Sample at `docs/sample-audit-report.pdf`. Tests in
  `tests/test_pdf_report.py`.

---

## [0.4.0] - 2026-05-19

### Changed (API path)
- **PyPI rename to `dcm-anon` attempted and BLOCKED.** PyPI's similar-name check (different from name-exists check) rejects `dcm-anon` against pre-existing `dcmanon` and `dicom-anon` packages. Distribution name stays `dcm-anonymizer` until a PEP 541 claim for `dcm-anon` is filed and resolved. CLI command, repo, and Python import path remain `dcm-anon` / `dcm_anon` as before.
- **Package restructured.** Production modules moved under `dcm_anon/`. Python API changes from `from anonymize import …` to `from dcm_anon import …`. CLI command `dcm-anon` is unchanged.
- Tests moved to `tests/`. Hugging Face Space entry point moved to `spaces/app.py`.
- `requirements.txt` deleted (use `pip install -e ".[dev]"` for development).

### Changed (non-breaking)
- AI-slop reduction pass across modules and docs: helper-function inlining (~150 LOC removed from `cli.py` alone), one-shot wrappers folded back into callers (`ActionRegistry` → plain dict, `_process_one` and `_record_failure` inlined, `_render_*` and `_load_*_dict` merged), polymorphic `accept anything` signatures narrowed to typed inputs, module docstrings compressed, section-separator comments removed.
- `test_anonymize.py` PHI-stripping suite parametrized (9 repetitive methods → 1 parametrize block).
- README, CHANGELOG, CONTRIBUTING, SECURITY rewritten for tighter, less generated-feeling prose.

### Migration
Old code:
```python
from anonymize import anonymize_file, UIDMapper
```
New code:
```python
from dcm_anon import anonymize_file, UIDMapper
```
The CLI command `dcm-anon` is unchanged. The JSON manifest schema is unchanged.

No change to: PS3.15 tag table (143 entries), JSON manifest schema (v1.2), CLI surface, audit SHA-256 algorithm, regulatory citations.

---

## [0.3.5] - 2026-05-18

### Fixed (P0/P1 from adversarial pre-release review)

- **`(0400,0561) Original Attributes Sequence` is now removed** (PS3.15
  mandates X). PACS systems (Merge, Agfa IMPAX, Philips IntelliSpace) populate
  this SQ with pre-coercion original values of every attribute the PACS
  modified on ingestion. Prior to v0.3.5 this sequence survived anonymization
  unchanged, leaking original `PatientName`, `PatientID`, `StudyDate`, etc.
  verbatim. **P0 PHI-leak fix.**
- **Independent verifier now recurses into Sequence (SQ) items.**
  `verify_output._scan_metadata` previously only checked top-level dataset
  elements. PHI surviving inside nested SQs (e.g.
  `RequestAttributesSequence`, `OriginalAttributesSequence`) was invisible to
  the verifier; the manifest could report `passed=True` with PHI present.
  **P0 silent-false-negative fix.**
- **Hugging Face Space `Anonymize` button works.** Fixed three chained
  `TypeError`s in `app.py` (wrong kwargs to `scan_outputs`, `build_manifest`,
  and `json.dumps` on the `ComplianceManifest` dataclass).
- **CLI command consistency in README.** Replaced `python anonymize.py …`
  invocations (which only work in a source checkout) with `dcm-anon …`
  (which works after `pip install dcm-anonymizer`). Same fix in the HF Space
  demo header.
- **`dcm-anon --version` now reads the installed package version dynamically**
  via `importlib.metadata.version("dcm-anonymizer")`. Prior versions
  hard-coded `0.3.1` in `anonymize.py`, so `dcm-anon --version` lied to
  pip-install users.
- **EU AI Act enforcement wording.** The README and CHANGELOG previously
  framed the Digital Omnibus deferral (to 2027-12-02 / 2028-08-02) as
  operative. It is a provisional political agreement (Council + Parliament
  negotiators, 7 May 2026), not yet adopted or published in the OJEU.
  2026-08-02 remains the legally binding date for Annex III standalone
  obligations. Wording in `regulatory_mapping.py` already hedged correctly;
  README/CHANGELOG/app.py now match.
- **`argparse` `prog` name is `dcm-anon`** (was `anonymize`). `dcm-anon --help`
  now prints `usage: dcm-anon [...]`.
- **README install/help text for pixel OCR** corrected: `--scan-burned-in`
  flag does not exist; the actual flag is `--verify-output-pixel-ocr`, and
  the default is strict (raises `PixelOCRUnavailableError` if pytesseract is
  unavailable; pass `--no-strict-ocr` to fall back to metadata-only).
- **CNIL / Cegedim Santé case framing** in `regulatory_mapping.py` and README
  realigned to the verified decision (CNIL SAN-2024-013, 5 September 2024,
  €800,000): violation was Art. 66 French DPA + Art. 5(1)(a) GDPR (unlawful
  processing under a false anonymisation claim), not "documentation gap
  about output classification" per se.
- **GPAI Code of Practice scope** corrected: applies to providers of
  general-purpose AI models under AI Act Art. 53(1)(d); does not apply by
  default to narrow-domain SaMD. Cite only if the system independently
  qualifies as GPAI under Art. 3(63).
- **ENS (Real Decreto 311/2022) wording** corrected: categorisation is
  impact-based (Annex I, Art. 40), not data-type-automatic. "Category 3"
  was confusing GDPR Art. 9 special-category classification with ENS
  security categories. Now reads "will typically result in Nivel ALTO
  under the impact-assessment procedure".
- **Comparison table licenses** corrected: `dcm4che` is Mozilla Public
  License 1.1 (was: Apache 2.0); `Kitware/dicom-anonymizer` is BSD-3-Clause
  (was: Apache 2.0).
- **Tag count claim** in README updated from "125 tags = mandatory + retired"
  to "143 tags covering mandatory Basic Profile plus retired tags still
  common in legacy archives and the original-attributes audit trail".

### Added (PHI_TAGS expansions)

- `(0008,002A) AcquisitionDateTime`
- `(0008,0096) ReferringPhysicianIdentificationSequence`
- `(0008,1111) ReferencedPerformedProcedureStepSequence`
- `(0008,1115) ReferencedSeriesSequence`
- `(0010,0034) PatientDeathDateInAlternativeCalendar`
- `(0010,0035) PatientAlternativeCalendar`
- `(0010,1005) PatientBirthName`
- `(0038,0010) AdmissionID`
- `(0038,0020) AdmittingDate`
- `(0038,0021) AdmittingTime`
- `(0038,0300) CurrentPatientLocation`
- `(0040,A07A) ParticipantSequence`
- `(0070,0084) ContentCreatorName`
- `(0070,0086) ContentCreatorIdentificationCodeSequence`
- `(0400,0561) OriginalAttributesSequence` (P0)
- `(0008,0024) OverlayDate(RET)`, `(0008,0025) CurveDate(RET)`,
  `(0008,0034) OverlayTime(RET)`, `(0008,0035) CurveTime(RET)`
- `authors` + `[project.urls]` in `pyproject.toml` so the PyPI page surfaces
  author identity and homepage/source/DOI/HF links.

### Removed

- Dead entry `(0002,0003) MediaStorageSOPInstanceUID` from `PHI_TAGS`: it
  lives in `file_meta`, not the main dataset, so the action never fired.
  `file_meta` UID parity is still maintained correctly by
  `pipeline._maintain_file_meta_consistency`.

### Changed

- `LICENSE` copyright line now names the author (was blank).
- `SECURITY.md` adds explicit contact email (`dcm.anonimizer@gmail.com`) and
  uses singular first-person voice for a solo-author project.
- README "What we do NOT do" section renamed to "Limitations (what this
  tool does NOT do)".
- HF Space link in README is now a clickable Markdown link (was a bare
  backticked URL).
- Unicode arrow (U+2192) in `examples/download_test_dicom.py` replaced
  with ASCII `->` to avoid `UnicodeEncodeError` on Windows cp1252 consoles.

See `docs/postmortem-v0.3.5-phi-leak.md` for vector, scope, and the test class that prevents regression.

---

## [0.3.4] - 2026-05-18

### Added

- Real Zenodo DOI stamped in README badge, citation block, and app.py
  footer: <https://doi.org/10.5281/zenodo.20267652>. Minted on v0.3.3
  release after webhook activation.

---

## [0.3.3] - 2026-05-18

### Changed (packaging only)

- Re-tag after Zenodo↔GitHub webhook was confirmed installed on the repo
  (v0.3.1 and v0.3.2 shipped before the webhook propagation). v0.3.3 is the
  first release expected to mint a DOI on Zenodo.

---

## [0.3.2] - 2026-05-18

### Changed (packaging only; no functional changes)

- **Distribution name on PyPI is `dcm-anonymizer`** (the slug `dcm-anon` is
  refused by PyPI because of similar-name collisions with two legacy projects
  `dcmanon` and `dicom-anon`). The CLI command, the import path, and the
  project branding remain `dcm-anon`. Install with `pip install dcm-anonymizer`.
- **Re-tagged release to trigger Zenodo DOI minting** after the GitHub-Zenodo
  webhook was activated. v0.3.1 shipped just before webhook activation and
  therefore has no DOI; v0.3.2 is functionally identical and is the first
  release with a citable DOI.

---

## [0.3.1] - 2026-05-13

### Changed (hardened by adversarial pre-release review)

- **EU AI Act enforcement-date context surfaced.** The manifest now carries
  an explicit `EU AI Act enforcement context` disclosure noting that
  2026-08-02 remains the legally binding date under Reg. (EU) 2024/1689 for
  Annex III standalone obligations, and that the Digital Omnibus political
  agreement of 7 May 2026 proposes deferral to 2027-12-02 / 2028-08-02 but
  has not yet been formally adopted or published in the OJEU.
- **HIPAA manifest now carries a Safe-Harbor-only declaration.** The
  `HIPAA method declaration` regime disclosure states explicitly that
  §164.514(b)(2) is implemented and §164.514(b)(1) Expert Determination requires
  a qualified human statistician, defending against the documented failure
  mode where covered entities mistake mechanical tool output for Expert
  Determination evidence.
- **GDPR manifest now carries an Art. 9 lawful-basis disclosure.** The
  `GDPR Art. 9 lawful basis` regime disclosure states that the tool does NOT
  establish the Art. 9(2) ground required to process special-category health
  data, addressing the gap that DPAs (CNIL, ICO, AEPD) pursue first in
  enforcement actions, before evaluating pseudonymisation adequacy.

### Added

- `regulatory_mapping.EXPERT_DETERMINATION_DISCLAIMER`, `GDPR_ART9_DISCLOSURE`,
  `AI_ACT_DEADLINE_CONTEXT`: three new module-level constants for the
  defensive disclosures.
- `ComplianceManifest.regime_disclosures: list[tuple[str, str]]`: new
  schema field carrying regime-specific disclosures. Covered by the SHA chain.
- Independent PHI tag scanner expanded **36 to 42 tags**. Added: `OperatorsName`
  (0008,1070), `PatientComments` (0010,4000), `AdmittingDiagnosesDescription`
  (0008,1080), `PatientReligiousPreference` (0010,21F0), `SpecialNeeds`
  (0038,0050), `ScheduledPerformingPhysicianName` (0040,0006). All were flagged
  by Red Team #5 as Table E.1-1 PS3.15 tags missing from the independent list,
  which would have let a class of residuals slip past `--verify-output`.
- `verify_output.PixelOCRUnavailableError`. When `pixel_ocr=True` and
  `pytesseract`/`tesseract` is missing, `scan_outputs(...)` now raises by
  default (`strict_ocr=True`). Silent degradation produced a false green
  manifest, a worse failure mode than a clean crash. Callers who explicitly
  want metadata-only fallback can pass `strict_ocr=False`.
- New test class `TestCrossFileUIDLinkage` verifying that the same source UID
  appearing in multiple files of a batch (RT-STRUCT-style scenario) is
  remapped to the same new UID, regression-proof against the radiotherapy
  failure mode Red Team #5 identified.
- New tests for regime-specific disclosures, expanded tag list, OCR strict
  failure mode. Test suite grows **125 to 132 tests** (all passing).

### Fixed

- Manifest format version bumped to **1.2** to reflect the new
  `regime_disclosures` schema field.

### Documentation

- README hero rewritten. Removed dependence on the now-deferred
  2026-08-02 deadline. Wedge is now framed around the perennial Safe Harbor
  + GDPR pseudonymisation evidence gap. EU AI Act remains a regime option but
  no longer the urgency hook.

---

## [0.3.0] - 2026-05-13

### Added (features)

- **`--manifest-mode [eu-ai-act|hipaa|gdpr]`**: emit a regulator-clause-cited
  compliance manifest (`compliance_manifest.json` + `COMPLIANCE_MANIFEST.md`)
  after anonymization. Each PS3.15 action code (X/Z/U/D) is mapped to the
  verbatim regulatory clauses it implements, plus the relevant audit-trail
  clauses (AI Act Art. 12 + Art. 18, HIPAA 45 CFR 164.312(b), GDPR Art. 30 +
  Art. 5(2)). Manifest carries its own SHA-256 chained from `audit_sha256`,
  so any tampering with either layer is detectable.
- **`--verify-output`**: after anonymization, run an independent post-run
  PHI residual scan over a sample of output files (default 10). Uses a
  separate PHI tag list curated from HIPAA Safe Harbor §164.514(b)(2) and
  the TCIA de-identification checklist, explicitly NOT derived from the
  internal `phi_table`, to break the self-attestation problem. Result is
  embedded in the manifest and covered by the SHA chain.
- **`--verify-output-sample N`** + **`--verify-output-pixel-ocr`**: tune
  sample size or enable pytesseract OCR scanning of pixel data (optional
  dependency; silently degrades if `pytesseract` / `tesseract` is missing).
- **`--verify-manifest MANIFEST.json --audit AUDIT.json`**: separate mode
  that re-computes the manifest SHA chain against an audit log, reports
  PASS / FAIL with itemised reasons, exits non-zero on any mismatch.
- **Authoritative-guidance registry**: each regime ships its post-2024
  state-of-the-art interpretation docs (EU AI Act: MDCG 2025-6 + GPAI
  Code of Practice; HIPAA: NIST SP 800-66r2 + HHS OCR de-id guidance;
  GDPR: EDPB Guidelines 01/2025 on Pseudonymisation + ENISA health-sector
  guidance). Embedded in the manifest under `guidance_references`.
- **Output classification + re-identification risk statement**: every
  manifest explicitly labels the output as `pseudonymous` (NOT anonymous)
  under GDPR Art. 4(5), with a verbatim risk statement addressing the
  CNIL/Cegedim Santé enforcement pattern (€800K fine, September 2024).
- **`scan_outputs(...)`** and **`build_manifest(...)`** are part of the
  public Python API; `from anonymize import …` exposes them.

### Changed

- **Regulatory mapping completely re-verified.** Citations re-verified
  verbatim against EUR-Lex, eCFR (Cornell LII), and gdpr-info.eu on
  2026-05-13. **Critical correction:** EU AI Act Art. 10(5) was misapplied
  in earlier drafts: it is the *bias-detection exception*, not a general
  data-governance hook. Action X now cites Art. 10(2)(b) + 10(2)(c) +
  10(3). Actions Z / U / D delegate to GDPR Art. 32(1)(a) + Art. 4(5) (or
  Art. 32(1)(a) + Recital 26 for dummies). Audit trail moved to Art. 12
  (record-keeping) + Art. 18 (10-year technical-file retention).
- README has a new **Compliance manifest** section with worked example
  output, regime selection guidance, and the verification workflow.
- CI workflow now lints and type-checks the full module list (`ruff .`
  and explicit mypy invocation across 10 modules).

### Added (modules)

- `regulatory_mapping.py`: pure-data registry of regimes, action-to-clause
  maps, audit-trail clauses, authoritative guidance, the pseudonymous risk
  statement, and the disclaimer.
- `manifest.py`: `ComplianceManifest` dataclass, `build_manifest()`,
  `verify_manifest()`, `render_markdown()`, JSON loaders.
- `verify_output.py`: `scan_outputs()` independent PHI residual scanner
  with optional pixel OCR pass.
- `test_manifest.py`: 59 tests covering regimes, clauses, audit trail,
  guidance, verification, manifest build/verify/render, and the four CLI
  paths.

### Tests + tooling

- Test suite grows 66 to 125 (all passing).
- Coverage 92.5% to 88.9% (drop is the un-tested OCR path in
  `verify_output`; rest of the codebase is 89-100%).
- Manifest format version: **1.1**.

---

## [0.2.0] - 2026-05-05

### Added (features)

- **`--dry-run`**: process files in memory and emit the audit log without writing
  anonymized outputs to disk. Useful for previewing what an anonymization run will
  do before committing.
- **`--continue-on-error`**: a malformed DICOM no longer aborts the batch. Each
  failure is captured in the audit `errors` list with the source path, exception
  type, and message. Non-zero exit code surfaces the failure.
- **`--keep GGGG,EEEE`** (repeatable): whitelist a tag by hex `(group, element)`.
  Skipped tags are not modified and do not appear in `tags_modified`.
- **`--quiet` / `--verbose`**: control logging verbosity.
- **`--report-md PATH`**: emit a human-readable Markdown summary in addition to
  the JSON audit log. Designed for IRB submissions.
- **`--version`**: prints `dcm-anon 0.2.0` and exits.
- **Audit log signing**: every audit summary now includes `audit_sha256`, the
  SHA-256 of the canonical-JSON encoding of the records list. Tamper-evident.
- **Optional progress bar**: when `tqdm` is installed (`pip install dcm-anonymizer[progress]`)
  and stdout is a TTY, batch runs show a per-file progress bar. Falls back to a
  stderr counter when `tqdm` is unavailable.

### Changed (architecture; SOLID refactor)

- Split the monolithic `anonymize.py` into single-responsibility modules:
  - `phi_table.py`: PS3.15 reference data (PHI tag table, placeholders, curve groups).
  - `actions.py`: `Action(str, Enum)` replaces magic-string codes (`"X"`/`"Z"`/...);
    `ActionRegistry` provides an open dispatch table per the Open/Closed Principle.
  - `uid_mapper.py`: `UIDMapper` (random or salted-deterministic UID remapping).
  - `audit.py`: typed `@dataclass(frozen=True)` records: `AuditRecord`,
    `AuditSummary`, `ProcessingError`. Replaces the previous `dict[str, object]`
    return type that disabled static analysis.
  - `pipeline.py`: `anonymize_file` / `anonymize_path` orchestration + the new
    `AnonymizationConfig` dataclass for callers passing many options.
  - `cli.py`: argparse + main entry point.
  - `anonymize.py`: public-facing re-export module (backward-compatible).
- Coverage rose from 83% (single file) to **92%** across 7 modules, demonstrating
  that splitting improved testability.
- Public API now exposes typed dataclasses for `AuditRecord` and `AuditSummary`.
  Use `record.tags_modified` (attribute access) instead of `record["tags_modified"]`
  (dict access). For JSON serialisation, call `.as_dict()` on either dataclass.

### Migration from 0.1.0

```python
# before
record = anonymize_file(src, dst, mapper)
print(record["tags_modified"])
json.dumps(record)

# after (typed)
record = anonymize_file(src, dst, mapper)
print(record.tags_modified)
json.dumps(record.as_dict())
```

CLI behaviour is unchanged for existing flag combinations; new flags are additive.

---

## [0.1.0] - 2026-05-05

### Added

- Initial release of `anonymize.py` implementing DICOM PS3.15 (2024 edition)
  Basic Application Level Confidentiality Profile.
- **PHI tag list:** 90+ tags from PS3.15 Table E.1-1, including Study/Series dates,
  Patient Sex, Device Serial Number, Institution Code Sequence, Operators' Name,
  Protocol Name, Request Attributes Sequence, and others missing from earlier
  drafts.
- **Sequence recursion:** PHI tags nested inside Sequence (SQ) items are now
  scrubbed recursively at any depth. Previously nested PHI in sequences such as
  `RequestAttributesSequence` and `ReferencedStudySequence` was silently skipped.
- **File-meta consistency:** `file_meta.MediaStorageSOPInstanceUID` is now remapped
  to the same new UID as the dataset-level `SOPInstanceUID`. Previously these could
  diverge, breaking DICOMDIR and WADO-RS references.
- **Deterministic UID remapping** via `--salt` / `UIDMapper(salt=...)`: identical
  `(salt, original_uid)` pairs always produce the same output UID, enabling
  reproducible anonymization of longitudinal datasets across separate runs.
- **Curve / Overlay wild-card scrubbing:** elements in groups `50xx` and `60xx`
  are deleted, matching the PS3.15 requirement for Curve Data and Overlay Data.
- **`conftest.py`** with a rich synthetic DICOM fixture including sequences,
  multi-frame, burned-in flags, and shared Study UIDs.
- **Full test suite** with 30+ test cases covering:
  - Per-tag PHI removal
  - UID remapping and file-meta consistency
  - Deterministic remap with/without salt
  - Sequence recursion and nested PHI
  - Multi-frame DICOM
  - Burned-in annotation detection
  - Batch `anonymize_path` behavior
  - Tag table integrity assertions
- **CI workflow** (`.github/workflows/test.yml`): pytest on Python 3.10/3.11/3.12,
  ruff lint, mypy strict type check, ≥80% line coverage gate.
- **`pyproject.toml`** with ruff, mypy, pytest, and coverage configuration.
- **`CONTRIBUTING.md`**, **`SECURITY.md`**, and examples.

### Fixed

- `anonymize.py` previously set `ds.is_little_endian` and `ds.is_implicit_VR`
  directly on the `FileDataset` object; these attributes are deprecated in
  pydicom ≥3.0 and will be removed in v4.0. Replaced with
  `save_as(..., enforce_file_format=True)`.
- Action code for `(0020,0010) Study ID` was incorrectly `"X"` (delete); the
  standard requires `"Z"` (replace with placeholder), as Study ID is a Type-2
  attribute in many IODs.
- Action code for `(0008,0080) Institution Name` was `"X"` only; the full standard
  code is `X/Z/D`. The most conservative action (X) is applied, which is conformant.
- `(0008,0082) Institution Code Sequence` was missing from the tag list.
- `(0008,1072) Operator Identification Sequence` was missing.
- `(0008,1049) Physician(s) of Record Identification Sequence` was missing.
- `(0010,0040) Patient's Sex` was missing (standard requires `Z`).
- `(0008,0020)` through `(0008,0033)` Study/Series/Acquisition/Content dates and
  times were all missing; added with correct actions.
- `(0018,1000) Device Serial Number` action was `"X"`; standard is `X/Z/D`
  (X applied, which is conformant).
- `(0008,1195) Transaction UID` and `(0008,0017) Acquisition UID` were missing.
- `(0002,0003) Media Storage SOP Instance UID` (file-meta tag) was handled
  separately but inconsistently; now handled inside `anonymize_file` to guarantee
  UID parity with dataset-level `SOPInstanceUID`.

### Known limitations (documented)

- Private tags: not scrubbed beyond the basic profile. The standard says `X` for
  private attributes as a group, but identifying which private tags contain PHI
  requires vendor-specific knowledge. See `SECURITY.md`.
- Pixel-level OCR: `BurnedInAnnotation = YES` is flagged in the audit log but the
  pixel data is not modified. Pixel OCR redaction is on the hosted API roadmap.
- DICOM SR (Structured Report) content sequences: not scanned for free-text PHI.
- DICOMDIR: directory records are not updated to reflect remapped UIDs. If you
  anonymize a dataset that includes a DICOMDIR, regenerate it after anonymization.
