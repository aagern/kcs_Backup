# kcs-backup

A CLI tool to export all configuration from a running **Kaspersky Container Security (KCS) 2.4** instance via its OpenAPI and replay it on a fresh instance in the correct dependency order.

## Requirements

- Python 3.11+
- `kubectl` configured with access to the KCS cluster (only needed for the user export step)
- A KCS API token (generate one in the web UI under your user profile)

## Installation

```bash
pip install -e ".[test]"   # dev install with test dependencies
pip install -e "."          # production install
```

After installation the `kcs-backup` console script is available. You can also run the tool directly with `python -m src.main`.

## Authentication

All API calls use the `Tron-Token` HTTP header. Generate a token in the KCS web UI:

1. Log in as an admin user
2. Open your user profile (last item in main menu)
3. Go to **General Information** and find **API Token**
4. Copy the token

Pass the token via `--token` or the `KCS_TOKEN` environment variable.

---

## Commands

### `export` — back up a running instance

```
kcs-backup export [OPTIONS]
```

Connects to a live KCS instance, fetches every exportable resource, and writes a timestamped bundle directory.

| Option | Env var | Default | Description |
|---|---|---|---|
| `--url URL` | `KCS_URL` | *(required)* | KCS base URL including the `/api` path, e.g. `https://kcs.demo.lab/api` |
| `--token TOKEN` | `KCS_TOKEN` | *(required)* | API token (`Tron-Token` value) |
| `--output DIR` | — | `.` | Parent directory where the bundle folder is written |
| `--no-verify-tls` | — | off | Disable TLS certificate verification (needed for self-signed certs) |
| `--host-header HOST` | — | *(none)* | Override the `Host` header; required when connecting through an SSH tunnel to an nginx virtual-host, e.g. `kcs.demo.lab` |
| `--namespace NS` | — | `kcs` | Kubernetes namespace used for the `kubectl` user export |
| `--skip-users` | — | off | Skip the PostgreSQL user export step (if `kubectl` is not available) |

**Examples:**

```bash
# Direct access
kcs-backup export \
  --url https://kcs.demo.lab/api \
  --token kcs_ZsVXo8QsWmYFQlSEOh05 \
  --no-verify-tls \
  --output ./backups

# Through an SSH tunnel (local port 8443 → KCS ingress)
kcs-backup export \
  --url https://localhost:8443/api \
  --host-header kcs.demo.lab \
  --token kcs_ZsVXo8QsWmYFQlSEOh05 \
  --no-verify-tls \
  --output ./backups

# Using environment variables
KCS_URL=https://kcs.demo.lab/api \
KCS_TOKEN=kcs_ZsVXo8QsWmYFQlSEOh05 \
kcs-backup export --no-verify-tls --output ./backups

# Skip user export if kubectl is unavailable
kcs-backup export --url ... --token ... --skip-users
```

---

### `import-bundle` — restore to a fresh instance

```
kcs-backup import-bundle BUNDLE [OPTIONS]
```

Reads a bundle directory produced by `export` and POSTs/PUTs each resource to a target KCS instance in dependency order.

| Argument / Option | Env var | Default | Description |
|---|---|---|---|
| `BUNDLE` | — | *(required)* | Path to the bundle directory, e.g. `./backups/kcs-export-2026-05-17_17-09-53` |
| `--url URL` | `KCS_URL` | *(required)* | Target KCS base URL including `/api` |
| `--token TOKEN` | `KCS_TOKEN` | *(required)* | API token for the target instance |
| `--no-verify-tls` | — | off | Disable TLS certificate verification |

**Example:**

```bash
kcs-backup import-bundle ./backups/kcs-export-2026-05-17_17-09-53 \
  --url https://kcs-new.demo.lab/api \
  --token kcs_NewInstanceToken \
  --no-verify-tls
```

---

## Bundle format

The export command writes a directory named `kcs-export-YYYY-MM-DD_HH-MM-SS/` inside `--output`:

