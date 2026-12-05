# Error: missing multiplicity

Derived from the minimal 1:N example: the multiplicity `*` at one end of an association was removed.

Tool: SAP Signavio (`model.xml`).

## Result

- Expected result: the model is rejected (HTTP 400). There is no SQL or audit report; the message is in `error.txt`.
- Reason: multiplicities are mandatory at both ends, because they decide where the foreign key goes.

## Files

- `error.txt`
- `model.xml`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
