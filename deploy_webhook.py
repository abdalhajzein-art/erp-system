# -*- coding: utf-8 -*-
"""
النشر التلقائي من GitHub (Webhook → git pull → reload)
=====================================================

عند كل push على الفرع الرئيسي يرسل GitHub طلباً موقّعاً إلى:
    POST /webhook/deploy        (توقيع X-Hub-Signature-256 بسر HMAC)

المسار يتحقق من التوقيع ثم يرد فوراً (202) وينفّذ في خلفية:
    1) git pull --ff-only
    2) pip install -r requirements.txt   (فقط لو تغيّر الملف)
    3) reload عبر PythonAnywhere API (+ touch ملف WSGI كاحتياط)

الأسرار خارج المستودع (المستودع عام!):
    ~/deploy_secret.txt   سطر واحد: سر الـ webhook المشترك مع GitHub
    ~/pa_token.txt        السطر الأول: PA API Token — السطر الثاني: النطاق

    أو عبر متغيرات البيئة:
    DEPLOY_WEBHOOK_SECRET / DEPLOY_PA_TOKEN / DEPLOY_PA_DOMAIN

نقطة المتابعة (عامة، بدون تسجيل دخول):
    GET /webhook/status   → الإصدار الجاري + الإصدار على القرص + آخر سطور السجل
"""

import fcntl
import glob
import hashlib
import hmac
import json
import os
import subprocess
import sys
import threading
from datetime import datetime

from flask import Blueprint, jsonify, request

bp = Blueprint("deploy_webhook", __name__, url_prefix="/webhook")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
LOG_PATH = os.path.join(INSTANCE_DIR, "deploy.log")
LOCK_PATH = os.path.join(INSTANCE_DIR, "deploy.lock")
RUNNING_COMMIT_PATH = os.path.join(INSTANCE_DIR, ".running_commit")
BRANCH = os.environ.get("DEPLOY_BRANCH", "main")
PA_BASE = "https://www.pythonanywhere.com"


# ============================================================
#   قراءة الأسرار (ملفات خارج المستودع أو متغيرات بيئة)
# ============================================================

