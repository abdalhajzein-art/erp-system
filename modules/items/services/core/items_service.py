from datetime import datetime

from flask_login import current_user
from sqlalchemy import func, insert, text

from extensions import db

# Models
from modules.items.models.items_model import (
    Item,
    PendingItemDeletion,
    parse_expiry_date,
    parse_shelf_life_days,
)

# Core Services (Legacy)
from modules.items.services.core.core_service import (
    normalize_text as legacy_normalize_text,
    check_duplicate_item as core_check_duplicate,
)

# Product Intelligence Engine
try:
    from core.product_intelligence.engine import product_engine
except Exception:
    product_engine = None

# Naming / Normalization / Identity Engine
from core.product_intelligence.naming import (
    normalize_name,
    semantic_normalize_name,
    smart_naming_engine,
    identity_engine,
)

# Turbo Engine v2 (Lazy Loaded)
from core.turbo_engine import TurboEngine, turbo_engine

# Search Services
from modules.items.services.search.search_service import (
    autocomplete_items,
    normalized_search_items,
    search_items as _search_items,
    list_all_items as _list_all_items,
)

# Overview / Stats / Relations / FullView / Report
from modules.items.services.overview.overview_service import get_item_overview
from modules.items.services.stats.stats_service import get_item_stats
from modules.items.services.relations.relations_service import (
    get_item_last_orders,
    get_item_suppliers,
    get_item_warehouses,
    get_item_prices,
    get_item_advanced_relations,
)
from modules.items.services.fullview.fullview_service import get_item_fullview
from modules.items.services.report.report_service import get_items_report


