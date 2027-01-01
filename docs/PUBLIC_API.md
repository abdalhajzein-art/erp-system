# Public API v1

The public API is tenant-scoped, with read access and limited customer/supplier
write operations. Create a key in **Settings → API Keys**; the full secret is
shown once. Store it in a secret manager and use HTTPS. Keys are stored as
SHA-256 digests, can be scoped and expired, and can be revoked from the same
settings page.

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
| `customers:write` | Create, update, and archive customers |
| `suppliers:read` | List and read suppliers |
| `suppliers:write` | Create, update, and archive suppliers |

Per-key request limits are enforced per fixed 60-second window using the
tenant's plan: Starter `60`, Growth `300`, and Enterprise `1000` requests per
minute. Responses include `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and
`X-RateLimit-Reset`; a limited request returns `429` and `Retry-After`.

The tenant also has a shared monthly quota across all its API keys: Starter
`10,000`, Growth `100,000`, and Enterprise `1,000,000` requests per UTC month.
Requests that pass authentication, scope, tenant-status, and per-minute checks
count toward this quota. Responses include `X-API-Quota-Limit`,
`X-API-Quota-Remaining`, and `X-API-Quota-Reset`.

## Endpoints

All responses use JSON. List endpoints accept `page` (default `1`) and
`per_page` (default `50`, maximum `100`).

| Method | Path | Scope |
|---|---|---|
| `GET` | `/api/v1/items` | `items:read` |
| `GET` | `/api/v1/items/{id}` | `items:read` |
| `GET` | `/api/v1/customers` | `customers:read` |
| `GET` | `/api/v1/customers/{id}` | `customers:read` |
| `POST` | `/api/v1/customers` | `customers:write` |
| `PATCH` | `/api/v1/customers/{id}` | `customers:write` |
| `DELETE` | `/api/v1/customers/{id}` | `customers:write` |
| `GET` | `/api/v1/suppliers` | `suppliers:read` |
| `GET` | `/api/v1/suppliers/{id}` | `suppliers:read` |
| `POST` | `/api/v1/suppliers` | `suppliers:write` |
| `PATCH` | `/api/v1/suppliers/{id}` | `suppliers:write` |
| `DELETE` | `/api/v1/suppliers/{id}` | `suppliers:write` |

Create requests require a JSON object with a non-empty `name`. Optional
allowlisted string fields are `email`, `phone`, `address`, `type`, and `tags`.
The tenant is always derived from the API key; tenant IDs and other fields are
rejected. Successful creates return `201 Created`, the new record in `data`,
and a `Location` header.
Patch requests accept a non-empty subset of the same fields. Deleting a record
archives it instead of physically removing it, preserving references from
orders and accounting history; repeated deletion remains successful. Archived
records are excluded from normal list and detail endpoints.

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
- `400`: malformed create payload, unsupported fields, or field validation error.
- `429`: per-key plan rate limit exceeded; retry after `Retry-After`.
- `429` with `monthly_quota_exceeded`: tenant monthly API quota exceeded.
- `404`: record not found in the key's tenant.

Write access is limited to creating/updating/archiving customers and suppliers.
Item writes, restoring archived records, SDKs, and automated billing/payment
processing are not implemented yet. Review usage and limits before broad
third-party distribution.

## Webhooks

Configure delivery endpoints under **Settings → API Keys → manage webhook
destinations**. The endpoint supports HTTPS public hosts and an event allowlist.
Private, loopback, link-local, reserved, and multicast destinations are rejected.

Supported events:

- `customer.created`
- `customer.updated`
- `customer.archived`
- `supplier.created`
- `supplier.updated`
- `supplier.archived`

Each delivery includes JSON over the request body and these headers:

```http
X-DNA-Event: customer.created
X-DNA-Delivery: <event-id>
X-DNA-Timestamp: <unix-timestamp>
X-DNA-Signature: sha256=<hmac>
```

Verify the signature using the raw request body and the secret shown once when
the endpoint is created:

```python
import hashlib
import hmac

expected = "sha256=" + hmac.new(
    webhook_secret.encode("utf-8"),
    raw_body,
    hashlib.sha256,
).hexdigest()

valid = hmac.compare_digest(expected, signature_header)
```

Deliveries are persisted before dispatch. The UI and `scripts/deliver_webhooks.py`
can retry pending, retrying, or failed deliveries. A successful HTTP `2xx`
response marks the delivery delivered; non-2xx responses and transport errors
use 60-second, 5-minute, and 15-minute retry delays before final failure.

## Idempotency

Mutating requests (`POST`, `PATCH`, `PUT`, and `DELETE`) may send an
`Idempotency-Key` from 8 to 128 characters. Reusing the key with the same raw
JSON body returns the original response with `Idempotency-Replayed: true`.
Reusing it with different JSON returns `409 idempotency_key_reused`.

## Python SDK

The repository includes a minimal Python client at `sdk/dna_erp.py`:

```python
from sdk.dna_erp import DnaErpClient

erp = DnaErpClient("https://erp.example.com", "erp_live_<secret>")
customers = erp.create_customer("Acme", email="billing@example.com")
```

The SDK attaches unique idempotency keys to mutating requests.
