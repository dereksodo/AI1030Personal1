"""Command-line interface for the POI Management System."""
from __future__ import annotations

import argparse
from typing import Callable, Optional

from .config_loader import load_configuration
from .data_store import DataStore, DistanceResult
from .exceptions import POIError


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="POI Management System CLI")
    parser.add_argument("--config", help="Path to YAML configuration file", default=None)
    args = parser.parse_args(argv)

    store = DataStore()
    if args.config:
        try:
            messages = load_configuration(args.config, store)
            if messages:
                print("Configuration loaded with notes:")
                for msg in messages:
                    print(f"  - {msg}")
            else:
                print("Configuration loaded successfully.")
        except (FileNotFoundError, POIError) as exc:
            print(f"Failed to load configuration: {exc}")

    run_menu(store)


def run_menu(store: DataStore) -> None:
    actions: dict[str, Callable[[DataStore], None]] = {
        "1": manage_poi_types,
        "2": manage_pois,
        "3": manage_visitors,
        "4": run_poi_queries,
        "5": run_visitor_queries,
    }
    while True:
        print(
            "\nPOI Management System Menu\n"
            "1. Manage POI Types\n"
            "2. Manage POIs\n"
            "3. Manage Visitors\n"
            "4. POI Queries\n"
            "5. Visitor Queries\n"
            "0. Exit"
        )
        choice = input("Select an option: ").strip()
        if choice == "0":
            print("Goodbye!")
            return
        action = actions.get(choice)
        if action:
            try:
                action(store)
            except POIError as exc:
                print(f"Error: {exc}")
        else:
            print("Invalid choice. Try again.")


