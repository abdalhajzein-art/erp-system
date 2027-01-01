# Public API v1

The public API is read-only and tenant-scoped. Create a key in **Settings → API
Keys**; the full secret is shown once. Store it in a secret manager and use HTTPS.
Keys are stored as SHA-256 digests, can be scoped and expired, and can be revoked
from the same settings page.

## Authentication

Send the key as a Bearer token:

```http
Authorization: Bearer erp_live_<secret>
```

Available scopes:

| Scope | Access |
|---|---|
| `items:read` | List and read items |
| `customers:read` | List and read customers |
| `suppliers:read` | List and read suppliers |

## Endpoints

All responses use JSON. List endpoints accept `page` (default `1`) and
`per_page` (default `50`, maximum `100`).

| Method | Path | Scope |
|---|---|---|
| `GET` | `/api/v1/items` | `items:read` |
| `GET` | `/api/v1/items/{id}` | `items:read` |
| `GET` | `/api/v1/customers` | `customers:read` |
| `GET` | `/api/v1/customers/{id}` | `customers:read` |
| `GET` | `/api/v1/suppliers` | `suppliers:read` |
| `GET` | `/api/v1/suppliers/{id}` | `suppliers:read` |

Example:

```bash
curl --fail-with-body \
  -H "Authorization: Bearer $ERP_API_KEY" \
  "https://erp.example.com/api/v1/items?page=1&per_page=50"
```

List responses contain `data` and `pagination` (`page`, `per_page`, `total`,
`total_pages`, `has_next`, and `has_previous`). Detail responses contain `data`.
An ID outside the key's tenant returns `404`.

## Errors and current limits

- `401`: missing, invalid, expired, or revoked key.
- `403`: missing scope or inactive tenant.
- `400`: invalid pagination.
- `404`: record not found in the key's tenant.

This first version intentionally exposes read-only endpoints. Write scopes,
webhooks, SDKs, and automated billing/payment processing are not implemented yet.
Rate limiting and per-plan API quotas must be added before broad third-party
distribution.
