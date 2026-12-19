# ADR 0006: The eval corpus in this repository is open source only

Status: accepted

## Decision

The eval corpus that this repository names and describes is open-source
code only: astemes-lunit, astemes-lmock, astemes-triarc-framework,
astemes-triarc and astemes-lunit-parameterized-test, plus the fixtures in
this repository. A client project may be used as a benchmark, but this
repository never names it, quotes its code or holds its data.

## Consequences

- [eval.md](../eval.md) describes a client benchmark only by its shape
  (for example "a REST power supply driver class").
- Field-log entries from client projects stay out of git
  ([field-log.md](../field-log.md)).
- Corpus copies live in a scratch folder, never in a repository; code saved
  in LabVIEW 2020 is never run in place, because our tools save in 2026.
