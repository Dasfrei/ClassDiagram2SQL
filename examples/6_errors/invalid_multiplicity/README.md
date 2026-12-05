# Error: invalid multiplicity

Derived from the minimal 1:N example: the multiplicity `1` at one end of an association was changed to `x`.

Tool: SAP Signavio (`model.xml`).

## Result

- Expected result: model rejected; see `error.txt`.
- Reason: only numbers, `*` and ranges `min..max` with a maximum of at least 1 are accepted.

## Files

- `error.txt`
- `model.xml`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
