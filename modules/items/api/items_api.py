from flask import request
from flask import Blueprint
from flask_login import current_user

from rbac.middleware.access_control import permission_required

bp = Blueprint("items_api", __name__, url_prefix="/items/api")

from modules.items.models.items_model import Item, ItemUnit, ItemAttribute, parse_expiry_date, parse_shelf_life_days
from modules.items.services.core.items_service import items_service
from extensions import db
from sqlalchemy import func, or_
from modules.items.services.overview.overview_service import get_item_overview
from core.product_intelligence.naming import normalize_name, semantic_normalize_name

# 🔥 استيراد الإشعارات
from modules.notifications.services.notifications_service import notify_item


# ============================================================
# UI PROFILE — حقول قطاع الصنف الديناميكية (ذكاء القطاع، PR #4)
# ============================================================
@bp.get("/ui-profile")
@permission_required("items.view")
def api_item_ui_profile():
    """حقول الصنف الديناميكية الخاصة بقطاع الشركة الحالية + HTML جاهز.
    قطاع بلا حقول تخص الأصناف يعيد count=0 وhtml فارغاً — لا إغراق للنموذج."""
    from core.dna.sector_fields import entity_form_payload

    return _success(entity_form_payload("item"))


# ============================================================
# Helpers
# ============================================================

def _success(data: dict | None = None, status: str = "success", code: int = 200):
    payload = {"ok": True, "status": status}
    if data:
        payload.update(data)
    return payload, code


def _error(message: str, status: str = "error", code: int = 400, **extra):
    payload = {"ok": False, "status": status, "error": message}
    if extra:
        payload.update(extra)
    return payload, code


def _with_tenant(query):
    try:
        tenant_id = getattr(current_user, "tenant_id", None)
        if tenant_id is not None:
            return query.filter(Item.tenant_id == tenant_id)
    except Exception:
        return query
    return query


# ============================================================
# CREATE
# ============================================================

@bp.post("/create")
@bp.post("/add")
@permission_required("items.add")
def api_create_item():
    data = request.get_json() or {}

    try:
        result = items_service.create(data)

        # Duplicate detection
        if isinstance(result, dict) and result.get("duplicate"):
            return _error(
                message="تم العثور على أصناف مشابهة",
                status="duplicate",
                code=409,
                suggestions=result.get("suggestions", []),
            )

        # 🔥 إشعار: إنشاء صنف
        if isinstance(result, int):
            item = Item.query.get(result)
            notify_item("created", item)

        return _success({"item": result})

    except Exception as e:
        return _error(str(e))


@bp.post("/create-fast")
@permission_required("items.add")
def api_create_item_fast():
    data = request.get_json() or {}

    try:
        new_id = items_service.create_fast(data)

        # 🔥 إشعار: إنشاء صنف
        item = Item.query.get(new_id)
        # المسار السريع (SQL خام) لا يمرّ على عمود الحقول الديناميكية — تُحفظ منظّفةً هنا
        if data.get("dynamic_fields"):
            item.dynamic_fields = items_service._clean_dynamic_fields({}, data.get("dynamic_fields"))
            db.session.commit()
        notify_item("created", item)

        return _success({"item": new_id, "mode": "turbo"})
    except Exception as e:
        return _error(str(e))


# ============================================================
# UPDATE
# ============================================================

@bp.put("/update/<int:item_id>")
@permission_required("items.edit")
def api_update_item(item_id):
    data = request.get_json() or {}

    try:
        result = items_service.update(item_id, data)

        # Duplicate detection
        if isinstance(result, dict) and result.get("duplicate"):
            return _error(
                message=result.get("message", "يوجد صنف آخر بنفس الاسم"),
                status="duplicate",
                code=409,
                existing_item=result.get("existing_item", {}),
            )

        # 🔥 إشعار: تعديل صنف
        item = Item.query.get(item_id)
        notify_item("updated", item)

        return _success({"item": item_id})

    except Exception as e:
        return _error(str(e))


# ============================================================
# DELETE (Hard Delete)
# ============================================================

@bp.delete("/delete/<int:item_id>")
@permission_required("items.delete")
def api_delete_item(item_id):
    try:
        # 🔥 نجيب بيانات الصنف قبل الحذف
        item = Item.query.get(item_id)

        items_service.delete(item_id)

        # 🔥 إشعار: حذف نهائي
        notify_item("deleted_hard", item)

        return _success()
    except Exception as e:
        return _error(str(e))


# ============================================================
# ARCHIVE / RESTORE / RECYCLE / PURGE
# ============================================================