```
kcs-export-2026-05-17_17-09-53/
├── manifest.json                          # tool version, timestamp, source URL
├── config/
│   └── reports-storage.json               # reports storage configuration
├── components/
│   └── scanner-priority.json              # scanner component priority settings
├── integrations/
│   ├── image-registries.json              # container image registries
│   ├── ldap.json                          # LDAP integration settings
│   ├── sso.json                           # SSO (SAML/OIDC) integration
│   ├── llm.json                           # LLM integration settings
│   ├── agent-groups.json                  # agent group definitions
│   ├── notifications-REFERENCE.json       # notification channels (reference only, see below)
│   └── sign-validators-REFERENCE.json     # image signature validators (reference only)
├── policies/
│   ├── scanner.json                       # scanner policies
│   ├── assurance.json                     # assurance policies
│   ├── runtime-profiles.json              # runtime profiles
│   ├── runtime.json                       # runtime policies
│   ├── response.json                      # response policies
│   └── network-reputation.bin             # custom network reputation rules (raw binary)
└── users-REFERENCE.json                   # user accounts (reference only, see below)
```

Files marked **REFERENCE** are exported for documentation purposes only and are not replayed during import — see [Manual steps](#manual-steps-required-after-import) below.

---

## Import dependency order

Resources are created in this sequence because later resources reference IDs from earlier ones:

1. Reports storage config
2. Scanner priority
3. LDAP
4. SSO
5. LLM
6. Image registries *(IDs recorded in mapper)*
7. Agent groups *(IDs recorded in mapper)*
8. Scanner policies *(IDs recorded in mapper)*
9. Assurance policies *(IDs recorded in mapper)*
10. Runtime profiles *(IDs recorded in mapper)*
11. Runtime policies *(profile IDs rewritten via mapper)*
12. Response policies *(notification IDs rewritten via mapper — aborts if unmapped)*
13. Network reputation binary

---

## Secrets handling

Sensitive fields (LDAP bind password, SSO client secret, registry credentials, LLM API key) are **masked as `***`** in KCS GET responses. The bundle stores these placeholders. After import the operator must re-enter credentials manually in the target web UI.

---

## Manual steps required after import

The following items **cannot** be imported automatically:

| Item | Reason | Action |
|---|---|---|
| **Notification channels** (email / Telegram / webhook) | No POST/PUT API endpoint exists | Recreate manually in the target web UI; see `notifications-REFERENCE.json` for reference |
| **Image signature validators** | No POST/PUT API endpoint exists | Recreate manually; see `sign-validators-REFERENCE.json` for reference |
| **User accounts** | Export only, no import API | See `users-REFERENCE.json` — recreate accounts and set passwords manually |
| **Credentials in integrations** | Masked `***` in API responses | Re-enter after import in the target web UI |
| **SIEM/syslog, HashiCorp Vault, proxy/TLS, Cilium** | Helm values only | Re-apply via Helm on the target cluster |
| **License key** | Not exposed via API | Activate manually on the target instance |

> **Response policies with notification channels:** if the source had response policies that referenced notification channels, the import will abort with an error listing the unmapped notification IDs. You must manually recreate the notification channels on the target, then register the old→new ID mapping before re-running import.

---

## SSH tunnel setup

When the KCS instance is not directly reachable, forward a local port through the jump host:

```bash
ssh -fN -L 8443:<KCS_INGRESS_IP>:443 sysadmin@<JUMP_HOST>
```

Then run the export with:

```bash
kcs-backup export \
  --url https://localhost:8443/api \
  --host-header kcs.demo.lab \
  --token <TOKEN> \
  --no-verify-tls
```

The `--host-header` flag sets the `Host` header so nginx virtual-host routing works correctly through the tunnel.

---

## Development

```bash
# Install with test dependencies
pip install -e ".[test]"

# Run all tests
pytest

# Run a single test file
pytest tests/test_export.py -v

# Run a single test by name
pytest tests/test_client.py::test_client_injects_auth_header -v
```

Tests use `respx` to mock `httpx` at the transport level and `pytest-anyio` for async tests. `asyncio_mode = "auto"` is set in `pyproject.toml` — no `@pytest.mark.anyio` decorator is needed on test functions.
