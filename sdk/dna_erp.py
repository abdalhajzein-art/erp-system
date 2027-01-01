import uuid

import requests


class DnaErpClient:
    def __init__(self, base_url, api_key, timeout=10):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def _request(self, method, path, **kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        headers["Authorization"] = f"Bearer {self.api_key}"
        if method.upper() in {"POST", "PATCH", "PUT", "DELETE"}:
            headers.setdefault("Idempotency-Key", str(uuid.uuid4()))
        response = requests.request(
            method,
            f"{self.base_url}{path}",
            headers=headers,
            timeout=self.timeout,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()

    def list_items(self, page=1, per_page=50):
        return self._request(
            "GET",
            "/api/v1/items",
            params={"page": page, "per_page": per_page},
        )

    def get_item(self, item_id):
        return self._request("GET", f"/api/v1/items/{item_id}")

    def create_customer(self, name, **fields):
        payload = {"name": name, **fields}
        return self._request("POST", "/api/v1/customers", json=payload)

    def update_customer(self, customer_id, **fields):
        return self._request(
            "PATCH",
            f"/api/v1/customers/{customer_id}",
            json=fields,
        )

    def archive_customer(self, customer_id):
        return self._request("DELETE", f"/api/v1/customers/{customer_id}")

    def create_supplier(self, name, **fields):
        payload = {"name": name, **fields}
        return self._request("POST", "/api/v1/suppliers", json=payload)

    def update_supplier(self, supplier_id, **fields):
        return self._request(
            "PATCH",
            f"/api/v1/suppliers/{supplier_id}",
            json=fields,
        )

    def archive_supplier(self, supplier_id):
        return self._request("DELETE", f"/api/v1/suppliers/{supplier_id}")
