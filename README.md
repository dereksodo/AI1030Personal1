# POI Management System

This repository contains a CLI application for managing Points of Interest (POIs) and visitor data, built according to the AI1030 Individual Assignment 1 brief.

## Getting Started
1. Run the CLI, optionally loading a configuration:
   ```bash
   PYTHONPATH=src python -m poi_system.cli --config resources/sample_config.yaml
   ```
2. Follow the interactive menus to manage data or execute queries.

## Testing
Execute the test suite with:
```bash
pytest
```
The suite includes distance edge cases, attribute migration and rename checks, ID reuse enforcement, visitor ranking ties, coverage fairness thresholds, and configuration validation diagnostics.

## Documentation
- `report.md` covers the system design, policies, usage guide, and reflection.
- `resources/sample_config.yaml` provides an example configuration demonstrating the expected YAML structure.
- `AI_USAGE_LOG.md` documents AI interaction per assignment policy.
