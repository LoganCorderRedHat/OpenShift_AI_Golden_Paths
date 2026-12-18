# Configuration

No environment-specific value is hardcoded in templates, charts, or ApplicationSets (spec WP1). Configuration comes in three layers (`docs/decisions.md` #23):

| File | Scope | Schema |
|---|---|---|
| `config/platform.yaml` | Platform defaults, the same at every site: environments (approval mode, allowed sizes, per-team app limit, owner role), the Quickstart catalog, approved image sources | `schemas/platform.schema.json` |
| `platform/profiles/sizes.yaml` | Size profiles: namespace ResourceQuota and LimitRange | `schemas/sizes.schema.json` |
| Site file | One installation: cluster, domain, Git and repositories, Argo CD, storage, registries, models, hardware profiles, network, identity | `schemas/site.schema.json` |

The real site file lives in the deployments repository at `platform-config/site.yaml`, owned by platform administrators through CODEOWNERS. This public repository holds only examples:

- `sites/example-connected.yaml`: a connected cluster (the CI tests use it).
- `sites/example-disconnected.yaml`: mirror registry, internal Git server, ODF storage. **Untested** (disconnected installs are documented, not tested; decision 19).

## What each spec WP1 item maps to

| Item | Where |
|---|---|
| Cluster names and API endpoints | site `cluster.name`, `cluster.apiURL`; Argo CD destinations in `gitops.environments.<env>.destinationName` |
| Application base domain | site `cluster.appsDomain` |
| Git provider and organization | site `git.provider`, `git.host`, `git.organization` |
| GitOps repositories | site `git.templateRepo`, `git.deploymentsRepo` (URL and revision) |
| Storage classes | site `storage.defaultClass`, `storage.rwxClass` |
| Hardware profiles | site `hardwareProfiles.available` (OpenShift AI HardwareProfile names) |
| Approved models | session 4/5: catalog entries reference modelcar images, which the image policy checks |
| Shared model endpoints | site `models.sharedEndpoints` (session 5) |
| Container registries | site `registries.mirrors` (source → mirror, turned into an ImageDigestMirrorSet) |
| Approved image sources | `config/platform.yaml` `imagePolicy` plus site `imagePolicy.additionalAllowed` |
| Connected vs disconnected | site `site.connectivity` |

## Who reads what

- **CI** (`python3 -m agp deployments`) loads all three and validates them against their schemas and each other. A broken config fails CI.
- **Argo CD** reads `config/platform.yaml` and `sizes.yaml` from this repository at `site.git.templateRepo.revision`, the revision CI uses.
- **The bootstrap** (`make bootstrap-render SITE=...`) bakes site values into the ApplicationSets and AppProjects. Re-render and re-apply it after changing repository URLs, destinations, the namespace prefix, storage class, network CIDRs, or enabling a Quickstart.
