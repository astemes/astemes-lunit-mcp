# ADR 0007: JSONtext converts the cases, installed as a VIPM package

Status: accepted

## Decision

The scripting library converts the `Parameters.vi` constant to JSON and back
with JSONtext. JSONtext is a VIPM dependency like LUnit and LMock;
`lunit_setup_check` and `lunit_setup_install` handle it.

## Context

The conversion must work on a type known only at run time (each test
class's `Parameters.ctl`), write enums by item name, round-trip NaN and the
infinities, and give a parse error that names the field. JSONtext does all
of that ([parameter-tools.md](../parameter-tools.md)).

## Alternatives considered

- **LabVIEW's `Flatten To JSON` / `Unflatten From JSON`.** They write an
  enum as its number, not its item name, and do not accept a variant.
  Rejected; not to be explored again.
- **Our own variant-to-JSON VIs** (walk the type with `VariantType.lvlib`,
  as `Describe Parameters.vi` does). Removes the dependency and would write
  DBLs exactly without the number-fixing pass. Open, not measured.
- **Conversion in Python** (LabVIEW sends flattened data and the type
  string). Smallest LabVIEW side, but moves logic out of the scripting
  library ([ADR 0002](0002-thin-python-server.md)). Open, needs a decision.
- **Ship the JSONtext VIs we call inside the plugin**, namespaced, if the
  licence allows. Removes the install step, not the code. Open.