def _simple_action(action_fn, item_id):
    try:
        action_fn(item_id)
        return _success()
    except Exception as e:
        return _error(str(e))


@bp.post("/archive/<int:item_id>")
@permission_required("items.delete")
def api_archive_item(item_id):

    item = Item.query.get(item_id)
    resp = _simple_action(items_service.archive, item_id)

    if resp[0].get("ok"):
        notify_item("archived", item)

    return resp


@bp.post("/restore/<int:item_id>")
@permission_required("items.delete")
def api_restore_item(item_id):

    item = Item.query.get(item_id)
    resp = _simple_action(items_service.restore, item_id)

    if resp[0].get("ok"):
        notify_item("restored", item)

    return resp


@bp.post("/recycle/<int:item_id>")
@permission_required("items.delete")
def api_recycle_item(item_id):

    item = Item.query.get(item_id)
    resp = _simple_action(items_service.move_to_recycle, item_id)

    if resp[0].get("ok"):
        notify_item("deleted_soft", item)

    return resp


@bp.post("/purge/<int:item_id>")
@permission_required("items.delete")
def api_purge_item(item_id):

    item = Item.query.get(item_id)
    resp = _simple_action(items_service.purge, item_id)

    if resp[0].get("ok"):
        notify_item("deleted_hard", item)

    return resp


# ============================================================
# BULK ARCHIVE / RESTORE
# ============================================================

@bp.post("/archive-bulk")
@permission_required("items.delete")
def api_archive_bulk():
    payload = request.get_json() or {}

    mode = payload.get("mode")
    query_text = (payload.get("query") or "").strip()
    type_filter = payload.get("filter_type")
    behavior_filter = payload.get("filter_behavior")

    try:
        q = Item.query.filter(Item.status == "active")
        q = _with_tenant(q)

        if mode != "show_all":

            if query_text:
                raw = query_text
                normalized = normalize_name(raw)
                semantic = semantic_normalize_name(raw)

                q = q.filter(
                    or_(
                        Item.name.ilike(f"%{raw}%"),
                        Item.normalized_name.ilike(f"%{normalized}%"),
                        Item.normalized_name.ilike(f"%{semantic}%"),
                    )
                )

            if type_filter and type_filter != "any":
                q = q.filter(Item.type == type_filter)

            if behavior_filter and behavior_filter != "any":
                q = q.filter(Item.behavior == behavior_filter)

        items = q.all()

        for item in items:
            item.status = "archived"

        db.session.commit()

        return _success({"count": len(items)})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.post("/archive/restore-all")
@permission_required("items.delete")
def api_restore_all_from_archive():
    try:
        q = Item.query.filter(Item.status == "archived")
        q = _with_tenant(q)
        items = q.all()

        for item in items:
            item.status = "active"

        db.session.commit()

        return _success({"count": len(items)})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.post("/recycle/restore-all")
@permission_required("items.delete")
def api_restore_all_from_recycle():
    try:
        q = Item.query.filter(Item.status == "deleted")
        q = _with_tenant(q)
        items = q.all()

        for item in items:
            item.status = "active"

        db.session.commit()

        return _success({"count": len(items)})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.post("/archive/send-all-to-recycle")
@permission_required("items.delete")
def api_archive_send_all_to_recycle():
    try:
        q = Item.query.filter(Item.status == "archived")
        q = _with_tenant(q)
        items = q.all()

        for item in items:
            item.status = "deleted"

        db.session.commit()

        return _success({"count": len(items)})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


# ============================================================
# UNITS API
# ============================================================

@bp.get("/unit/list/<int:item_id>")
@permission_required("items.view")
def api_list_units(item_id):
    try:
        units = ItemUnit.query.filter_by(item_id=item_id).all()
        return _success({"units": [u.to_dict() for u in units]})
    except Exception as e:
        return _error(str(e))


@bp.post("/unit/add/<int:item_id>")
@permission_required("items.edit")
def api_add_unit(item_id):
    data = request.get_json() or {}

    name = data.get("name")
    factor = data.get("factor")
    is_base = data.get("is_base", False)

    if not name:
        return _error("اسم الوحدة مطلوب")

    try:
        unit = ItemUnit(
            item_id=item_id,
            name=name,
            factor=factor,
            is_base=is_base,
        )

        db.session.add(unit)
        db.session.commit()

        items_service.recalc_identity(item_id, return_details=False)

        return _success({"unit": unit.to_dict()})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.put("/unit/update/<int:unit_id>")
