"""Point-in-time source catalog for live feed review.

DESK_EVENT_CATALOG may point to a server-maintained local UTF-8 JSON document.
See EventCatalog and PrimaryEvent for its schema. Only synthetic catalogs are
currently supported. A feed caller cannot add a primary source to this registry.
"""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .data import passage
from .security import inspect_item, narrative_key


class PrimaryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    scope: str = Field(pattern=r"^(ALL|A[0-9]{2})$")
    headline: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=20000)
    source_type: Literal["RBI_POLICY", "FILING"]
    origin: str = Field(min_length=1, max_length=160)
    available_session: int = Field(ge=0)
    impact: Literal["funding_pressure", "margin_pressure"]


class EventCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    version: str = Field(min_length=1, max_length=80)
    mode: Literal["synthetic"]
    events: list[PrimaryEvent] = Field(min_length=1, max_length=2048)

    @model_validator(mode="after")
    def check_unique(self):
        if len({event.id for event in self.events}) != len(self.events):
            raise ValueError("Duplicate primary event id")
        seen = set()
        for event in self.events:
            fingerprint = (event.headline, event.body)
            if fingerprint in seen:
                raise ValueError("Ambiguous primary event text")
            seen.add(fingerprint)
        return self


def _fixture_catalog():
    events = [dict(
        id="policy-cost-299", scope="ALL", headline="Synthetic policy bulletin",
        body="Fictional policy bulletin: the model policy rate increased by 50 basis points in session 299.",
        source_type="RBI_POLICY", origin="Synthetic policy bulletin archive", available_session=299,
        impact="funding_pressure",
    )]
    for index in range(1, 13):
        company = f"A{index:02}"
        events.append(dict(
            id=f"{company}-cost-299", scope=company, headline=f"{company} synthetic cost update",
            body=f"Fictional filing by {company}: contracted input costs increased by {2 + index % 4}% at the latest renewal in session 299.",
            source_type="FILING", origin=f"{company} synthetic filing archive", available_session=299,
            impact="margin_pressure",
        ))
    return EventCatalog(mode="synthetic", version="fixture-bulletins-v1", events=events)


def load_catalog():
    location = os.getenv("DESK_EVENT_CATALOG")
    if location:
        # Disk path is operator configuration. The feed API accepts no paths.
        try:
            with Path(location).open("rb") as source:
                data = source.read(2_000_001)
            if len(data) > 2_000_000:
                raise ValueError("Event catalog exceeds 2 MB")
            catalog = EventCatalog.model_validate_json(data)
        except (OSError, ValidationError, ValueError) as error:
            raise RuntimeError("Configured event catalog could not be validated") from error
    else:
        catalog = _fixture_catalog()
    canonical = json.dumps(catalog.model_dump(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return catalog, sha256(canonical.encode("utf-8")).hexdigest()


def eligible_events(catalog, company_id, cutoff):
    return [event for event in catalog.events
            if event.scope in ("ALL", company_id) and event.available_session <= cutoff]


def _evidence(event, version, digest):
    record = passage("event-" + event.id, 1, event.body, event.source_type, event.available_session)
    record.update(event_id=event.id, scope=event.scope, impact=event.impact, headline=event.headline,
                  provenance=event.origin, catalog_version=version, catalog_sha256=digest)
    return record


def process_feed(shock, parent_items, company_id, cutoff, *, releases=None):
    """Return a new lineage and distinct primary passages cited by that lineage."""
    items = deepcopy(parent_items or [])
    # The stored parent is immutable; its verified primary passages remain
    # replayable even if the operator later changes the active catalog.
    verified = {}
    for item in items:
        record = item.get("primary_evidence")
        if item.get("status") == "corroborated" and record:
            if record["scope"] in ("ALL", company_id) and record["available_session"] <= cutoff:
                verified[record["id"]] = record
    if shock is None:
        return items, list(verified.values())

    item = inspect_item(shock)
    item["id"] = f"{len(items) + 1}-{item['id']}"
    item["group"] = narrative_key(shock["body"])
    earlier = next((old for old in items if old.get("group") == item["group"]), None)
    if item["status"] == "unverified":
        if releases is None:
            catalog, digest = load_catalog()
            releases = [_evidence(event, catalog.version, digest)
                        for event in eligible_events(catalog, company_id, cutoff)]
        record = next((event for event in releases
                       if event["headline"] == shock["headline"] and event["text"] == shock["body"]
                       and event["scope"] in ("ALL", company_id) and event["available_session"] <= cutoff), None)
        if record:
            existing = verified.get(record["id"])
            versioned_fields = ("sha256", "headline", "scope", "source_type", "provenance",
                                "available_session", "impact")
            if existing and any(existing[field] != record[field] for field in versioned_fields):
                item["reason"] = "Catalog revision conflicts with the primary passage preserved in this run. Further review required."
            elif existing:
                item.update(status="duplicate", primary_id=record["id"],
                            reason="This primary passage was already cited in the run. It adds no independent confirmation.")
            else:
                verified[record["id"]] = record
                item.update(status="corroborated", primary_id=record["id"], primary_evidence=deepcopy(record),
                            reason=f"Exact headline and passage match {record['provenance']} as of session {record['available_session']}. The cited source is the primary catalog record.")
        elif earlier:
            item.update(status="duplicate", duplicate_of=earlier["id"],
                        reason="The body repeats a previous feed narrative. Reposts add no independent confirmation.")
    items.append(item)
    return items, list(verified.values())
