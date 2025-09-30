import math
from pathlib import Path

import pytest

from poi_system.config_loader import load_configuration
from poi_system.data_store import DataStore
from poi_system.exceptions import InvariantViolationError, ValidationError


@pytest.fixture()
def store() -> DataStore:
    """Provide a pre-populated store for tests that mutate/query state."""
    ds = DataStore()
    ds.add_poi_type("Museum", ["entry_fee"])
    ds.add_poi_type("Park", ["size"])
    ds.add_poi(1, "Louvre", "Museum", 10, 10, {"entry_fee": "20"})
    ds.add_poi(2, "Central Park", "Park", 20, 20, {"size": "large"})
    ds.add_poi(3, "City Museum", "Museum", 14, 14, {"entry_fee": "15"})
    return ds


def test_boundary_detection_uses_epsilon(store: DataStore) -> None:
    """Boundary query should include POIs within epsilon of the radius."""
    radius: float = math.sqrt((10 - 13) ** 2 + (10 - 13) ** 2)
    store.add_poi(4, "Edge Case", "Park", 13, 13, {"size": "small"})
    results = store.boundary_pois((10, 10), radius)
    assert any(result.poi.name == "Edge Case" for result in results)


def test_attribute_updates_propagate(store: DataStore) -> None:
    """Adding/removing attributes should update existing POIs."""
    store.add_attribute_to_type("Museum", "audio_tour")
    assert store.pois[1].attributes["audio_tour"] is None
    store.remove_attribute_from_type("Museum", "entry_fee")
    assert "entry_fee" not in store.pois[1].attributes


def test_attribute_rename_migrates_values(store: DataStore) -> None:
    """Renaming an attribute preserves existing values and schema order."""
    store.rename_attribute_in_type("Museum", "entry_fee", "ticket_price")
    assert store.poi_types["Museum"].attributes == ["ticket_price"]
    assert store.pois[1].attributes["ticket_price"] == "20"
    assert "entry_fee" not in store.pois[1].attributes


def test_attribute_rename_sets_none_when_missing(store: DataStore) -> None:
    """POIs lacking the old attribute get a None placeholder after rename."""
    store.add_poi(5, "Empty Attribute", "Museum", 30, 30, {})
    store.rename_attribute_in_type("Museum", "entry_fee", "ticket_price")
    assert store.pois[5].attributes["ticket_price"] is None


def test_poi_id_is_not_reused(store: DataStore) -> None:
    """Deleted POI identifiers must remain unavailable for new POIs."""
    store.delete_poi(1)
    with pytest.raises(InvariantViolationError):
        store.add_poi(1, "Duplicate", "Museum", 0, 0, {"entry_fee": "30"})


def test_closest_pair_returns_expected(store: DataStore) -> None:
    """Closest-pair query should identify the smallest Euclidean distance."""
    pair = store.closest_pair()
    assert pair is not None
    p1, p2, distance = pair
    assert {p1.poi_id, p2.poi_id} == {1, 3}
    assert pytest.approx(distance, rel=1e-6) == math.sqrt((10 - 14) ** 2 + (10 - 14) ** 2)


def test_rename_poi_type_updates_pois(store: DataStore) -> None:
    """Renaming a POI type should cascade to all POIs of that type."""
    store.rename_poi_type("Museum", "Gallery")
    assert "Gallery" in store.poi_types
    assert "Museum" not in store.poi_types
    assert all(poi.type_name != "Museum" for poi in store.pois.values())
    assert all(
        (poi.type_name == "Gallery") if poi.poi_id in {1, 3} else True for poi in store.pois.values()
    )


def test_rename_poi_type_rejects_duplicates(store: DataStore) -> None:
    """Renaming must reject attempts to collide with an existing type name."""
    store.add_poi_type("Gallery", [])
    with pytest.raises(ValidationError):
        store.rename_poi_type("Museum", "Gallery")


def test_top_visitors_stats_respect_ties(store: DataStore) -> None:
    """Visitor ranking should handle ties using deterministic ordering."""
    store.add_visitor(1, "Alice", "FR")
    store.add_visitor(2, "Bob", "US")
    store.record_visit(1, 1, "01/01/2024", 8)
    store.record_visit(1, 2, "02/01/2024", None)
    store.record_visit(2, 2, "02/01/2024", 7)
    store.record_visit(2, 3, "02/01/2024", 9)
    ranked = store.top_k_visitors_by_poi(2)
    assert ranked[0][:2] == (1, "Alice")
    assert ranked[0][2] == 2
    assert ranked[1][:2] == (2, "Bob")


def test_coverage_fairness_filters(store: DataStore) -> None:
    """Coverage fairness must only include visitors meeting both thresholds."""
    store.add_visitor(1, "Alice", "FR")
    store.add_visitor(2, "Bob", "US")
    store.record_visit(1, 1, "01/02/2024", 7)
    store.record_visit(1, 2, "02/02/2024", 6)
    store.record_visit(1, 3, "03/02/2024", 5)
    store.record_visit(2, 2, "04/02/2024", 8)
    qualified = store.coverage_fairness(3, 2)
    assert len(qualified) == 1
    visitor_id, _, _, poi_count, type_count = qualified[0]
    assert visitor_id == 1
    assert poi_count == 3
    assert type_count == 2


def test_config_loader_reports_issues(tmp_path: Path) -> None:
    """Configuration loader should surface validation issues without aborting."""
    yaml_text: str = """
poi_types:
  - name: Museum
    attributes: [entry_fee]
pois:
  - id: 1
    name: Invalid
    type: Unknown
    location: [0, 0]
  - id: 2
    name: Riverside Park
    type: Park
    location: [5, 5]
    attributes:
      size: medium
visitors:
  - id: 1
    name: Eve
    nationality: UK
    visits:
      - poi_id: 2
        date: 2024/01/01
      - poi_id: 200
        date: 01/01/2024
"""
    config_path: Path = tmp_path / "config.yaml"
    config_path.write_text(yaml_text)
    store = DataStore()
    store.add_poi_type("Park", ["size"])
    messages = load_configuration(str(config_path), store)
    assert any("Unknown" in message for message in messages)
    assert any("Date must be" in message for message in messages)
    assert any("POI id 200" in message for message in messages)
