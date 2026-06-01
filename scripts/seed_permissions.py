import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from app import app
from extensions import db

from rbac.models.permissions import Permission
from rbac.utils.permission_map import PERMISSION_MAP, ARABIC_MAP


def seed_permissions():
    print("🔄 Syncing permissions (merged seeder + real sync)...")

    created = 0
    updated = 0

    for code, meta in PERMISSION_MAP.items():

        # الاسم الإنجليزي التلقائي
        generated_name = code.replace("_", " ").title()
        generated_description = f"Permission: {generated_name}"

        # الاسم العربي من ARABIC_MAP
        arabic_name = ARABIC_MAP.get(code)

        existing = Permission.query.filter_by(code=code).first()

        if existing:
            changed = False

            # تحديث الاسم والوصف
            if existing.name != generated_name:
                existing.name = generated_name
                changed = True

            if existing.description != generated_description:
                existing.description = generated_description
                changed = True

            # تحديث الاسم العربي
            if existing.arabic_name != arabic_name:
                existing.arabic_name = arabic_name
                changed = True

            # تحديث metadata من PERMISSION_MAP
            for field in ["intent", "impact", "sensitive", "monitored", "channel"]:
                new_val = getattr(meta, field, getattr(existing, field))
                if getattr(existing, field) != new_val:
                    setattr(existing, field, new_val)
                    changed = True

            # تحديث group
            new_group = getattr(meta, "group", code.split("_")[0])
            if existing.group != new_group:
                existing.group = new_group
                changed = True

            if changed:
                updated += 1

            continue

        # إنشاء صلاحية جديدة
        new_perm = Permission(
            code=code,
            name=generated_name,
            arabic_name=arabic_name,
            description=generated_description,
            intent=getattr(meta, "intent", None),
            impact=getattr(meta, "impact", "IMPACT_LOW"),
            sensitive=getattr(meta, "sensitive", False),
            monitored=getattr(meta, "monitored", False),
            channel=getattr(meta, "channel", "CHANNEL_SYSTEM"),
            group=getattr(meta, "group", code.split("_")[0]),
        )

        db.session.add(new_perm)
        created += 1

    if created > 0 or updated > 0:
        db.session.commit()

    print(f"✅ Created: {created} permissions")
    print(f"🔄 Updated: {updated} permissions")
    print("🔥 Permissions sync completed (full merge).")


if __name__ == "__main__":
    with app.app_context():
        seed_permissions()