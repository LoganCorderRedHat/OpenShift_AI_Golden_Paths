# Backstage entity schemas (vendored)

Copied unchanged from [backstage/backstage](https://github.com/backstage/backstage) at tag `v1.54.0`
(Red Hat Developer Hub 2.1 is based on Backstage 1.54.x; `docs/compatibility-matrix.md`).
License: Apache-2.0 (Backstage).

| File | Upstream path |
|---|---|
| `Entity.schema.json` | `packages/catalog-model/src/schema/Entity.schema.json` |
| `EntityEnvelope.schema.json` | `packages/catalog-model/src/schema/EntityEnvelope.schema.json` |
| `EntityMeta.schema.json` | `packages/catalog-model/src/schema/EntityMeta.schema.json` |
| `common.schema.json` | `packages/catalog-model/src/schema/shared/common.schema.json` |
| `Component.v1alpha1.schema.json` | `packages/catalog-model/src/schema/kinds/Component.v1alpha1.schema.json` |
| `Location.v1alpha1.schema.json` | `packages/catalog-model/src/schema/kinds/Location.v1alpha1.schema.json` |
| `Template.v1beta3.schema.json` | `plugins/scaffolder-common/src/Template.v1beta3.schema.json` |

Used by `make validate-schemas` (`python3 -m agp schemas`) for offline checks of catalog entities
and Software Templates. They catch structural errors only; `tests/rhdh-dry-run/` checks templates
against a running Developer Hub.