def manage_poi_types(store: DataStore) -> None:
    while True:
        print(
            "\nPOI Type Management\n"
            "1. Add POI Type\n"
            "2. Delete POI Type\n"
            "3. Add Attribute to Type\n"
            "4. Remove Attribute from Type\n"
            "5. Rename Attribute in Type\n"
            "6. Rename POI Type\n"
            "0. Back"
        )
        choice = input("Select an option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            name = input("Type name: ").strip()
            attributes = [attr.strip() for attr in input("Attributes (comma separated): ").split(",") if attr.strip()]
            store.add_poi_type(name, attributes)
            print("POI type added.")
        elif choice == "2":
            name = input("Type name to delete: ").strip()
            store.delete_poi_type(name)
            print("POI type deleted.")
        elif choice == "3":
            name = input("Type name: ").strip()
            attribute = input("Attribute to add: ").strip()
            store.add_attribute_to_type(name, attribute)
            print("Attribute added.")
        elif choice == "4":
            name = input("Type name: ").strip()
            attribute = input("Attribute to remove: ").strip()
            store.remove_attribute_from_type(name, attribute)
            print("Attribute removed.")
        elif choice == "5":
            name = input("Type name: ").strip()
            old_attr = input("Current attribute name: ").strip()
            new_attr = input("New attribute name: ").strip()
            store.rename_attribute_in_type(name, old_attr, new_attr)
            print("Attribute renamed.")
        elif choice == "6":
            current_name = input("Current type name: ").strip()
            new_name = input("New type name: ").strip()
            store.rename_poi_type(current_name, new_name)
            print("POI type renamed.")
        else:
            print("Invalid choice.")


def manage_pois(store: DataStore) -> None:
    while True:
        print(
            "\nPOI Management\n"
            "1. Add POI\n"
            "2. Delete POI\n"
            "3. List POIs by Type\n"
            "0. Back"
        )
        choice = input("Select an option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            poi_id = _prompt_int("POI id: ")
            name = input("POI name: ").strip()
            type_name = input("POI type: ").strip()
            x = _prompt_int("X coordinate (0-999): ")
            y = _prompt_int("Y coordinate (0-999): ")
            type_obj = store.poi_types.get(type_name)
            attributes = {}
            if type_obj:
                for attr in type_obj.attributes:
                    attributes[attr] = input(f"Value for attribute '{attr}': ").strip() or None
            store.add_poi(poi_id, name, type_name, x, y, attributes)
            print("POI added.")
        elif choice == "2":
            poi_id = _prompt_int("POI id to delete: ")
            store.delete_poi(poi_id)
            print("POI deleted.")
        elif choice == "3":
            type_name = input("Type name: ").strip()
            pois = store.pois_by_type(type_name)
            if not pois:
                print("No POIs found for that type.")
            else:
                for poi in sorted(pois, key=lambda p: p.poi_id):
                    print(
                        f"[{poi.poi_id}] {poi.name} @ ({poi.x}, {poi.y}) "
                        f"Attributes: {poi.attributes}"
                    )
        else:
            print("Invalid choice.")


def manage_visitors(store: DataStore) -> None:
    while True:
        print(
            "\nVisitor Management\n"
            "1. Add Visitor\n"
            "2. Record Visit\n"
            "0. Back"
        )
        choice = input("Select an option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            visitor_id = _prompt_int("Visitor id: ")
            name = input("Visitor name: ").strip()
            nationality = input("Visitor nationality: ").strip()
            store.add_visitor(visitor_id, name, nationality)
            print("Visitor added.")
        elif choice == "2":
            visitor_id = _prompt_int("Visitor id: ")
            poi_id = _prompt_int("POI id: ")
            date_str = input("Visit date (dd/mm/yyyy): ").strip()
            rating_input = input("Rating (1-10, optional): ").strip()
            rating = int(rating_input) if rating_input else None
            store.record_visit(visitor_id, poi_id, date_str, rating)
            print("Visit recorded.")
        else:
            print("Invalid choice.")


def run_poi_queries(store: DataStore) -> None:
    while True:
        print(
            "\nPOI Queries\n"
            "1. List POIs for Type\n"
            "2. Closest Pair of POIs\n"
            "3. POI Counts per Type\n"
            "4. POIs within Radius\n"
            "5. K Closest POIs\n"
            "6. Boundary POIs\n"
            "0. Back"
        )
        choice = input("Select an option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            type_name = input("Type name: ").strip()
            pois = store.pois_by_type(type_name)
            if not pois:
                print("No POIs found for that type.")
            else:
                for poi in sorted(pois, key=lambda p: p.poi_id):
                    print(
                        f"[{poi.poi_id}] {poi.name} @ ({poi.x}, {poi.y}) "
                        f"Attributes: {poi.attributes}"
                    )
        elif choice == "2":
            pair = store.closest_pair()
            if not pair:
                print("Need at least two POIs.")
            else:
                p1, p2, dist = pair
                print(
                    f"Closest pair: {p1.name} (id {p1.poi_id}) and {p2.name} (id {p2.poi_id})"
                    f" with distance {dist:.3f}"
                )
        elif choice == "3":
            counts = store.poi_counts_by_type()
            for type_name, count in counts.items():
                print(f"{type_name}: {count}")
        elif choice == "4":
            x0 = _prompt_float("Center X: ")
            y0 = _prompt_float("Center Y: ")
            radius = _prompt_float("Radius: ")
            results = store.pois_within_radius((x0, y0), radius)
            _print_distance_results(results)
        elif choice == "5":
            x0 = _prompt_float("Center X: ")
            y0 = _prompt_float("Center Y: ")
            k = _prompt_int("k (number of POIs): ")
            results = store.k_closest_pois((x0, y0), k)
            _print_distance_results(results)
        elif choice == "6":
            x0 = _prompt_float("Center X: ")
            y0 = _prompt_float("Center Y: ")
            radius = _prompt_float("Radius: ")
            results = store.boundary_pois((x0, y0), radius)
            _print_distance_results(results)
        else:
            print("Invalid choice.")


def run_visitor_queries(store: DataStore) -> None:
    while True:
        print(
            "\nVisitor Queries\n"
            "1. Visits for Visitor\n"
            "2. Visitors per POI\n"
            "3. POIs per Visitor\n"
            "4. Top-k Visitors\n"
            "5. Top-k POIs\n"
            "6. Coverage Fairness\n"
            "0. Back"
        )
        choice = input("Select an option: ").strip()
        if choice == "0":
            return
        if choice == "1":
            visitor_id = _prompt_int("Visitor id: ")
            visitor = store.visitor_history(visitor_id)
            if not visitor.visits:
                print("Visitor has no recorded visits.")
            else:
                for visit in sorted(visitor.visits, key=lambda v: (v.visit_date, v.poi_id)):
                    poi = store.pois.get(visit.poi_id)
                    name = poi.name if poi else "<deleted POI>"
                    rating = f", rating {visit.rating}" if visit.rating is not None else ""
                    print(
                        f"Visited {name} (id {visit.poi_id}) on {visit.visit_date.strftime('%d/%m/%Y')}{rating}"
                    )
        elif choice == "2":
            counts = store.visitor_counts_per_poi()
            if not counts:
                print("No visits recorded.")
            else:
                for poi_id, count in counts.items():
                    poi = store.pois.get(poi_id)
                    name = poi.name if poi else "<deleted POI>"
                    print(f"POI {poi_id} ({name}): {count} visitors")
        elif choice == "3":
            counts = store.poi_counts_per_visitor()
            for visitor_id, count in counts.items():
                visitor = store.visitors[visitor_id]
                print(f"Visitor {visitor_id} ({visitor.name}): {count} POIs")
        elif choice == "4":
            k = _prompt_int("Top-k visitors (k): ")
            results = store.top_k_visitors_by_poi(k)
            for visitor_id, name, count in results:
                print(f"Visitor {visitor_id} ({name}): {count} POIs")
        elif choice == "5":
            k = _prompt_int("Top-k POIs (k): ")
            results = store.top_k_pois_by_visitors(k)
            for poi_id, name, count in results:
                print(f"POI {poi_id} ({name}): {count} visitors")
        elif choice == "6":
            m = _prompt_int("Minimum POIs visited (m): ")
            t = _prompt_int("Minimum distinct POI types (t): ")
            results = store.coverage_fairness(m, t)
            if not results:
                print("No visitors meet the thresholds.")
            else:
                for visitor_id, name, nationality, poi_count, type_count in results:
                    print(
                        f"Visitor {visitor_id} ({name}, {nationality}) visited {poi_count} POIs "
                        f"across {type_count} types"
                    )
        else:
            print("Invalid choice.")


def _prompt_int(prompt: str) -> int:
    while True:
        value = input(prompt).strip()
        try:
            return int(value)
        except ValueError:
            print("Enter a valid integer.")


def _prompt_float(prompt: str) -> float:
    while True:
        value = input(prompt).strip()
        try:
            return float(value)
        except ValueError:
            print("Enter a valid number.")


def _print_distance_results(results: list[DistanceResult]) -> None:
    if not results:
        print("No POIs matched.")
        return
    for result in results:
        poi = result.poi
        print(
            f"[{poi.poi_id}] {poi.name} ({poi.type_name}) @ ({poi.x}, {poi.y}) -> distance {result.distance:.3f}"
        )


if __name__ == "__main__":
    main()
