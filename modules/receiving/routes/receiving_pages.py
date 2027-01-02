# -*- coding: utf-8 -*-
"""صفحات استلام HTML (المرحلة 6).

كان هنا مسار GET ينشئ مستند استلام كأثر جانبي بلا حماية ويعرض قالبًا غير موجود،
ومسار عرض يعتمد القالب نفسه. أُزيل مسار الإنشاء (الإنشاء يتم عبر
`POST /api/receiving/create` المحمي) وصار مسار العرض يوجّه إلى نسخة الطباعة النظيفة.
"""
from flask import Blueprint, abort, redirect, request, url_for
from flask_login import login_required

from rbac.middleware.access_control import permission_required

receiving_pages = Blueprint("receiving_pages", __name__)


@receiving_pages.get("/receiving/view/<int:receiving_id>")
@login_required
@permission_required("purchase_orders.view")
def receiving_view_page(receiving_id):
    from modules.receiving.services.receiving_service import ReceivingService

    header = ReceivingService.get_receiving(receiving_id)
    if not header:
        abort(404)
    return redirect(url_for("print_docs.receiving", receiving_id=header.id), code=303)
