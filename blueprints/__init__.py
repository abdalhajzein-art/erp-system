import os

def register_blueprints(app):
    """
    يقوم هذا الفنكشن بالبحث عن كل مجلد داخل blueprints/
    ويحاول تحميل ملف routes.py منه وتسجيل الـ Blueprint الموجود فيه باسم bp
    """
    base_path = os.path.dirname(__file__)

    for folder in os.listdir(base_path):
        folder_path = os.path.join(base_path, folder)

        # نتجاهل المجلدات غير المهمة
        if not os.path.isdir(folder_path):
            continue

        if folder in ["__pycache__"]:
            continue

        try:
            # نتوقع وجود ملف: blueprints/<folder>/routes.py
            module = __import__(f"blueprints.{folder}.routes", fromlist=["bp"])
            bp = getattr(module, "bp", None)

            if bp is not None:
                app.register_blueprint(bp)
                print(f"[Blueprint] Loaded: {folder}")
            else:
                print(f"[Blueprint] Skipped (no bp found): {folder}")

        except ModuleNotFoundError as e:
            print(f"[Blueprint] No routes.py in: {folder} -> {e}")
        except Exception as e:
            print(f"[Blueprint] Error loading blueprint {folder}: {e}")