def _first_line(path):
    """أول سطر غير فارغ من ملف، أو None."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    return line
    except OSError:
        pass
    return None


def _webhook_secret():
    return (os.environ.get("DEPLOY_WEBHOOK_SECRET")
            or _first_line(os.path.expanduser("~/deploy_secret.txt")))


def _pa_credentials():
    """(token, domain) للاتصال بـ API منصّة PythonAnywhere."""
    token = os.environ.get("DEPLOY_PA_TOKEN")
    domain = os.environ.get("DEPLOY_PA_DOMAIN")
    if not token:
        path = os.path.expanduser("~/pa_token.txt")
        token = _first_line(path)
        if token and not domain:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f if l.strip()]
                if len(lines) > 1:
                    domain = lines[1]
            except OSError:
                pass
    return token, domain


# ============================================================
#   أدوات مساعدة
# ============================================================

def _log(msg):
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {msg}\n")


def _run(cmd, timeout=300):
    """تشغيل أمر مع تسجيل مقتطف من مخرجاته. يعيد True عند النجاح."""
    try:
        p = subprocess.run(cmd, cwd=BASE_DIR, capture_output=True,
                           text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        _log(f"⏱️ انتهت المهلة: {' '.join(cmd)}")
        return False
    except Exception as e:
        _log(f"⚠ فشل تشغيل {cmd[0]}: {e}")
        return False

    out = (p.stdout + p.stderr).strip()
    if out:
        tail = "\n".join(out.splitlines()[-8:])
        _log(f"$ {' '.join(cmd)}\n{tail}")
    else:
        _log(f"$ {' '.join(cmd)} — بلا مخرجات")
    return p.returncode == 0


def _git_head():
    """هاش أحدث commit على القرص، أو None."""
    try:
        p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=BASE_DIR,
                           capture_output=True, text=True, timeout=30)
        return p.stdout.strip() or None
    except Exception:
        return None


def _file_hash(rel_path):
    try:
        with open(os.path.join(BASE_DIR, rel_path), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _record_running_commit():
    """يسجّل إصدار الكود الذي أُقلع منه هذا العامل — يُستدعى عند الاستيراد."""
    try:
        head = _git_head()
        if head:
            os.makedirs(INSTANCE_DIR, exist_ok=True)
            with open(RUNNING_COMMIT_PATH, "w", encoding="utf-8") as f:
                f.write(head)
    except Exception:
        pass


# ============================================================
#   خطوات النشر
# ============================================================

def _request_reload():
    """إعادة تحميل التطبيق: PA API أولاً (مضمون) ثم touch ملف WSGI (احتياط)."""
    token, domain = _pa_credentials()
    if token and domain:
        try:
            import requests as _requests
            # سجّل النية أولاً — إعادة التحميل قد تُنهي هذا الخيط قبل كتابة النتيجة
            _log("🔄 طلب reload من PA API…")
            r = _requests.post(
                f"{PA_BASE}/api/v0/user/{domain.split('.')[0]}/webapps/{domain}/reload/",
                headers={"Authorization": f"Token {token}"}, timeout=60)
            _log(f"🔄 PA reload API → {r.status_code} {r.text[:80]}")
            if r.status_code in (200, 201, 204):
                return
        except Exception as e:
            _log(f"⚠ فشل طلب reload: {e}")

    # احتياط: تعديل تاريخ ملف WSGI (بعض المنصات تلتقط التغيير وتعيد التحميل)
    touched = False
    for pattern in (os.environ.get("DEPLOY_WSGI_FILE") or "",):
        if pattern and os.path.exists(pattern):
            os.utime(pattern)
            touched = True
    if not touched and os.path.isdir("/var/www"):
        for wsgi in glob.glob("/var/www/*_wsgi.py"):
            try:
                os.utime(wsgi)
                touched = True
            except OSError:
                pass
    _log(("👆 touch WSGI — قد تلتقطه المنصة تلقائياً" if touched
          else "ℹ️ لا آلية reload متاحة — أعد التحميل يدوياً من لوحة المنصة"))


def _deploy_worker(new_commit):
    """خيط الخلفية: pull → (pip) → reload، مع قفل يمنع التزامن."""
    lock_fd = None
    try:
        os.makedirs(INSTANCE_DIR, exist_ok=True)
        lock_fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            _log("⏭️ يوجد نشر آخر قيد التنفيذ — تم تجاهل الطلب")
            os.close(lock_fd)
            lock_fd = None
            return
    except Exception as e:
        _log(f"⚠ تعذر فتح قفل النشر: {e} — متابعة بدونه")
        lock_fd = None

    try:
        _log(f"=== بدء النشر التلقائي: {new_commit} ===")
        req_before = _file_hash("requirements.txt")
        if not _run(["git", "pull", "--ff-only"], timeout=180):
            _log("❌ فشل git pull — أُلغي النشر (راجع مستودع الخادم يدوياً)")
            return
        req_after = _file_hash("requirements.txt")

        if req_before != req_after:
            _log("📦 تغيّر requirements.txt — تحديث الحزم…")
            _run([sys.executable, "-m", "pip", "install", "--quiet", "--no-cache-dir",
                  "-r", "requirements.txt"], timeout=900)
        else:
            _log("↷ requirements بلا تغيير — لا تثبيت حزم")

        head = _git_head()
        _log(f"✔ الكود على القرص الآن: {head[:12] if head else '؟'}")
        # سجّل الاكتمال قبل طلب reload — إعادة التحميل قد تُنهي الخيط
        _log("=== اكتمل النشر — إعادة تحميل التطبيق ===")
        _request_reload()
    finally:
        if lock_fd is not None:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            finally:
                os.close(lock_fd)


# ============================================================
#   المسارات
# ============================================================

def _parse_payload(raw, content_type):
    """GitHub قد يرسل JSON أو form-urlencoded (حسب إعداد الـ webhook)."""
    if "json" in (content_type or "").lower():
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}
    try:
        # get_data يخزّن الجسم — تحليل النموذج بعده يعمل عادي
        payload = request.form.get("payload")
        return json.loads(payload) if payload else {}
    except Exception:
        return {}


@bp.route("/deploy", methods=["POST"])
def deploy():
    secret = _webhook_secret()
    if not secret:
        return jsonify({"status": "error",
                        "reason": "webhook secret not configured"}), 503

    raw = request.get_data()
    signature = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return jsonify({"status": "error", "reason": "bad signature"}), 403

    event = request.headers.get("X-GitHub-Event", "")
    if event == "ping":
        return jsonify({"status": "pong"}), 200
    if event != "push":
        return jsonify({"status": "ignored", "event": event}), 200

    payload = _parse_payload(raw, request.content_type or "")
    ref = payload.get("ref", "")
    if ref != f"refs/heads/{BRANCH}":
        return jsonify({"status": "ignored", "ref": ref or "?"}), 200

    new_commit = (payload.get("after") or "")[:12]
    if not new_commit or set(new_commit) == {"0"}:
        return jsonify({"status": "ignored", "reason": "branch deleted"}), 200

    threading.Thread(target=_deploy_worker, args=(new_commit,),
                     daemon=True).start()
    return jsonify({"status": "accepted", "deploying": new_commit}), 202


@bp.route("/status")
def status():
    """ملخص نشر عام: إصدار الجاري/القرص + آخر سطور السجل."""
    def read(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read().strip() or None
        except OSError:
            return None

    disk = _git_head()
    running = read(RUNNING_COMMIT_PATH)
    last_deploy = None
    try:
        last_deploy = datetime.fromtimestamp(
            os.path.getmtime(LOG_PATH)).isoformat(timespec="seconds")
    except OSError:
        pass
    tail = (read(LOG_PATH) or "").splitlines()[-15:]

    return jsonify({
        "branch": BRANCH,
        "running_commit": running,
        "disk_commit": disk,
        "up_to_date": (running == disk) if (running and disk) else None,
        "last_deploy_at": last_deploy,
        "log_tail": tail,
    })


# سجّل إصدار هذا العامل عند الإقلاع (للمقارنة في /webhook/status)
_record_running_commit()
