"""Core data structures for the POI Management System."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class POIType:
    """Represents a POI type and its attribute schema."""

    name: str
    attributes: List[str] = field(default_factory=list)

    def add_attribute(self, attribute: str) -> None:
        if attribute not in self.attributes:
            self.attributes.append(attribute)

    def remove_attribute(self, attribute: str) -> None:
        if attribute in self.attributes:
            self.attributes.remove(attribute)


@dataclass
class POI:
    """Represents a point of interest with concrete attribute values."""

    poi_id: int
    name: str
    type_name: str
    x: int
    y: int
    attributes: Dict[str, object] = field(default_factory=dict)


@dataclass
class VisitRecord:
    """Captures a single visit entry."""

    poi_id: int
    visit_date: date
    rating: Optional[int] = None


@dataclass
class Visitor:
    """Visitor profile with visit history."""

    visitor_id: int
    name: str
    nationality: str
    visits: List[VisitRecord] = field(default_factory=list)

    def distinct_poi_ids(self) -> Set[int]:
        return {visit.poi_id for visit in self.visits}

    def visits_for_poi(self, poi_id: int) -> List[VisitRecord]:
        return [visit for visit in self.visits if visit.poi_id == poi_id]
