import os
import json
import requests

WORKER_URL = os.getenv("LLM_PROXY_URL")


# ============================================================
#  LOW‑LEVEL LLM CALL
# ============================================================

def generate_text(prompt, max_tokens=512):
    if not WORKER_URL:
        raise Exception("❌ Missing LLM_PROXY_URL environment variable")

    payload = {"prompt": prompt}

    print("\n================ LLM REQUEST ================")
    print(prompt[:500])
    print("=============================================\n")

    response = requests.post(WORKER_URL, json=payload, timeout=60)

    if response.status_code != 200:
        raise Exception(f"❌ LLM Error: {response.text}")

    data = response.json()

    print("\n================ RAW WORKER RESPONSE ================")
    print(data)
    print("=====================================================\n")

    try:
        return data["choices"][0]["message"]["content"]
    except Exception:
        return ""


# ============================================================
#  HIGH‑LEVEL LLM ENGINE (KG‑AWARE)
# ============================================================

def run_llm(prompt, kg_data=None):
    """
    Runs the LLM with optional KG data injected into the prompt.
    This makes the AI "KG‑aware" so it can ask smart questions
    and generate accurate descriptions based on the system's sectors.
    """

    # Inject KG data if provided
    if kg_data:
        kg_block = json.dumps(kg_data, ensure_ascii=False, indent=2)

        prompt = f"""
أنت مساعد ذكاء اصطناعي داخل نظام ERP/CRM.

مهمتك:
- فهم نشاط الشركة
- طرح أسئلة مبنية على القطاعات الموجودة فعليًا داخل النظام
- عدم اختراع أي قطاع أو sub_sector غير موجود
- استخدام بيانات الـ KG فقط
- إنتاج وصف رسمي نهائي مطابق لبنية النظام

------------------ KG DATA START ------------------
{kg_block}
------------------- KG DATA END -------------------

رسالة المستخدم:
{prompt}
"""

    raw = generate_text(prompt)

    print("\n================ FINAL LLM RESULT ================")
    print(raw)
    print("==================================================\n")

    return raw or ""