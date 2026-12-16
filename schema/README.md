# Contracts

| File | Owner | Copied from |
|---|---|---|
| `script.v1.json` | the director (ADR 002) | (this repo) |
| `shotplan.v1.json` | the director (ADR 002) | (this repo) |
| `findings.v1.json` | the director (ADR 010), written by the producer | (this repo) |
| `stats.v1.json` | the producer (its ADR 011) | `schemchuk/producer` `schema/stats.v1.json` at `9b2c3297ce20a042387102f20339c76e49ba33c7` |
| `stats.v1.1.json` | the producer (its T20, ADR 013) | `schemchuk/producer` `schema/stats.v1.1.json` at `9b2c3297ce20a042387102f20339c76e49ba33c7` |
| `stats.v1.2.json` | the producer (its T29) | `schemchuk/producer` `schema/stats.v1.2.json` at `5008e2f5e97be87a86be41b2529d8a462f579b00` |
| `stats.v1.3.json` | the producer (its T43) | `schemchuk/producer` `schema/stats.v1.3.json` at `b843408ac4cf11da0eb148f45fda3d1fed687c42` |

The owner's repo is the source of truth. A copy here is replaced, with the commit above, only
after the owner's change is merged. `director learn numbers` reads a stats file by the schema
of its own minor and refuses a minor it does not know, by name (the producer's rule).
