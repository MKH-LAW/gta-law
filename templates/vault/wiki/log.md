# Log

Append-only. One entry per ingest, per query that produces durable output, and
per lint pass. Heading format (parseable with shell tools):

    ## [YYYY-MM-DD] ingest | Source Title
    ## [YYYY-MM-DD] query | Question or Output Title
    ## [YYYY-MM-DD] lint | Scope

<!--
## [2026-01-15] ingest | Example: incoming decision on complaint

- Read `raw/sources/example/decision.pdf` (MarkItDown, no text-layer problems).
- Created [[document-snapshots/DOC-2026-000003]], `FILE-2026-000004`, `REL-2026-000002`.
- Control point `DL-2026-000002` created (internal reminder, not a statutory deadline); calendar not changed (`pending`).
-->