@permission_required("items.edit")
def api_update_unit(unit_id):
    data = request.get_json() or {}

    try:
        unit = ItemUnit.query.get_or_404(unit_id)

        if "name" in data:
            unit.name = data["name"]

        if "factor" in data:
            unit.factor = data["factor"]

        if "is_base" in data:
            unit.is_base = data["is_base"]

        db.session.commit()

        items_service.recalc_identity(unit.item_id, return_details=False)

        return _success({"unit": unit.to_dict()})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.delete("/unit/delete/<int:unit_id>")
@permission_required("items.edit")
def api_delete_unit(unit_id):
    try:
        unit = ItemUnit.query.get_or_404(unit_id)
        item_id = unit.item_id

        db.session.delete(unit)
        db.session.commit()

        items_service.recalc_identity(item_id, return_details=False)

        return _success()

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


# ============================================================
# ATTRIBUTES API
# ============================================================

@bp.get("/attribute/list/<int:item_id>")
@permission_required("items.view")
def api_list_attributes(item_id):
    try:
        attrs = ItemAttribute.query.filter_by(item_id=item_id).all()
        return _success({"attributes": [a.to_dict() for a in attrs]})
    except Exception as e:
        return _error(str(e))


@bp.post("/attribute/add/<int:item_id>")
@permission_required("items.edit")
def api_add_attribute(item_id):
    data = request.get_json() or {}

    key = data.get("key")
    if not key:
        return _error("اسم الخاصية مطلوب")

    try:
        attr = ItemAttribute(
            item_id=item_id,
            key=key,
            type=data.get("type", "text"),
            value=data.get("value"),
        )

        db.session.add(attr)
        db.session.commit()

        items_service.recalc_identity(item_id, return_details=False)

        return _success({"attribute": attr.to_dict()})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.put("/attribute/update/<int:attr_id>")
@permission_required("items.edit")
def api_update_attribute(attr_id):
    data = request.get_json() or {}

    try:
        attr = ItemAttribute.query.get_or_404(attr_id)

        if "key" in data:
            attr.key = data["key"]

        if "type" in data:
            attr.type = data["type"]

        if "value" in data:
            attr.value = data["value"]

        db.session.commit()

        items_service.recalc_identity(attr.item_id, return_details=False)

        return _success({"attribute": attr.to_dict()})

    except Exception as e:
        db.session.rollback()
        return _error(str(e))


@bp.delete("/attribute/delete/<int:attr_id>")
@permission_required("items.edit")
def api_delete_attribute(attr_id):
    try:
        attr = ItemAttribute.query.get_or_404(attr_id)
        item_id = attr.item_id

        db.session.delete(attr)
        db.session.commit()

        items_service.recalc_identity(item_id, return_details=False)

        return _success()

    except Exception as e:
        db.session.rollback()
        return _error(str(e))

# ============================================================
# FULLVIEW API (موحّد + نظيف)
# ============================================================

