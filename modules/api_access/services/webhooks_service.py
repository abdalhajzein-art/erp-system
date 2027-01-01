import hashlib
import hmac
import ipaddress
import secrets
import socket
from datetime import datetime, timedelta
from urllib.parse import urlparse

import requests

from extensions import db
from modules.api_access.models.webhook_model import WebhookDelivery, WebhookEndpoint


SUPPORTED_EVENTS = {
    "customer.created",
    "customer.updated",
    "customer.archived",
    "supplier.created",
    "supplier.updated",
    "supplier.archived",
}

RETRY_DELAYS_SECONDS = (60, 300, 900)


def create_webhook_secret():
    secret = f"whsec_{secrets.token_urlsafe(32)}"
    return secret, secret[:12]


def validate_webhook_url(url):
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("invalid_url")
    if parsed.username or parsed.password:
        raise ValueError("invalid_url")
    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "localhost.localdomain"}:
        raise ValueError("private_url")

    try:
        addresses = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError("invalid_url") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%", 1)[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise ValueError("private_url")
    return parsed.geturl()


def enqueue_webhook(tenant_id, event_type, data):
    if event_type not in SUPPORTED_EVENTS:
        return []
    endpoints = WebhookEndpoint.query.filter_by(
        tenant_id=tenant_id,
        is_active=True,
    ).all()
    deliveries = []
    for endpoint in endpoints:
        if endpoint.events and event_type not in endpoint.events:
            continue
        event_id = secrets.token_hex(16)
        delivery = WebhookDelivery(
            tenant_id=tenant_id,
            endpoint_id=endpoint.id,
            event_id=event_id,
            event_type=event_type,
            payload={
                "id": event_id,
                "type": event_type,
                "created_at": datetime.utcnow().isoformat() + "Z",
                "tenant_id": tenant_id,
                "data": data,
            },
            status="pending",
        )
        db.session.add(delivery)
        deliveries.append(delivery)
    return deliveries


def sign_webhook_payload(secret, body):
    return "sha256=" + hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()


def deliver_webhook(delivery, now=None):
    endpoint = db.session.get(WebhookEndpoint, delivery.endpoint_id)
    if not endpoint or not endpoint.is_active:
        delivery.status = "cancelled"
        db.session.commit()
        return False

    now = now or datetime.utcnow()
    import json

    body = json.dumps(delivery.payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    timestamp = str(int(now.timestamp()))
    signature = sign_webhook_payload(endpoint.secret, body)
    delivery.attempts = (delivery.attempts or 0) + 1
    try:
        response = requests.post(
            endpoint.url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "DNA-ERP-Webhooks/1.0",
                "X-DNA-Event": delivery.event_type,
                "X-DNA-Delivery": delivery.event_id,
                "X-DNA-Timestamp": timestamp,
                "X-DNA-Signature": signature,
            },
            timeout=5,
            allow_redirects=False,
        )
        delivery.response_status = response.status_code
        delivery.response_body = response.text[:2000]
        if 200 <= response.status_code < 300:
            delivery.status = "delivered"
            delivery.delivered_at = now
            delivery.error = None
            delivery.next_retry_at = None
            db.session.commit()
            return True
        delivery.error = f"HTTP {response.status_code}"
    except requests.RequestException as exc:
        delivery.error = str(exc)[:500]
        delivery.response_status = None

    if delivery.attempts <= len(RETRY_DELAYS_SECONDS):
        delay = RETRY_DELAYS_SECONDS[delivery.attempts - 1]
        delivery.status = "retrying"
        delivery.next_retry_at = now + timedelta(seconds=delay)
    else:
        delivery.status = "failed"
        delivery.next_retry_at = None
    db.session.commit()
    return False
