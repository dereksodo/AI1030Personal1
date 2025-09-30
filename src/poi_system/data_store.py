"""In-memory persistence layer for POIs, POI types, and visitors."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from math import hypot
from typing import Dict, Iterable, List, Optional, Tuple

from .data import POI, POIType, VisitRecord, Visitor
from .exceptions import InvariantViolationError, NotFoundError, ValidationError


@dataclass
class DistanceResult:
    poi: POI
    distance: float


class DataStore:
    """Encapsulates the domain rules and storage for the POI system."""

    GRID_MIN = 0
    GRID_MAX = 999
    DISTANCE_EPSILON = 1e-6

    def __init__(self) -> None:
        """Initialise empty registries for POI types, POIs, visitors, and used IDs."""
        self.poi_types: Dict[str, POIType] = {}
        self.pois: Dict[int, POI] = {}
        self.visitors: Dict[int, Visitor] = {}
        self._used_poi_ids: set[int] = set()

    # --- POI type operations -------------------------------------------------
    def add_poi_type(self, name: str, attributes: Optional[Iterable[str]] = None) -> None:
        """Create a POI type with optional attributes, rejecting duplicates."""
        if name in self.poi_types:
            raise ValidationError(f"POI type '{name}' already exists")
        attr_list = list(dict.fromkeys(attributes or []))
        self.poi_types[name] = POIType(name=name, attributes=attr_list)

    def delete_poi_type(self, name: str) -> None:
        """Remove a POI type only when it exists and has no dependent POIs."""
        if name not in self.poi_types:
            raise NotFoundError(f"POI type '{name}' does not exist")
        if any(poi.type_name == name for poi in self.pois.values()):
            raise InvariantViolationError(
                f"Cannot delete POI type '{name}' while POIs of that type exist"
            )
        del self.poi_types[name]

    def rename_poi_type(self, current_name: str, new_name: str) -> None:
        """Rename a POI type and cascade the new name to existing POIs."""
        if current_name == new_name:
            raise ValidationError("New type name must differ from the current name")
        if new_name in self.poi_types:
            raise ValidationError(f"POI type '{new_name}' already exists")
        poi_type = self._get_poi_type(current_name)
        self.poi_types.pop(current_name)
        poi_type.name = new_name
        self.poi_types[new_name] = poi_type
        for poi in self.pois.values():
            if poi.type_name == current_name:
                poi.type_name = new_name

    def add_attribute_to_type(self, type_name: str, attribute: str) -> None:
        """Attach a new attribute to a type and seed existing POIs with it."""
        poi_type = self._get_poi_type(type_name)
        poi_type.add_attribute(attribute)
        for poi in self.pois.values():
            if poi.type_name == type_name and attribute not in poi.attributes:
                # Existing POIs start with `None` until the value is supplied explicitly.
                poi.attributes[attribute] = None

    def remove_attribute_from_type(self, type_name: str, attribute: str) -> None:
        """Drop an attribute from a type and strip it from member POIs."""
        poi_type = self._get_poi_type(type_name)
        poi_type.remove_attribute(attribute)
        for poi in self.pois.values():
            if poi.type_name == type_name:
                poi.attributes.pop(attribute, None)

    def rename_attribute_in_type(self, type_name: str, old_attribute: str, new_attribute: str) -> None:
        """Rename an attribute and migrate POI values, defaulting missing entries to None."""
        if old_attribute == new_attribute:
            raise ValidationError("New attribute name must differ from the current name")
        poi_type = self._get_poi_type(type_name)
        if old_attribute not in poi_type.attributes:
            raise NotFoundError(
                f"Attribute '{old_attribute}' is not defined for POI type '{type_name}'"
            )
        if new_attribute in poi_type.attributes:
            raise ValidationError(
                f"Attribute '{new_attribute}' already exists for POI type '{type_name}'"
            )

        index = poi_type.attributes.index(old_attribute)
        poi_type.attributes[index] = new_attribute

        for poi in self.pois.values():
            if poi.type_name != type_name:
                continue
            value = poi.attributes.pop(old_attribute, None)
            poi.attributes.pop(new_attribute, None)
            poi.attributes[new_attribute] = value
            poi.attributes = {attr: poi.attributes.get(attr) for attr in poi_type.attributes}

    # --- POI operations ------------------------------------------------------
    def add_poi(
        self,
        poi_id: int,
        name: str,
        type_name: str,
        x: int,
        y: int,
        attributes: Optional[Dict[str, object]] = None,
    ) -> None:
        """Register a new POI with validated identity, type, coordinates, and attributes."""
        self._validate_new_poi_id(poi_id)
        poi_type = self._get_poi_type(type_name)
        self._validate_coordinates(x, y)
        attributes = attributes or {}
        filtered_attrs = {}
        for attr in poi_type.attributes:
            filtered_attrs[attr] = attributes.get(attr)
        extra_attrs = set(attributes.keys()) - set(poi_type.attributes)
        if extra_attrs:
            raise ValidationError(
                f"Attributes {sorted(extra_attrs)} are not defined for POI type '{type_name}'"
            )
        self.pois[poi_id] = POI(
            poi_id=poi_id,
            name=name,
            type_name=type_name,
            x=x,
            y=y,
            attributes=filtered_attrs,
        )
        self._used_poi_ids.add(poi_id)

    def delete_poi(self, poi_id: int) -> None:
        """Remove a POI and purge any visit records referencing it."""
        poi = self._get_poi(poi_id)
        del self.pois[poi_id]
        for visitor in self.visitors.values():
            visitor.visits = [visit for visit in visitor.visits if visit.poi_id != poi.poi_id]
        # keep poi_id in _used_poi_ids to enforce non-reuse

    # --- Visitor operations --------------------------------------------------
    def add_visitor(self, visitor_id: int, name: str, nationality: str) -> None:
        """Create a visitor profile while enforcing unique identifiers."""
        if visitor_id in self.visitors:
            raise ValidationError(f"Visitor id {visitor_id} already exists")
        self.visitors[visitor_id] = Visitor(
            visitor_id=visitor_id,
            name=name,
            nationality=nationality,
        )

    def record_visit(
        self,
        visitor_id: int,
        poi_id: int,
        visit_date_str: str,
        rating: Optional[int] = None,
    ) -> None:
        """Persist a visit after validating visitor, POI, date format, and rating."""
        visitor = self._get_visitor(visitor_id)
        poi = self._get_poi(poi_id)
        visit_date = self._parse_date(visit_date_str)
        if rating is not None and not (1 <= rating <= 10):
            raise ValidationError("Rating must be between 1 and 10")
        visitor.visits.append(VisitRecord(poi_id=poi.poi_id, visit_date=visit_date, rating=rating))

    # --- Queries -------------------------------------------------------------
    def pois_by_type(self, type_name: str) -> List[POI]:
        """Return all POIs that match the supplied type name."""
        self._get_poi_type(type_name)
        return [poi for poi in self.pois.values() if poi.type_name == type_name]

    def closest_pair(self) -> Optional[Tuple[POI, POI, float]]:
        """Compute the closest pair of POIs by Euclidean distance."""
        pois = list(self.pois.values())
        if len(pois) < 2:
            return None
        min_distance = None
        pair: Tuple[POI, POI] | None = None
        for i, current in enumerate(pois):
            for other in pois[i + 1 :]:
                dist = self._distance((current.x, current.y), (other.x, other.y))
                if min_distance is None or dist < min_distance:
                    min_distance = dist
                    pair = (current, other)
        if pair is None or min_distance is None:
            return None
        return pair[0], pair[1], min_distance

    def poi_counts_by_type(self) -> Dict[str, int]:
        """Summarise the count of POIs available per type."""
        counts: Dict[str, int] = {poi_type: 0 for poi_type in self.poi_types}
        for poi in self.pois.values():
            counts[poi.type_name] = counts.get(poi.type_name, 0) + 1
        return dict(sorted(counts.items()))

    def pois_within_radius(self, center: Tuple[float, float], radius: float) -> List[DistanceResult]:
        """Collect POIs inside a given radius from a point, honouring epsilon tolerance."""
        if radius < 0:
            raise ValidationError("Radius must be non-negative")
        x0, y0 = center
        results = []
        for poi in self.pois.values():
            dist = self._distance((x0, y0), (poi.x, poi.y))
            if dist <= radius + self.DISTANCE_EPSILON:
                results.append(DistanceResult(poi=poi, distance=dist))
        results.sort(key=lambda r: (r.distance, r.poi.poi_id, r.poi.name))
        return results

    def k_closest_pois(self, center: Tuple[float, float], k: int) -> List[DistanceResult]:
        """Return the k nearest POIs to the provided point."""
        if k < 0:
            raise ValidationError("k must be non-negative")
        x0, y0 = center
        distances = [
            DistanceResult(poi=poi, distance=self._distance((x0, y0), (poi.x, poi.y)))
            for poi in self.pois.values()
        ]
        distances.sort(key=lambda r: (r.distance, r.poi.poi_id, r.poi.name))
        return distances[:k]

    def boundary_pois(self, center: Tuple[float, float], radius: float) -> List[DistanceResult]:
        """Find POIs that lie on the circle defined by the radius around the point."""
        if radius < 0:
            raise ValidationError("Radius must be non-negative")
        x0, y0 = center
        results = []
        for poi in self.pois.values():
            dist = self._distance((x0, y0), (poi.x, poi.y))
            if abs(dist - radius) <= self.DISTANCE_EPSILON:
                results.append(DistanceResult(poi=poi, distance=dist))
        results.sort(key=lambda r: (r.poi.poi_id, r.poi.name))
        return results

    def visitor_history(self, visitor_id: int) -> Visitor:
        """Return the visitor record with their current visit history."""
        return self._get_visitor(visitor_id)

    def visitor_counts_per_poi(self) -> Dict[int, int]:
        """Count distinct visitors recorded for each POI."""
        counts: Counter[int] = Counter()
        for visitor in self.visitors.values():
            counts.update(visitor.distinct_poi_ids())
        return dict(sorted(counts.items()))

    def poi_counts_per_visitor(self) -> Dict[int, int]:
        """Compute the number of distinct POIs visited by each visitor."""
        counts = {visitor.visitor_id: len(visitor.distinct_poi_ids()) for visitor in self.visitors.values()}
        return dict(sorted(counts.items()))

    def top_k_visitors_by_poi(self, k: int) -> List[Tuple[int, str, int]]:
        """Rank visitors by POI coverage and return the top k entries."""
        if k < 0:
            raise ValidationError("k must be non-negative")
        stats = [
            (visitor.visitor_id, visitor.name, len(visitor.distinct_poi_ids()))
            for visitor in self.visitors.values()
        ]
        stats.sort(key=lambda item: (-item[2], item[0], item[1]))
        return stats[:k]

    def top_k_pois_by_visitors(self, k: int) -> List[Tuple[int, str, int]]:
        """Rank POIs by how many distinct visitors they have attracted."""
        if k < 0:
            raise ValidationError("k must be non-negative")
        visitor_counts = self.visitor_counts_per_poi()
        labeled = [
            (poi_id, self.pois[poi_id].name, visitor_counts.get(poi_id, 0))
            for poi_id in self.pois
        ]
        labeled.sort(key=lambda item: (-item[2], item[0], item[1]))
        return labeled[:k]

    def coverage_fairness(self, m: int, t: int) -> List[Tuple[int, str, str, int, int]]:
        """List visitors meeting minimum POI and type thresholds (m, t)."""
        if m < 0 or t < 0:
            raise ValidationError("Thresholds must be non-negative")
        qualified = []
        for visitor in self.visitors.values():
            distinct_pois = visitor.distinct_poi_ids()
            if len(distinct_pois) < m:
                continue
            types = {self.pois[poi_id].type_name for poi_id in distinct_pois if poi_id in self.pois}
            if len(types) >= t:
                qualified.append(
                    (
                        visitor.visitor_id,
                        visitor.name,
                        visitor.nationality,
                        len(distinct_pois),
                        len(types),
                    )
                )
        qualified.sort(key=lambda item: (-item[3], item[0], item[1]))
        return qualified

    # --- Helpers -------------------------------------------------------------
    def _get_poi_type(self, name: str) -> POIType:
        """Return the POI type object or raise if the name is unknown."""
        if name not in self.poi_types:
            raise NotFoundError(f"POI type '{name}' does not exist")
        return self.poi_types[name]

    def _get_poi(self, poi_id: int) -> POI:
        """Return the POI for the given id or raise if missing."""
        if poi_id not in self.pois:
            raise NotFoundError(f"POI id {poi_id} does not exist")
        return self.pois[poi_id]

    def _get_visitor(self, visitor_id: int) -> Visitor:
        """Return the visitor for the given id or raise if missing."""
        if visitor_id not in self.visitors:
            raise NotFoundError(f"Visitor id {visitor_id} does not exist")
        return self.visitors[visitor_id]

    def _validate_new_poi_id(self, poi_id: int) -> None:
        """Guard against reusing POI identifiers."""
        if poi_id in self._used_poi_ids:
            raise InvariantViolationError(f"POI id {poi_id} has already been used")
        if poi_id in self.pois:
            raise InvariantViolationError(f"POI id {poi_id} already exists")

    def _validate_coordinates(self, x: int, y: int) -> None:
        """Ensure POI coordinates fall within the grid bounds."""
        if not (self.GRID_MIN <= x <= self.GRID_MAX and self.GRID_MIN <= y <= self.GRID_MAX):
            raise ValidationError(
                f"Coordinates must be within [{self.GRID_MIN}, {self.GRID_MAX}] for both axes"
            )

    @staticmethod
    def _distance(a: Tuple[float, float], b: Tuple[float, float]) -> float:
        """Calculate Euclidean distance between two coordinate pairs."""
        return hypot(a[0] - b[0], a[1] - b[1])

    @staticmethod
    def _parse_date(value: str) -> date:
        """Parse a dd/mm/yyyy string into a date instance."""
        try:
            return datetime.strptime(value, "%d/%m/%Y").date()
        except ValueError as exc:
            raise ValidationError("Date must be in dd/mm/yyyy format") from exc