@bp.get("/full/<int:item_id>")
@permission_required("items.view")
def api_item_fullview(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"item": data["item"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/details/<int:item_id>")
@permission_required("items.view")
def api_item_details(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"item": data["item"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/stats/<int:item_id>")
@permission_required("items.view")
def api_item_stats(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"stats": data["item"]["stats"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/last-orders/<int:item_id>")
@permission_required("items.view")
def api_item_last_orders(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"orders": data["item"]["relations"]["last_orders"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/suppliers/<int:item_id>")
@permission_required("items.view")
def api_item_suppliers(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"suppliers": data["item"]["relations"]["suppliers"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/warehouses/<int:item_id>")
@permission_required("items.view")
def api_item_warehouses(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"warehouses": data["item"]["relations"]["warehouses"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/prices/<int:item_id>")
@permission_required("items.view")
def api_item_prices(item_id):
    try:
        data = items_service.fullview(item_id)
        return _success({"prices": data["item"]["relations"]["prices"]})
    except Exception as e:
        return _error(str(e))


@bp.get("/next-code")
@permission_required("items.view")
def api_next_code():
    try:
        code = items_service.get_next_code()
        return _success({"code": code})
    except Exception as e:
        return _error(str(e))


# ============================================================
# SEARCH API (موحّد + نظيف)
# ============================================================

@bp.get("/search")
@permission_required("items.view")
def api_search_items():
    q = request.args.get("q", "").strip()
    if not q:
        return _success({"items": []})

    try:
        items = items_service.autocomplete(q)
        return _success({"items": items})
    except Exception as e:
        return _error(str(e))


@bp.get("/search_all")
@permission_required("items.view")
def api_search_all_items():
    q = request.args.get("q", "").strip()
    if not q:
        return _success({"items": []})

    try:
        items = items_service.search_all(q)
        return _success({"items": items})
    except Exception as e:
        return _error(str(e))


@bp.get("/search_paginated")
@permission_required("items.view")
def api_search_paginated():
    q = request.args.get("query", "").strip()
    type_filter = request.args.get("type_filter", "any")
    behavior_filter = request.args.get("behavior_filter", "any")

    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 100))
    except Exception:
        page, page_size = 1, 100

    from modules.items.services.search.search_service import search_items

    try:
        result = search_items(
            query=q,
            type_filter=type_filter,
            behavior_filter=behavior_filter,
            page=page,
            page_size=page_size
        )
        return _success(result)
    except Exception as e:
        return _error(str(e))


# ============================================================
# LIST API (مع tenant filtering)
# ============================================================

@bp.get("/list")
@permission_required("items.view")
def api_list_items():
    try:
        q = Item.query.filter(Item.status != "deleted")
        q = _with_tenant(q)

        items = q.order_by(Item.name.asc()).all()

        return _success({"items": [get_item_overview(i.id) for i in items]})

    except Exception as e:
        return _error(str(e))


# ============================================================
# PAGINATED LIST (مع tenant filtering)
# ============================================================

@bp.get("/show_all_paginated")
@permission_required("items.view")
def api_show_all_paginated():
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 100))
    except Exception:
        page, page_size = 1, 100

    # المرحلة 6: حدّ أقصى لحجم الصفحة + الفرز بعمود فاصل ثانوي لثبات الترتيب
    page = max(page, 1)
    page_size = min(max(page_size, 1), 200)

    try:
        from modules.items.services.overview.overview_service import get_items_overview_batch

        q = Item.query.filter(Item.status != "deleted")
        q = _with_tenant(q)

        total = q.count()

        items = (
            q.order_by(Item.name.asc(), Item.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        # المرحلة 6: تجميع الإحصاءات لكل صفحة بدل ~12 استعلامًا لكل صنف (N+1)
        return _success({
            "items": get_items_overview_batch(items),
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_next": (page * page_size) < total
        })

    except Exception as e:
        return _error(str(e))
        
# ============================================================
# DUPLICATES / CONSOLIDATION
# ============================================================

from core.product_intelligence.consolidation import consolidation_engine


@bp.get("/duplicates/exact")
@permission_required("items.view")
def api_duplicates_exact():
    try:
        groups = consolidation_engine.find_exact_duplicates()
        return _success({"groups": groups})
    except Exception as e:
        return _error(str(e))


@bp.get("/duplicates/fuzzy")
@permission_required("items.view")
def api_duplicates_fuzzy():
    try:
        results = consolidation_engine.find_fuzzy_duplicates()
        return _success({"matches": results})
    except Exception as e:
        return _error(str(e))


@bp.post("/duplicates/merge")
@permission_required("items.edit")
def api_merge_two_items():
    data = request.get_json() or {}
    master_id = data.get("master_id")
    duplicate_id = data.get("duplicate_id")

    if not master_id or not duplicate_id:
        return _error("master_id و duplicate_id مطلوبان")

    try:
        success = consolidation_engine.merge_items(master_id, duplicate_id)
        return _success({"merged": success})
    except Exception as e:
        return _error(str(e))


@bp.post("/duplicates/merge-group")
@permission_required("items.edit")
def api_merge_group():
    data = request.get_json() or {}
    items_list = data.get("items", [])

    if not isinstance(items_list, list) or len(items_list) < 2:
        return _error("قائمة العناصر غير صالحة")

    try:
        merged = consolidation_engine.merge_group(items_list)
        return _success({"merged_count": merged})
    except Exception as e:
        return _error(str(e))


@bp.post("/duplicates/auto-clean")
@permission_required("items.edit")
def api_auto_clean_duplicates():
    try:
        groups = consolidation_engine.find_exact_duplicates()
        total_merged = 0

        for key, items_list in groups.items():
            total_merged += consolidation_engine.merge_group(items_list)

        return _success({
            "merged_total": total_merged,
            "groups_cleaned": len(groups)
        })

    except Exception as e:
        return _error(str(e))


# ============================================================
# REPORTS
# ============================================================

@bp.get("/report")
@permission_required("items.view")
def api_items_report():
    try:
        q = Item.query.filter(Item.status != "deleted")
        q = _with_tenant(q)

        items = q.all()

        report = [{
            "id": item.id,
            "name": item.name,
            "status": item.status,
            "base_price": item.base_price,
            "cost_price": item.cost_price,
            "created_at": str(item.created_at) if item.created_at else None,
        } for item in items]

        return _success({"report": report})

    except Exception as e:
        return _error(str(e))


# ============================================================
# KPI
# ============================================================

@bp.get("/kpi/items")
@permission_required("items.view")
def api_items_kpi():
    try:
        q = Item.query.filter(Item.status == "active")
        q = _with_tenant(q)

        total = q.count()

        types = (
            db.session.query(func.count(func.distinct(Item.type)))
            .filter(Item.status == "active")
        )
        types = _with_tenant(types).scalar() or 0

        behaviors = (
            db.session.query(func.count(func.distinct(Item.behavior)))
            .filter(Item.status == "active")
        )
        behaviors = _with_tenant(behaviors).scalar() or 0

        units = (
            db.session.query(func.count(func.distinct(ItemUnit.name)))
        ).scalar() or 0

        return _success({
            "total": int(total),
            "types": int(types),
            "units": int(units),
            "behaviors": int(behaviors),
        })

    except Exception as e:
        return _error(str(e))


# ============================================================
# AUTOCOMPLETE (INTELLIGENT)
# ============================================================

from core.product_intelligence.engine import product_engine as _product_engine
from modules.items.services.core.items_service import items_service as _items_service


@bp.get("/autocomplete")
@permission_required("items.view")
def api_items_autocomplete():
    q = request.args.get("q", "").strip()

    if not q:
        return _success({"items": []})

    try:
        items = _items_service.autocomplete(q)
    except Exception:
        items = []

    cleaned_name = None
    if _product_engine:
        try:
            analysis = _product_engine.analyze_item(q)
            cleaned_name = analysis.get("cleaned_name")
        except Exception:
            cleaned_name = None

    return _success({
        "items": items,
        "cleaned_name": cleaned_name,
    })


# ============================================================
# CHECK DUPLICATE (INTELLIGENT)
# ============================================================

@bp.get("/check_duplicate")
@permission_required("items.view")
def api_items_check_duplicate():
    name = request.args.get("name", "").strip()

    if not name:
        return _error("name_required")

    analysis = None
    if _product_engine:
        try:
            analysis = _product_engine.analyze_item(name)
        except Exception:
            analysis = None

    exact = analysis.get("exact_match") if analysis else False
    existing = analysis.get("existing_item") if analysis else None
    similar = analysis.get("similar_matches") if analysis else []

    legacy = _items_service.check_duplicate_item(name) or []

    # Exact duplicate
    if exact and existing:
        return _error(
            message="يوجد صنف آخر بنفس الاسم بعد التطبيع",
            status="duplicate",
            code=409,
            mode="exact",
            existing_item=existing,
            similar=similar,
            legacy=legacy,
        )

    # Similar duplicates
    if similar or legacy:
        return _error(
            message="يوجد أصناف مشابهة للاسم المدخل",
            status="duplicate",
            code=409,
            mode="similar",
            similar=similar,
            legacy=legacy,
        )

    return _success({"duplicate": False})


# ============================================================
# QUICK CREATE
# ============================================================

@bp.post("/quick-create")
@permission_required("items.add")
def api_quick_create():
    data = request.get_json() or {}

    name = data.get("name", "").strip()
    price = float(data.get("price", 0))

    if not name:
        return _error("اسم الصنف مطلوب")

    try:
        normalized = items_service.normalize_text(name)

        # Check existing
        q = Item.query.filter(Item.normalized_name == normalized)
        q = _with_tenant(q)
        existing = q.first()

        if existing:
            return _success({
                "item_id": existing.id,
                "name": existing.name,
                "exists": True
            })

        # Create new item
        try:
            shelf_life_days = parse_shelf_life_days(data.get("shelf_life_days"))
            expiry_date = parse_expiry_date(data.get("expiry_date"))
        except ValueError as e:
            return _error(str(e))

        new_item = Item(
            name=name,
            normalized_name=normalized,
            # items.code NOT NULL — كان الإنشاء السريع ينهار بلا رمز
            code=data.get("code") or items_service._generate_next_code(),
            base_price=price or 0,
            cost_price=price or 0,
            shelf_life_days=shelf_life_days,
            expiry_date=expiry_date,
            status="active",
            tenant_id=current_user.tenant_id
        )

        db.session.add(new_item)
        db.session.commit()

        return _success({
            "item_id": new_item.id,
            "name": new_item.name,
            "exists": False
        })

    except Exception as e:
        db.session.rollback()
        return _error(str(e))                        