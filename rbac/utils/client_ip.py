# -*- coding: utf-8 -*-
"""عنوان العميل الحقيقي خلف الوكيل/موزّع الحمل.

PythonAnywhere (وكل المنصات السحابية) تضع التطبيق خلف وكلاء، فيصير
request.remote_addr عنوان الوكيل — ويتغيّر بين الطلبات. لأغراض التسجيل
نقرأ IP العميل من الترويسات القياسية، مع التراجع الآمن إلى remote_addr.
"""
from flask import request


def client_ip() -> str:
    """يرجع IP العميل الأقرب للحقيقة المتاحة."""
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        first = xff.split(",")[0].strip()
        if first:
            return first[:64]
    real = request.headers.get("X-Real-IP", "").strip()
    if real:
        return real[:64]
    return (request.remote_addr or "")[:64]
