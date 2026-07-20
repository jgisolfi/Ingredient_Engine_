"""Load and validate the additive dataset from ``data/additives.json``.

This module is the single bridge between the on-disk JSON (the human-editable
source of truth) and the typed :class:`~foodscan.models.Additive` objects the
rest of the engine uses. Putting all parsing here means:

* The engine never touches raw JSON or file paths.
* Validation happens in exactly one place, so a malformed record fails loudly at
  load time rather than producing silently wrong output later.

A guardrail is enforced here too: a record may only claim ``confidence:
"verified"`` if it actually has a source URL and a ``last_verified`` date. If it
claims verified without them, we downgrade it to ``unverified`` and warn, so the
trust model can't be violated by a data-entry slip.
"""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass
from pathlib import Path

from foodscan.matcher import MatchIndex, build_index
from foodscan.models import (
    Additive,
    Confidence,
    EUStatus,
    USStatus,
    severity_for,
)

# Default dataset location: ``<repo>/data/additives.json``. ``__file__`` is this
# module's path; ``.parents[1]`` climbs from ``foodscan/`` up to the repo root.
DEFAULT_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "additives.json"


@dataclass(frozen=True)
class AdditiveDatabase:
    """The loaded dataset plus a pre-built match index.

    Bundling the additives with their :class:`MatchIndex` means the engine
    receives one ready-to-use object. Construct via :func:`load_database`.
    """

    additives: tuple[Additive, ...]
    index: MatchIndex

    def __len__(self) -> int:
        return len(self.additives)


def _coerce_record(raw: dict, *, source_label: str) -> Additive:
    """Convert one raw JSON dict into a validated :class:`Additive`.

    Raises:
        ValueError: If a required field is missing or holds an unknown enum
            value. We fail loudly: a typo'd status should never be guessed.
    """

    try:
        eu_status = EUStatus(raw["eu_status"])
        us_status = USStatus(raw["us_status"])
        confidence = Confidence(raw["confidence"])
    except KeyError as exc:
        raise ValueError(f"{source_label}: record {raw.get('id', '?')!r} is missing field {exc}") from exc
    except ValueError as exc:
        raise ValueError(f"{source_label}: record {raw.get('id', '?')!r} has an invalid status value: {exc}") from exc

    source_url_present = bool(raw.get("eu_source_url") or raw.get("us_source_url"))
    last_verified = raw.get("last_verified", "") or ""

    # Guardrail: "verified" requires evidence. Downgrade and warn otherwise so a
    # data slip can't dress an unsourced fact up as confirmed.
    if confidence is Confidence.VERIFIED and not (source_url_present and last_verified):
        warnings.warn(
            f"{source_label}: record {raw.get('id')!r} claims 'verified' but lacks a "
            f"source URL and/or last_verified date; downgrading to 'unverified'.",
            stacklevel=2,
        )
        confidence = Confidence.UNVERIFIED

    additive = Additive(
        id=raw["id"],
        canonical_name=raw["canonical_name"],
        aliases=tuple(raw.get("aliases", [])),
        e_number=raw.get("e_number") or None,
        category=raw.get("category", ""),
        eu_status=eu_status,
        eu_status_detail=raw.get("eu_status_detail", ""),
        eu_regulation_ref=raw.get("eu_regulation_ref", ""),
        eu_source_url=raw.get("eu_source_url", ""),
        us_status=us_status,
        us_status_detail=raw.get("us_status_detail", ""),
        us_source_url=raw.get("us_source_url", ""),
        last_verified=last_verified,
        confidence=confidence,
        notes=raw.get("notes", ""),
    )

    # Cross-check the stored severity (if any) against the derived value. The
    # derived value always wins (it's a computed property); we only warn so the
    # JSON can be kept tidy for human readers.
    stored = raw.get("severity")
    if stored is not None and stored != severity_for(eu_status):
        warnings.warn(
            f"{source_label}: record {raw.get('id')!r} stores severity {stored} but its "
            f"EU status implies {severity_for(eu_status)}; using the derived value.",
            stacklevel=2,
        )

    return additive


def load_database(path: Path | str | None = None) -> AdditiveDatabase:
    """Load, validate, and index the additive dataset.

    Args:
        path: Optional path to a JSON file. Defaults to
            ``data/additives.json`` next to the package.

    Returns:
        An :class:`AdditiveDatabase` ready for the engine.

    Raises:
        FileNotFoundError: If the dataset file does not exist.
        ValueError: If the JSON is malformed, a record is invalid, or two
            records collide on the same id.
    """

    data_path = Path(path) if path is not None else DEFAULT_DATA_PATH
    if not data_path.exists():
        raise FileNotFoundError(f"Additive dataset not found at {data_path}")

    source_label = data_path.name
    with data_path.open(encoding="utf-8") as handle:
        raw_records = json.load(handle)

    if not isinstance(raw_records, list):
        raise ValueError(f"{source_label}: expected a JSON array of records at the top level")

    additives: list[Additive] = []
    seen_ids: set[str] = set()
    for raw in raw_records:
        additive = _coerce_record(raw, source_label=source_label)
        if additive.id in seen_ids:
            raise ValueError(f"{source_label}: duplicate id {additive.id!r}")
        seen_ids.add(additive.id)
        additives.append(additive)

    return AdditiveDatabase(additives=tuple(additives), index=build_index(additives))
