# Arches JSON-LD block import research

Upstream: [archesproject/arches](https://github.com/archesproject/arches), pinned at `c238d2cb6f219520a703068f0d91bdc898a96297`.

The ZIP importer invokes the CLI loader once per file, even though the loader reads every file in the selected graph/block directory. The candidate processes each graph/block once while retaining per-file summaries.

- `fix.patch`: production change only.
- `tests.patch`: additions to the existing JSON-LD importer test module.
- GitHub Actions compares baseline and candidate against the same upstream revision and test patch. The baseline must fail at the named regression assertions, not merely at setup or dependency installation.

The integration regression follows the existing transaction test fixture and verifies both replacement of an existing resource and creation of a new resource in one block, including tile values, edit log counts and load summaries. Focused tests cover distinct graph/block pairs and error reporting.

Related upstream design: [#6257](https://github.com/archesproject/arches/issues/6257), [#10798](https://github.com/archesproject/arches/issues/10798), [#10885](https://github.com/archesproject/arches/pull/10885).

Status: research; native test results must be read from the workflow logs. No upstream submission.
