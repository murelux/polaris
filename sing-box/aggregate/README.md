# Aggregate Rule Set

This folder contains the aggregation pipeline for Sing-box rule sets.

- `merge.py`: builds aggregate JSON files from upstream sources
- `proxy-services.json`: the only manual config file for precise proxy-service extraction
- `cn.json` / `proxy.json`: generated JSON artifacts kept in the repo for
  inspection and history

Role split inside `sing-box/`:

- `flow-*.json`: fully hand-maintained rule sets compiled directly to `.srs`
- `aggregate/*`: aggregation config, script, and generated JSON artifacts
- `geoip-cn.srs`: downloaded prebuilt GeoIP rule-set kept at `sing-box/`
