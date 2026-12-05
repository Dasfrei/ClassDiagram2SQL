# Error: primary key without type

Derived from the 1:1 example: the type of attribute `pk_id_card` of Person was removed.

Tool: SAP Signavio (`model.xml`).

## Result

- Expected result: model rejected; see `error.txt`.
- Reason: the type of a primary key is inherited by every foreign key that references it.

## Files

- `error.txt`
- `model.xml`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
