# WHO/UNICEF JMP source audit for the innovation layer

The official [JMP downloads index](https://washdata.org/data/downloads) exposes
the world household workbook at
`https://washdata.org/data/country/WLD/household/download` and country
inequality workbooks at
`https://washdata.org/data/country/{ISO3}/inequalities/download`. UNICEF's
download notice states a CC BY 3.0 IGO dataset licence. The implemented run
restricts the 2025 household update to 2000–2021 so it aligns with WHO GHE 2021.

The machine-readable sheets used are `wat`, `san`, `hyg`, and
`data_summary`. The extracted national fields are at-least-basic water and
sanitation, safely managed water and sanitation, improved water on premises,
available when needed, free from contamination, sanitation management
components, and basic hygiene. The stable-core inequality extraction retains
survey year/source, poorest and richest quintiles, and an explicitly oriented
disadvantage gap.

Current raw hashes are not copied into this tracked document because a future
official update may replace the bytes at the same URL. The run-specific paths,
byte counts, hashes, parsed row counts, and acquisition status are authoritative
in `reports/infectious_innovation/jmp_source_registry.csv` and
`innovation_manifest.json`. WHO GHE redistribution remains a separate unresolved
licensing gate.
