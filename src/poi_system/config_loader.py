"""Configuration loading utilities."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import yaml

from .data_store import DataStore
from .exceptions import POIError, ValidationError


def load_configuration(path: str, store: DataStore) -> List[str]:
    """Load initial configuration into the provided store.

    Returns a list of warnings or validation issues encountered.
    """

    messages: List[str] = []
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file '{path}' does not exist")
    with config_path.open("r", encoding="utf-8") as fh:
        try:
            data = yaml.safe_load(fh) or {}
        except yaml.YAMLError as exc:
            raise ValidationError(f"Invalid YAML: {exc}") from exc

    if not isinstance(data, dict):
        raise ValidationError("Configuration root must be a mapping")

    _load_poi_types(data.get("poi_types", []), store, messages)
    _load_pois(data.get("pois", []), store, messages)
    _load_visitors(data.get("visitors", []), store, messages)
    return messages


def _load_poi_types(entries: object, store: DataStore, messages: List[str]) -> None:
    if not entries:
        return
    if not isinstance(entries, list):
        messages.append("poi_types should be a list; skipping")
        return
    for entry in entries:
        if not isinstance(entry, dict):
            messages.append("poi_types entry must be a mapping; skipping")
            continue
        name = entry.get("name")
        attributes = entry.get("attributes", [])
        if not isinstance(name, str):
            messages.append("poi_type missing valid 'name'; skipping entry")
            continue
        if attributes is None:
            attributes = []
        if not isinstance(attributes, list):
            messages.append(f"poi_type '{name}' attributes must be a list; defaulting to empty")
            attributes = []
        try:
            store.add_poi_type(name, attributes)
        except POIError as exc:
            messages.append(f"poi_type '{name}': {exc}")


def _load_pois(entries: object, store: DataStore, messages: List[str]) -> None:
    if not entries:
        return
    if not isinstance(entries, list):
        messages.append("pois should be a list; skipping")
        return
    for entry in entries:
        if not isinstance(entry, dict):
            messages.append("poi entry must be a mapping; skipping")
            continue
        try:
            poi_id = int(entry.get("id"))
        except (TypeError, ValueError):
            messages.append("poi entry missing valid 'id'; skipping")
            continue
        name = entry.get("name")
        type_name = entry.get("type")
        location = entry.get("location")
        attributes = entry.get("attributes", {})
        if not isinstance(name, str) or not isinstance(type_name, str):
            messages.append(f"poi {poi_id} missing valid 'name' or 'type'; skipping")
            continue
        if not isinstance(location, (list, tuple)) or len(location) != 2:
            messages.append(f"poi {poi_id} has invalid 'location'; skipping")
            continue
        try:
            x = int(location[0])
            y = int(location[1])
        except (TypeError, ValueError):
            messages.append(f"poi {poi_id} has non-integer coordinates; skipping")
            continue
        if attributes is None:
            attributes = {}
        if not isinstance(attributes, dict):
            messages.append(f"poi {poi_id} attributes must be a mapping; using empty mapping")
            attributes = {}
        try:
            store.add_poi(poi_id, name, type_name, x, y, attributes)
        except POIError as exc:
            messages.append(f"poi {poi_id} ({name}): {exc}")


def _load_visitors(entries: object, store: DataStore, messages: List[str]) -> None:
    if not entries:
        return
    if not isinstance(entries, list):
        messages.append("visitors should be a list; skipping")
        return
    for entry in entries:
        if not isinstance(entry, dict):
            messages.append("visitor entry must be a mapping; skipping")
            continue
        try:
            visitor_id = int(entry.get("id"))
        except (TypeError, ValueError):
            messages.append("visitor entry missing valid 'id'; skipping")
            continue
        name = entry.get("name")
        nationality = entry.get("nationality")
        if not isinstance(name, str) or not isinstance(nationality, str):
            messages.append(f"visitor {visitor_id} missing valid 'name' or 'nationality'; skipping")
            continue
        try:
            store.add_visitor(visitor_id, name, nationality)
        except POIError as exc:
            messages.append(f"visitor {visitor_id}: {exc}")
            continue
        visits = entry.get("visits", [])
        if not visits:
            continue
        if not isinstance(visits, list):
            messages.append(f"visitor {visitor_id} visits must be a list; skipping visits")
            continue
        for visit in visits:
            if not isinstance(visit, dict):
                messages.append(f"visitor {visitor_id} visit must be a mapping; skipping entry")
                continue
            try:
                poi_id = int(visit.get("poi_id"))
            except (TypeError, ValueError):
                messages.append(f"visitor {visitor_id} visit missing valid poi_id; skipping visit")
                continue
            date_str = visit.get("date")
            if not isinstance(date_str, str):
                messages.append(
                    f"visitor {visitor_id} visit to poi {poi_id} missing valid 'date'; skipping visit"
                )
                continue
            rating = visit.get("rating")
            if rating is not None:
                try:
                    rating = int(rating)
                except (TypeError, ValueError):
                    messages.append(
                        f"visitor {visitor_id} visit to poi {poi_id} has invalid rating; dropping rating"
                    )
                    rating = None
            try:
                store.record_visit(visitor_id, poi_id, date_str, rating)
            except POIError as exc:
                messages.append(
                    f"visitor {visitor_id} visit to poi {poi_id}: {exc}. Visit skipped"
                )

