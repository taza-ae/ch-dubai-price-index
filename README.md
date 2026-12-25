# Switzerland (BFS IMPI) vs. Dubai (DDSE RPPI) Residential Property Price Index (2020–2026)

Live benchmark page: **https://taza-ae.github.io/ch-dubai-price-index/**

An open, reproducible quarterly comparison combining two official national/emirate transaction-based housing price indices across **27 overlapping quarters (`2020-Q1` to `2026-Q3`)**:

1. **Switzerland — BFS IMPI** (*Schweizerischer Wohnimmobilienpreisindex*):
   - opendata.swiss dataset: https://opendata.swiss/en/dataset/schweizerischer-wohnimmobilienpreisindex-impi
   - Official BFS Excel table (*Indexwerte, 1. Quartal 2017 – 3. Quartal 2026*): `https://dam-api.bfs.admin.ch/hub/api/dam/assets/36929507/master`
   - Native base: `Q4 2019 = 100` (CHF nominal)
2. **Dubai — DDSE RPPI** (*Residential Property Price Index*, compiled from Dubai Land Department records):
   - Portal: https://taza.ae/open-data/
   - Source repository: https://github.com/taza-ae/dubai-official-indices (`ddse_rppi_all_q`, `ddse_rppi_flats_q`, `ddse_rppi_villas_q`)
   - Native base: `2024 = 100` (AED nominal, USD-pegged)

## Headline Results (`2020-Q1 = 100` → `2026-Q3`)

| Market & Segment | Native Base (`2020-Q1` → `2026-Q3`) | Rebased (`2020-Q1 = 100`) | Cumulative Change |
|---|---:|---:|---:|
| Switzerland Total (IMPI) | `99.24` → `129.82` | `100.00` → `130.81` | `+30.81%` |
| Switzerland Condominiums (EGW) | `99.05` → `130.33` | `100.00` → `131.58` | `+31.58%` |
| Switzerland Single-Family Houses (EFH) | `99.45` → `129.23` | `100.00` → `129.94` | `+29.94%` |
| Dubai General (DDSE RPPI) | `67.63` → `108.45` | `100.00` → `160.36` | `+60.36%` |
| Dubai Flats | `72.84` → `106.83` | `100.00` → `146.66` | `+46.66%` |
| Dubai Villas | `55.47` → `120.69` | `100.00` → `217.58` | `+117.58%` |

## Files

- `index.html` — Interactive static showcase with inline SVG chart and full 27-quarter table
- `data/ch-dubai-quarterly-index.csv` — Clean quarterly comparison table (native + rebased columns)
- `data/ch-dubai-quarterly-index.json` — Structured JSON with metadata and official source links
- `chart-ch-dubai-index.svg` — Standalone vector chart

## License & Contact

Data attributions follow BFS / opendata.swiss Open Government Data terms and Dubai Open Data License. Derived comparison tables and web code are released under CC BY 4.0 / MIT by **Taza** (`info@taza.ae`, https://taza.ae/open-data/).