# ============================================================
# ENTERPRISE v4 — Items Service
# ============================================================
class ItemsService:
    """
    Enterprise v4 — Unified Items Service
    Clean — Modular — Fast — Normalization‑Aware — Backward Compatible
    """

    # --------------------------------------------------------
    # TurboEngine Lazy Initialization
    # --------------------------------------------------------
    def _get_turbo(self):
        global turbo_engine
        if turbo_engine is None:
            turbo_engine = TurboEngine()
        return turbo_engine

    # --------------------------------------------------------
    # Tenant Helper
    # --------------------------------------------------------
    def _get_tenant_id(self):
        if current_user and current_user.is_authenticated:
            return current_user.tenant_id
        raise ValueError("tenant_id is required but current_user is not authenticated")

    # --------------------------------------------------------
    # Validation Layer
    # --------------------------------------------------------
    def _validate(self, data):
        if not (data.get("name") or "").strip():
            raise ValueError("Item name is required")

    # --------------------------------------------------------
    # NEXT CODE (Auto‑Increment Preview)
    # --------------------------------------------------------
    def get_next_code(self):
        last_item = Item.query.order_by(Item.id.desc()).first()

        if not last_item or not last_item.code:
            return "ITM-0001"

        try:
            prefix, num = last_item.code.split("-")
            num = int(num) + 1
            return f"{prefix}-{num:04d}"
        except Exception:
            return "ITM-0001"

    # --------------------------------------------------------
    # Auto‑Code Generator (numeric only)
    # --------------------------------------------------------
    def _generate_next_code(self):
        last = (
            db.session.query(Item.code)
            .filter(Item.code.isnot(None))
            .order_by(Item.id.desc())
            .first()
        )

        if not last or not last[0]:
            return "0001"

        try:
            num = int(last[0])
        except Exception:
            num = 0

        return str(num + 1).zfill(4)

    # --------------------------------------------------------
    # Row Builder (Unified, Normalization‑Aware)
    # --------------------------------------------------------
    def _build_row(self, data, now=None):
        if now is None:
            now = datetime.utcnow()

        raw_name = (data.get("name") or "").strip()
        normalized = normalize_name(raw_name)

        tenant_id = data.get("tenant_id")
        if tenant_id is None:
            tenant_id = self._get_tenant_id()

        return {
            "name": raw_name or None,
            "normalized_name": normalized,
            "code": data.get("code"),
            "type": data.get("type") or "normal",
            "behavior": data.get("behavior") or "simple",
            "has_weight": bool(data.get("has_weight", False)),
            "has_volume": bool(data.get("has_volume", False)),
            "is_composite": bool(data.get("is_composite", False)),
            "is_expirable": bool(data.get("is_expirable", False)),
            "is_batch_tracked": bool(data.get("is_batch_tracked", False)),
            "is_serial_tracked": bool(data.get("is_serial_tracked", False)),
            "base_price": float(data.get("base_price") or 0),
            "cost_price": float(data.get("cost_price") or 0),
            "shelf_life_days": parse_shelf_life_days(data.get("shelf_life_days")),
            "expiry_date": parse_expiry_date(data.get("expiry_date")),
            "status": data.get("status") or "active",
            "tenant_id": tenant_id,
            "created_at": now,
            "updated_at": now,
        }

    # --------------------------------------------------------
    # Identity Payload Builder (for IdentityEngine)
    # --------------------------------------------------------
    def _build_identity_payload(self, data, name=None):
        raw_name = (name or data.get("name") or "").strip()

        return {
            "name": raw_name,
            "behavior": data.get("behavior") or "simple",
            "attributes": data.get("attributes", []),
            "units": data.get("units", []),
            "net_weight": data.get("net_weight") or 0,
            "gross_weight": data.get("gross_weight") or 0,
            "volume": data.get("volume") or 0,
            "length": data.get("length") or 0,
            "width": data.get("width") or 0,
            "height": data.get("height") or 0,
            "is_composite": bool(data.get("is_composite", False)),
            "is_expirable": bool(data.get("is_expirable", False)),
            "is_batch_tracked": bool(data.get("is_batch_tracked", False)),
            "is_serial_tracked": bool(data.get("is_serial_tracked", False)),
            "has_weight": bool(data.get("has_weight", False)),
            "has_volume": bool(data.get("has_volume", False)),
            "base_price": float(data.get("base_price") or 0),
            "cost_price": float(data.get("cost_price") or 0),
        }

    # --------------------------------------------------------
    # Identity Payload Builder (from DB Item)
    # --------------------------------------------------------
    def _build_identity_payload_from_item(self, item):
        units = []
        for u in getattr(item, "units", []):
            units.append({
                "name": u.name,
                "factor": u.factor,
                "is_base": u.is_base,
            })

        attributes = []
        for a in getattr(item, "attributes", []):
            attributes.append({
                "key": a.key,
                "type": a.type,
                "value": a.value,
            })

        return {
            "name": item.name,
            "behavior": item.behavior,
            "attributes": attributes,
            "units": units,
            "net_weight": item.net_weight or 0,
            "gross_weight": item.gross_weight or 0,
            "volume": item.volume or 0,
            "length": item.length or 0,
            "width": item.width or 0,
            "height": item.height or 0,
            "is_composite": bool(item.is_composite),
            "is_expirable": bool(item.is_expirable),
            "is_batch_tracked": bool(item.is_batch_tracked),
            "is_serial_tracked": bool(item.is_serial_tracked),
            "has_weight": bool(item.has_weight),
            "has_volume": bool(item.has_volume),
            "base_price": float(item.base_price or 0),
            "cost_price": float(item.cost_price or 0),
        }

    # --------------------------------------------------------
    # Identity Duplicate Check
    # --------------------------------------------------------
    def _check_identity_duplicate(self, identity_hash, exclude_id=None):
        q = Item.query.filter(Item.identity_hash == identity_hash)
        if exclude_id:
            q = q.filter(Item.id != exclude_id)
        return q.first()

    # --------------------------------------------------------
    # Recalculate Identity + Master/Variant Logic
    # --------------------------------------------------------
    def recalc_identity(self, item_id, return_details=True):
        item = Item.query.get(item_id)
        if not item:
            return {"ok": False, "error": "Item not found"}

        payload = self._build_identity_payload_from_item(item)
        new_hash = identity_engine.generate_identity_signature(payload)

        duplicate = self._check_identity_duplicate(new_hash, exclude_id=item.id)

        if duplicate:
            return {
                "ok": False,
                "duplicate": True,
                "duplicate_id": duplicate.id,
                "duplicate_name": duplicate.name,
                "message": "يوجد صنف مطابق 100٪ بكل الخصائص"
            }

        item.identity_hash = new_hash

        same_name_item = Item.query.filter(
            Item.id != item.id,
            Item.normalized_name == item.normalized_name
        ).first()

        if same_name_item:
            master_code = same_name_item.master_code or same_name_item.id
            item.master_code = master_code
            item.variant_of = master_code
        else:
            item.master_code = item.id
            item.variant_of = None

        item.updated_at = datetime.utcnow()
        db.session.commit()

        if not return_details:
            return True

        return {
            "ok": True,
            "item_id": item.id,
            "identity_hash": new_hash,
            "master_code": item.master_code,
            "variant_of": item.variant_of,
            "duplicate": False,
        }

    # ============================================================
    # TURBO v2 — Single Insert
    # ============================================================
    def create_fast_v2(self, data):
        self._validate(data)
        now = datetime.utcnow()

        data = {**data, "tenant_id": self._get_tenant_id()}
        row = self._build_row(data, now)

        self._get_turbo().insert_one("items", row)

        item = (
            Item.query
            .filter_by(name=row["name"], created_at=row["created_at"])
            .order_by(Item.id.desc())
            .first()
        )
        return item

    # ============================================================
    # BULK v2 — Batch Insert
    # ============================================================
    def create_bulk_v2(self, items):
        if not items:
            return 0
        now = datetime.utcnow()
        tenant_id = self._get_tenant_id()
        rows = [self._build_row({**data, "tenant_id": tenant_id}, now) for data in items]
        return self._get_turbo().insert_many("items", rows)

    # ============================================================
    # SMART ENGINE v2
    # ============================================================
    def create_smart_v2(self, payload):
        raw_name = (payload.get("name") or "").strip()
        final_normalized = normalize_name(raw_name)

        existing = Item.query.filter(Item.normalized_name == final_normalized).first()
        if existing and not payload.get("_force"):
            return {
                "mode": "duplicate",
                "duplicate": True,
                "type": "exact",
                "message": "الصنف موجود مسبقًا (بعد التطبيع النهائي)",
                "existing_item": {
                    "id": existing.id,
                    "name": existing.name,
                },
            }

        if payload.get("_bulk"):
            return {
                "mode": "bulk_v2",
                "count": self.create_bulk_v2(payload.get("items", [])),
            }

        if payload.get("_turbo"):
            item = self.create_fast_v2(payload)
            return {"mode": "turbo_v2", "id": item.id if item else None}

        item_id = self.create(payload)
        return {"mode": "orm", "id": item_id}

    # ============================================================
    # ORM CREATE (Normalization + Intelligence + Identity)
    # ============================================================
    def _clean_dynamic_fields(self, existing, incoming):
        """دمج حقول قطاع الصنف فوق المخزّن بمفاتيح مسموحة فقط (تخزين نظيف)."""
        from core.dna.sector_fields import allowed_names_for, merge_dynamic_fields

        return merge_dynamic_fields(existing, incoming, allowed_names_for("item"))

    def create(self, data):
        self._validate(data)

        raw_name = (data.get("name") or "").strip()
        if not raw_name:
            raise ValueError("Item name is required")

        if not data.get("code"):
            data["code"] = self._generate_next_code()

        analysis = None
        if product_engine is not None:
            try:
                analysis = product_engine.analyze_item(raw_name)
            except Exception:
                analysis = None

        if analysis:
            if analysis.get("exact_match"):
                existing = analysis.get("existing_item") or {}
                return {
                    "duplicate": True,
                    "type": "exact",
                    "message": "يوجد صنف آخر بنفس الاسم بعد التطبيع",
                    "existing_item": {
                        "id": existing.get("id"),
                        "name": existing.get("name"),
                    },
                }

            similar = analysis.get("similar_matches") or []
            if similar:
                return {
                    "duplicate": True,
                    "type": "similar",
                    "message": "يوجد أصناف مشابهة للاسم المدخل",
                    "suggestions": similar,
                }

        cleaned_name = analysis.get("cleaned_name") if analysis else None
        if not cleaned_name:
            cleaned_name = smart_naming_engine.smart_name(raw_name)

        if cleaned_name and cleaned_name != raw_name:
            data["name"] = cleaned_name
            raw_name = cleaned_name

        duplicates = core_check_duplicate(raw_name)
        if duplicates:
            return {
                "duplicate": True,
                "type": "legacy",
                "suggestions": duplicates,
            }

        if data.get("_turbo"):
            return self.create_fast(data)

        final_normalized = normalize_name(raw_name)

        identity_payload = self._build_identity_payload(data, name=raw_name)
        identity_hash = identity_engine.generate_identity_signature(identity_payload)

        existing_identity = self._check_identity_duplicate(identity_hash)
        if existing_identity:
            return {
                "duplicate": True,
                "type": "identity",
                "message": "يوجد صنف مطابق 100٪ بكل الخصائص والسلوك",
                "existing_item": {
                    "id": existing_identity.id,
                    "name": existing_identity.name,
                },
            }

        item = Item(
            name=raw_name,
            normalized_name=final_normalized,
            code=data.get("code"),
            type=data.get("type") or "normal",
            behavior=data.get("behavior") or "simple",
            has_weight=data.get("has_weight", False),
            has_volume=data.get("has_volume", False),
            is_composite=data.get("is_composite", False),
            is_expirable=data.get("is_expirable", False),
            is_batch_tracked=data.get("is_batch_tracked", False),
            is_serial_tracked=data.get("is_serial_tracked", False),
            base_price=float(data.get("base_price") or 0),
            cost_price=float(data.get("cost_price") or 0),
            # العمر الافتراضي وتاريخ الانتهاء (المرحلة 4) — تحليل صارم يرفض القيم الخاطئة
            shelf_life_days=parse_shelf_life_days(data.get("shelf_life_days")),
            expiry_date=parse_expiry_date(data.get("expiry_date")),
            status="active",
            tenant_id=self._get_tenant_id(),
            # حقول قطاع الشركة التي تخص الصنف — تخزين نظيف (انظر core/dna/sector_fields.py)
            dynamic_fields=self._clean_dynamic_fields({}, data.get("dynamic_fields")),
        )

        item.identity_hash = identity_hash

        db.session.add(item)
        db.session.commit()

        existing_same_name = Item.query.filter(
            Item.id != item.id,
            Item.normalized_name == final_normalized
        ).first()

        if existing_same_name:
            master_code = existing_same_name.master_code or existing_same_name.id
            item.master_code = master_code
            item.variant_of = master_code
        else:
            item.master_code = item.id
            item.variant_of = None

        db.session.commit()

        self.recalc_identity(item.id, return_details=False)

        return item.id

    # ============================================================
    # TURBO v1 (Raw SQL) — Fast + Safe
    # ============================================================
    def create_fast(self, data):
        self._validate(data)

        if not data.get("code"):
            data["code"] = self._generate_next_code()

        raw_name = (data.get("name") or "").strip()
        normalized = normalize_name(raw_name)

        identity_payload = self._build_identity_payload(data, name=raw_name)
        identity_hash = identity_engine.generate_identity_signature(identity_payload)

        existing_identity = self._check_identity_duplicate(identity_hash)
        if existing_identity:
            return {
                "duplicate": True,
                "type": "identity",
                "message": "يوجد صنف مطابق 100٪ بكل الخصائص",
                "existing_item": {
                    "id": existing_identity.id,
                    "name": existing_identity.name,
                },
            }

        existing_name = Item.query.filter(
            Item.normalized_name == normalized
        ).first()

        if existing_name:
            return {
                "duplicate": True,
                "type": "name",
                "message": "يوجد صنف آخر بنفس الاسم بعد التطبيع",
                "existing_item": {
                    "id": existing_name.id,
                    "name": existing_name.name,
                },
            }

        tenant_id = self._get_tenant_id()

        row = self._build_row({**data, "tenant_id": tenant_id})
        params = {
            "name": row["name"],
            "normalized_name": normalized,
            "code": row["code"],
            "type": row["type"],
            "behavior": row["behavior"],
            "has_weight": row["has_weight"],
            "has_volume": row["has_volume"],
            "is_composite": row["is_composite"],
            "is_expirable": row["is_expirable"],
            "is_batch_tracked": row["is_batch_tracked"],
            "is_serial_tracked": row["is_serial_tracked"],
            "base_price": row["base_price"],
            "cost_price": row["cost_price"],
            "status": "active",
            "tenant_id": row["tenant_id"],
        }

        new_id = db.session.execute(
            insert(Item).values(**params).returning(Item.id)
        ).scalar_one()
        db.session.commit()

        self.recalc_identity(new_id, return_details=False)

        return new_id

    # ============================================================
    # BULK v1 (Raw SQL)
    # ============================================================
    def create_bulk_raw(self, items_list):
        if not items_list:
            return 0

        tenant_id = self._get_tenant_id()

        values = []
        params = {}

        for idx, data in enumerate(items_list):
            prefix = f"i{idx}"
            row = self._build_row({**data, "tenant_id": tenant_id})

            values.append(f"""
                (:{prefix}_name, :{prefix}_normalized_name, :{prefix}_code,
                 :{prefix}_type, :{prefix}_behavior,
                 :{prefix}_has_weight, :{prefix}_has_volume,
                 :{prefix}_is_composite, :{prefix}_is_expirable,
                 :{prefix}_is_batch_tracked, :{prefix}_is_serial_tracked,
                 :{prefix}_base_price, :{prefix}_cost_price,
                 :{prefix}_shelf_life_days, :{prefix}_expiry_date,
                 'active', :{prefix}_tenant_id)
            """)

            params[f"{prefix}_name"] = row["name"]
            params[f"{prefix}_normalized_name"] = row["normalized_name"]
            params[f"{prefix}_code"] = row["code"]
            params[f"{prefix}_type"] = row["type"]
            params[f"{prefix}_behavior"] = row["behavior"]
            params[f"{prefix}_has_weight"] = row["has_weight"]
            params[f"{prefix}_has_volume"] = row["has_volume"]
            params[f"{prefix}_is_composite"] = row["is_composite"]
            params[f"{prefix}_is_expirable"] = row["is_expirable"]
            params[f"{prefix}_is_batch_tracked"] = row["is_batch_tracked"]
            params[f"{prefix}_is_serial_tracked"] = row["is_serial_tracked"]
            params[f"{prefix}_base_price"] = row["base_price"]
            params[f"{prefix}_cost_price"] = row["cost_price"]
            params[f"{prefix}_shelf_life_days"] = row.get("shelf_life_days")
            params[f"{prefix}_expiry_date"] = row.get("expiry_date")
            params[f"{prefix}_tenant_id"] = row["tenant_id"]

        sql = text(f"""
            INSERT INTO items
            (name, normalized_name, code, type, behavior,
             has_weight, has_volume, is_composite, is_expirable,
             is_batch_tracked, is_serial_tracked,
             base_price, cost_price, shelf_life_days, expiry_date, status, tenant_id)
            VALUES {",".join(values)}
        """)

        db.session.execute(sql, params)
        db.session.commit()
        return len(items_list)

    # ============================================================
    # ARCHIVE / RESTORE / RECYCLE / PURGE
    # ============================================================
    def archive(self, item_id):
        item = Item.query.get_or_404(item_id)
        if item.status == "archived":
            return True
        item.status = "archived"
        item.updated_at = datetime.utcnow()
        db.session.commit()
        return True

    def restore(self, item_id):
        item = Item.query.get_or_404(item_id)
        if item.status == "active":
            return True
        item.status = "active"
        item.updated_at = datetime.utcnow()
        db.session.commit()
        return True

    def move_to_recycle(self, item_id):
        item = Item.query.get_or_404(item_id)
        item.status = "deleted"
        item.updated_at = datetime.utcnow()
        db.session.commit()
        return True

    def purge(self, item_id):
        item = Item.query.get_or_404(item_id)
        db.session.delete(item)
        db.session.commit()
        return True

    def archive_bulk(self, mode="show_all"):
        query = Item.query.filter(Item.status == "active")

        if mode == "no_price":
            query = query.filter((Item.base_price == 0) | (Item.base_price == None))

        items = query.all()
        for item in items:
            item.status = "archived"
            item.updated_at = datetime.utcnow()

        db.session.commit()
        return len(items)

    def purge_all(self):
        items = Item.query.filter(Item.status == "deleted").all()
        count = len(items)
        for item in items:
            db.session.delete(item)
        db.session.commit()
        return count

    # ============================================================
    # GET / UPDATE / DELETE
    # ============================================================
    def get(self, item_id):
        data = get_item_overview(item_id)
        if not data:
            return {"ok": False, "error": "Item not found"}
        return {"ok": True, "item": data}

    def update(self, item_id, data):
        item = Item.query.get_or_404(item_id)

        if "name" in data:
            new_name = (data.get("name") or "").strip()
            if not new_name:
                return {
                    "duplicate": True,
                    "message": "اسم الصنف لا يمكن أن يكون فارغًا",
                }

            normalized = normalize_name(new_name)
            analysis = None

            if product_engine is not None:
                try:
                    analysis = product_engine.analyze_item(new_name)
                except Exception:
                    analysis = None

            if analysis and analysis.get("exact_match"):
                existing = analysis.get("existing_item") or {}
                if existing.get("id") and existing.get("id") != item_id:
                    return {
                        "duplicate": True,
                        "type": "exact",
                        "message": "يوجد صنف آخر بنفس الاسم بعد التطبيع",
                        "existing_item": {
                            "id": existing.get("id"),
                            "name": existing.get("name"),
                        },
                    }

            cleaned_name = None
            if analysis:
                cleaned_name = analysis.get("cleaned_name")
            if not cleaned_name:
                cleaned_name = smart_naming_engine.smart_name(new_name)

            if cleaned_name and cleaned_name != new_name:
                new_name = cleaned_name
                normalized = normalize_name(cleaned_name)

            existing = Item.query.filter(
                Item.id != item_id,
                Item.normalized_name == normalized,
            ).first()

            if existing:
                return {
                    "duplicate": True,
                    "message": "يوجد صنف آخر بنفس الاسم",
                    "existing_item": {
                        "id": existing.id,
                        "name": existing.name,
                    },
                }

            item.name = new_name
            item.normalized_name = normalized

        if "dynamic_fields" in data:
            # الحقول الديناميكية لا تمرّ عبر الإسناد العام: تُدمج منظّفةً فقط
            item.dynamic_fields = self._clean_dynamic_fields(item.dynamic_fields, data.get("dynamic_fields"))

        # العمر الافتراضي وتاريخ الانتهاء (المرحلة 4): تحليل صارم قبل الإسناد العام
        if "shelf_life_days" in data:
            data = {**data, "shelf_life_days": parse_shelf_life_days(data.get("shelf_life_days"))}
        if "expiry_date" in data:
            data = {**data, "expiry_date": parse_expiry_date(data.get("expiry_date"))}

        for key, value in data.items():
            if key not in ("name", "dynamic_fields") and hasattr(item, key):
                setattr(item, key, value)

        identity_payload = self._build_identity_payload(
            data={**item.to_dict(), **data},
            name=item.name,
        )
        new_identity_hash = identity_engine.generate_identity_signature(identity_payload)

        existing_identity = self._check_identity_duplicate(new_identity_hash, exclude_id=item_id)
        if existing_identity:
            db.session.rollback()
            return {
                "duplicate": True,
                "type": "identity",
                "message": "يوجد صنف آخر مطابق 100٪ بكل الخصائص والسلوك",
                "existing_item": {
                    "id": existing_identity.id,
                    "name": existing_identity.name,
                },
            }

        item.identity_hash = new_identity_hash
        item.updated_at = datetime.utcnow()

        db.session.commit()

        self.recalc_identity(item_id, return_details=False)

        return True

    def delete(self, item_id):
        item = Item.query.get_or_404(item_id)
        db.session.delete(item)
        db.session.commit()
        return True

    # ============================================================
    # Background Hard Delete Queue
    # ============================================================
    def queue_for_deletion(self, item_ids):
        if not item_ids:
            return 0

        for item_id in item_ids:
            if item_id:
                db.session.add(PendingItemDeletion(item_id=int(item_id)))

        db.session.commit()
        return len(item_ids)

    def process_deletion_batch(self, limit=100):
        pending = (
            PendingItemDeletion.query
            .order_by(PendingItemDeletion.id.asc())
            .limit(limit)
            .all()
        )

        if not pending:
            return 0

        item_ids = [p.item_id for p in pending]

        Item.query.filter(Item.id.in_(item_ids)).delete(synchronize_session=False)

        for p in pending:
            db.session.delete(p)

        db.session.commit()
        return len(item_ids)
