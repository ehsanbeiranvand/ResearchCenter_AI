import hmac
import json
import os
import threading
from datetime import datetime
from pathlib import Path


# ==========================================
# Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "usage_log.jsonl"

# حداکثر طول سؤال (حرف)
MAX_QUESTION_CHARS = 500

# حداکثر تعداد افراد در صف (شامل کسی که الان جواب می‌گیرد)
MAX_QUEUE_SIZE = 5


# ==========================================
# Access Code
# ==========================================
# کد دسترسی فقط از متغیر محیطی ACCESS_CODE خوانده می‌شود، نه از فایل.
# اگر تنظیم نشده باشد، ورود آزاد است (برای اجرای محلی).

ACCESS_CODE = os.environ.get("ACCESS_CODE", "").strip()

ACCESS_CODE_REQUIRED = bool(ACCESS_CODE)


def check_access_code(entered):
    """True اگر کد درست باشد (یا اصلاً کدی تنظیم نشده باشد)."""

    if not ACCESS_CODE_REQUIRED:
        return True

    return hmac.compare_digest(
        (entered or "").strip().encode("utf-8"),
        ACCESS_CODE.encode("utf-8"),
    )


# ==========================================
# Request Queue (one question at a time)
# ==========================================

class RequestQueue:
    """
    صف ساده‌ی FIFO. نفر اول لیست همان کسی است که الان جواب می‌گیرد.
    """

    def __init__(self, max_size=MAX_QUEUE_SIZE):
        self._lock = threading.Lock()
        self._tickets = []
        self.max_size = max_size

    def join(self, ticket):
        """True یعنی وارد صف شد، False یعنی صف پر است."""
        with self._lock:
            if len(self._tickets) >= self.max_size:
                return False
            self._tickets.append(ticket)
            return True

    def position(self, ticket):
        """
        0 = نوبت شماست. N = N نفر جلوی شما هستند.
        -1 = نوبت در صف نیست.
        """
        with self._lock:
            try:
                return self._tickets.index(ticket)
            except ValueError:
                return -1

    def leave(self, ticket):
        with self._lock:
            if ticket in self._tickets:
                self._tickets.remove(ticket)

    def size(self):
        with self._lock:
            return len(self._tickets)


# ==========================================
# Usage Log (one JSON per line)
# ==========================================

_log_lock = threading.Lock()


def log_request(record):
    """یک خط JSON به فایل لاگ اضافه می‌کند. خطا هیچ‌وقت برنامه را متوقف نمی‌کند."""

    try:
        LOG_DIR.mkdir(exist_ok=True)

        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            **record,
        }

        with _log_lock:
            with open(LOG_FILE, "a", encoding="utf-8") as file:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    except Exception as error:
        print("Usage log failed:", repr(error), flush=True)
