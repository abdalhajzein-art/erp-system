import os
import sys
import shutil

def clean_import_cache():
    # حذف مجلدات __pycache__
    for root, dirs, files in os.walk("."):
        for d in dirs:
            if d == "__pycache__":
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)

    # حذف ملفات .pyc
    for root, dirs, files in os.walk("."):
        for f in files:
            if f.endswith(".pyc"):
                try:
                    os.remove(os.path.join(root, f))
                except Exception:
                    pass

    # حذف pdf_engine من sys.modules لإجبار Python على إعادة تحميله
    for key in list(sys.modules.keys()):
        if "utils.pdf_engine" in key:
            del sys.modules[key]

    print(">>> Import cache cleaned")