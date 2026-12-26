# `unimemory.objectgraph`

ObjectGraph (`.og`) parser, validator, non-destructive Markdown-to-`.og` compiler, and exporter for **UniForge** (`UF-OG-ADAPT-01`).

## Modules

- [`models.py`](./models.py): Canonical Pydantic / dataclass models (`OGDocument`, `OGNode`, `OGEdge`, `OGIndexEntry`, `OGMeta`, `OGSchema`) and strict security/integrity exceptions.
- [`parser.py`](./parser.py): Full `.og` parser and fast Pass-1 `parse_index_only()` reader (`::meta`, `::schema`, `::index`, `::node[id]`, `::dense`, `::full`, `::steps`, `::code`, `::warning`, `::assertion`, `::traverse`).
- [`validator.py`](./validator.py): Cycle detection, broken-reference checks, duplicate node rejection, and SHA-256 content verification.
- [`compiler.py`](./compiler.py): Non-destructive Markdown-to-`.og` compiler preserving canonical source `.md` files and recording `source_sha256`.
- [`exporter.py`](./exporter.py): Round-trip `.og` serializer (`export_og_to_text`, `export_og_to_markdown`).

## Authority Boundary

ObjectGraph role scopes are advisory retrieval hints only. Actual authorization, path confinement, and governance enforcement remain exclusively inside `unigov`.
