# Composition and weak entity

Building composes Floor, which composes Room (chained composition).

Tool: SAP Signavio (`model.xml`).

## Result

- Composition generates `on delete cascade`. Each part is a weak entity: its primary key includes the key of the whole and an injected sequence number (`FLOOR_SEQUENCE_NUMBER`, `ROOM_SEQUENCE_NUMBER`).
- Expected warnings (2): `[Weak Entity]` for Floor and for Room.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
