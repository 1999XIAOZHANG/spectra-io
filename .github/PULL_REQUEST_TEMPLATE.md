## What this changes

<!-- One or two sentences. Which format, which reader, which behaviour. -->

## Checklist

- [ ] The format is documented in `docs/formats/`, with the confidence level of
      every field offset
- [ ] Every fact is registered in `docs/provenance.md`
- [ ] A deterministic synthetic fixture exists in `tools/fixtures-gen/`
- [ ] The plugin passes the contract tests in `tests/conformance/`
- [ ] No vendor sample file is committed
- [ ] `uv run pytest` and `uv run ruff check .` pass

## Notes for the reviewer

<!-- Anything unusual: a format we only partly understand, a deliberate deviation
     from a reference implementation, a known limitation. -->