# ============================================================
    # FullView / Search / Reports
    # ============================================================
    def fullview(self, item_id):
        data = get_item_fullview(item_id)
        if not data:
            return {"ok": False, "error": "Item not found"}
        return {"ok": True, "item": data}

    def search(self, q, type_filter=None, behavior_filter=None, show_archived=False):
        """
        🔥 نسخة مبسّطة ومخصّصة للـ Item Picker
        ترجع: id + name + price فقط
        """
        if not q or not q.strip():
            return []

        raw = q.strip()
        normalized = normalize_name(raw)
        semantic = semantic_normalize_name(raw)

        query = (
            Item.query
            .filter(Item.status.in_(["active", "draft"]))
            .filter(
                or_(
                    Item.name.ilike(f"%{raw}%"),
                    Item.normalized_name.ilike(f"%{normalized}%"),
                    Item.normalized_name.ilike(f"%{semantic}%"),
                )
            )
            .order_by(Item.name.asc())
        )

        # Tenant filter
        try:
            tenant_id = current_user.tenant_id
            query = query.filter(Item.tenant_id == tenant_id)
        except Exception:
            pass

        items = query.all()

        # 🔥 أهم نقطة: إرجاع price
        return [
            {
                "id": i.id,
                "name": i.name or "",
                "price": float(i.base_price or 0),
            }
            for i in items
        ]

    # ============================================================
    # 🔥 الدالة الجديدة المطلوبة لحل مشكلة 400
    # ============================================================
    def search_all(self, q):
        """
        بحث شامل يستخدم نفس منطق search
        (مطلوب من /items/api/search_all)
        """
        return self.search(q)

    # ============================================================

    def list_all(self, page=1, page_size=100, show_archived=False):
        return _list_all_items(page=page, page_size=page_size)

    def autocomplete(self, q):
        return autocomplete_items(q)

    def normalized_search(self, q):
        return normalized_search_items(q)

    def normalize_text(self, text_):
        return normalize_name(text_ or "")

    def check_duplicate_item(self, name):
        return core_check_duplicate(name)

    def report(self, filters):
        return get_items_report(filters)
        
    # ============================================================
    # Helper
    # ============================================================
    def to_dict(self, i):
        return {
            "id": i.id,
            "name": i.name,
            "normalized_name": i.normalized_name,
            "code": i.code,
            "type": i.type,
            "behavior": i.behavior,
            "has_weight": i.has_weight,
            "has_volume": i.has_volume,
            "is_composite": i.is_composite,
            "is_expirable": i.is_expirable,
            "is_batch_tracked": i.is_batch_tracked,
            "is_serial_tracked": i.is_serial_tracked,
            "base_price": float(i.base_price or 0),
            "cost_price": float(i.cost_price or 0),
            "status": i.status,
            "created_at": i.created_at,
            "updated_at": i.updated_at,
            "identity_hash": getattr(i, "identity_hash", None),
            "master_code": getattr(i, "master_code", None),
            "variant_of": getattr(i, "variant_of", None),
            "tenant_id": getattr(i, "tenant_id", None),
            "dynamic_fields": getattr(i, "dynamic_fields", None) or {},
        }

    def to_list_item(self, i):
        return {
            "id": i.id,
            "name": i.name or i.code or "صنف بدون اسم",
            "code": i.code,
            "price": float(i.base_price or 0),
            "type": i.type,
            "behavior": i.behavior,
            "status": i.status,
        }

    def to_full_item(self, i):
        return self.to_dict(i)


# ============================================================
# KPI
# ============================================================
def get_items_kpi():
    total = db.session.query(func.count(Item.id)).scalar() or 0
    active = (
        db.session.query(func.count(Item.id))
        .filter(Item.status == "active")
        .scalar()
        or 0
    )
    archived = (
        db.session.query(func.count(Item.id))
        .filter(Item.status == "archived")
        .scalar()
        or 0
    )
    deleted = (
        db.session.query(func.count(Item.id))
        .filter(Item.status == "deleted")
        .scalar()
        or 0
    )

    return {
        "total": int(total),
        "active": int(active),
        "archived": int(archived),
        "deleted": int(deleted),
    }


items_service = ItemsService()


# ============================================================
# Module‑level Search Wrapper (for routes)
# ============================================================
def search_items(
    query=None,
    type_filter=None,
    behavior_filter=None,
    page=1,
    page_size=100,
):
    return _search_items(
        query=query,
        type_filter=type_filter,
        behavior_filter=behavior_filter,
        page=page,
        page_size=page_size,
    )