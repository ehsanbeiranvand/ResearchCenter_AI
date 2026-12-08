import os
import sys
import time
import traceback
import uuid
from pathlib import Path

import streamlit as st


# =====================================
# 1. Project Root
# =====================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# =====================================
# 2. Backend Connection
# =====================================

from backend.chat_engine import stream_response
from backend.llm_service import warmup_llm
from backend.retrieval import warmup_retrieval
from backend.serving import (
    RequestQueue,
    log_request,
    check_access_code,
    ACCESS_CODE_REQUIRED,
    MAX_QUESTION_CHARS,
)


# =====================================
# 3. Page Configuration
# =====================================

st.set_page_config(
    page_title="پژوهش‌سرای دانش‌آموزی رفیع",
    page_icon="🔬",
    layout="centered"
)


# =====================================
# 3b. Warm-up and Queue (once per server process)
# =====================================
# WARMUP_EMBEDDING=0 : لود اولیه‌ی bge-m3 را خاموش می‌کند (برای سیستم‌های کم‌RAM)
# پیش‌فرض روشن است (برای سرور)

WARMUP_EMBEDDING = os.environ.get("WARMUP_EMBEDDING", "1") == "1"


@st.cache_resource(show_spinner="در حال آماده‌سازی مدل‌ها...")
def warmup():
    retrieval_ok = warmup_retrieval() if WARMUP_EMBEDDING else None
    llm_ok = warmup_llm()
    return retrieval_ok, llm_ok


@st.cache_resource
def get_request_queue():
    return RequestQueue()


warmup()

request_queue = get_request_queue()


# =====================================
# 4. RTL Styling
# =====================================

st.markdown("""
<style>
html, body, [class*="css"] {
    direction: rtl;
    text-align: right;
}

.stApp {
    direction: rtl;
}

.stChatMessage {
    direction: rtl;
    text-align: right;
}

h1 {
    font-size: 1.7rem !important;
    line-height: 1.6 !important;
    text-align: center !important;
}

h3 {
    font-size: 1.15rem !important;
}
</style>
""", unsafe_allow_html=True)


# =====================================
# 5. Application Header
# =====================================

# ردیف آیکون‌ها: میکروسکوپ، بازوی رباتیک، تلسکوپ، ظرف‌های آزمایش شیمی
st.markdown(
    """
<div style="text-align: center; font-size: 1.9rem; letter-spacing: 0.3rem; line-height: 1.4; white-space: nowrap;">
🔬 🦾 🔭 ⚗️ 🧪
</div>
""",
    unsafe_allow_html=True
)

st.title("دستیار هوشمند پژوهش‌سرای دانش‌آموزی رفیع")

st.write("به دستیار هوشمند پژوهش‌سرای دانش‌آموزی رفیع خوش آمدید.")

st.divider()

st.subheader("گفت‌وگو با دستیار هوشمند")


# =====================================
# 5b. Access Code Gate
# =====================================
# اگر متغیر محیطی ACCESS_CODE تنظیم شده باشد، بدون کد درست چیزی بعد از
# این بخش نمایش داده یا اجرا نمی‌شود.

if ACCESS_CODE_REQUIRED and not st.session_state.get("authed", False):

    st.info("برای استفاده از دستیار، کد دسترسی را وارد کنید.")

    with st.form("login_form"):

        entered_code = st.text_input(
            "کد دسترسی",
            type="password"
        )

        submitted = st.form_submit_button("ورود")

    if submitted:

        if check_access_code(entered_code):

            st.session_state.authed = True
            st.rerun()

        else:

            # کد واردشده هرگز در لاگ ذخیره نمی‌شود
            log_request({"status": "login_failed"})

            time.sleep(2)

            st.error("کد دسترسی نادرست است.")

    st.stop()


# =====================================
# 6. Conversation Memory (per browser session)
# =====================================

if "messages" not in st.session_state:
    st.session_state.messages = []


# =====================================
# 7. Conversation Management
# (بدون نوار کناری: در گوشی با چیدمان راست‌به‌چپ به‌هم می‌ریخت)
# =====================================

if st.session_state.messages:

    if st.button("🗑️ پاک کردن گفت‌وگو"):
        st.session_state.messages = []
        st.rerun()


# =====================================
# 8. Display Conversation History
# =====================================

def show_sources(sources):
    if sources:
        with st.expander("📚 منابع پاسخ"):
            for source in sources:
                filename = source.get("source", "نامشخص")
                page = source.get("page", "نامشخص")
                st.write(f"📄 {filename} | صفحه {page}")


for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.write(message["content"])

        show_sources(message.get("sources", []))


# =====================================
# 9. Receive User Message
# =====================================

user_input = st.chat_input(
    "پیام خود را بنویسید...",
    max_chars=MAX_QUESTION_CHARS
)


# =====================================
# 10. Process User Message
# =====================================

if user_input and len(user_input) > MAX_QUESTION_CHARS:

    st.warning(
        f"سؤال خیلی طولانی است (بیشتر از {MAX_QUESTION_CHARS} حرف). "
        "لطفاً کوتاه‌تر بپرسید."
    )

elif user_input:

    st.session_state.messages.append({
        "role": "user",
        "content": user_input
    })

    with st.chat_message("user"):
        st.write(user_input)

    assistant_response = ""
    assistant_sources = []

    with st.chat_message("assistant"):

        ticket = uuid.uuid4().hex
        status = st.empty()

        joined = request_queue.join(ticket)

        # -------------------------------
        # صف پر است
        # -------------------------------
        if not joined:

            assistant_response = (
                "سامانه الان شلوغ است. "
                "چند دقیقه‌ی دیگر دوباره تلاش کنید."
            )

            status.warning(assistant_response)

            log_request({
                "question": user_input,
                "status": "queue_full",
            })

        # -------------------------------
        # وارد صف شد
        # -------------------------------
        else:

            t_start = time.time()
            wait_seconds = 0.0
            success = True

            try:

                # انتظار برای نوبت
                while True:

                    ahead = request_queue.position(ticket)

                    if ahead <= 0:
                        break

                    status.info(
                        f"⏳ در صف هستید. تعداد نفرات جلوی شما: {ahead}"
                    )

                    time.sleep(1)

                wait_seconds = time.time() - t_start
                status.empty()

                # پردازش سؤال
                try:

                    sources_holder = []

                    # تا رسیدن اولین تکه (بازیابی + لود مدل) اسپینر دیده می‌شود
                    def piece_generator():
                        with st.spinner("در حال جست‌وجو در اسناد..."):
                            stream = stream_response(user_input, sources_holder)
                            first = next(stream, None)
                        if first is not None:
                            yield first
                        for piece in stream:
                            yield piece

                    assistant_response = str(
                        st.write_stream(piece_generator())
                    )

                    assistant_sources = list(sources_holder)

                    success = "[خطا" not in assistant_response

                    print("\n========== BACKEND RESULT ==========", flush=True)
                    print({"response": assistant_response, "sources": assistant_sources}, flush=True)
                    print("====================================\n", flush=True)

                    show_sources(assistant_sources)

                except Exception as e:

                    print("\n========== BACKEND EXCEPTION ==========", flush=True)
                    print(f"Error: {repr(e)}", flush=True)
                    traceback.print_exc()
                    print("========================================\n", flush=True)

                    assistant_response = "خطایی در ارتباط با موتور پردازش رخ داد."
                    assistant_sources = []
                    success = False

                    st.error(assistant_response)

            finally:
                # حتی اگر کاربر صفحه را ببندد، نوبت آزاد می‌شود
                request_queue.leave(ticket)

            total_seconds = time.time() - t_start

            log_request({
                "question": user_input,
                "status": "ok" if success else "error",
                "wait_seconds": round(wait_seconds, 1),
                "total_seconds": round(total_seconds, 1),
                "sources": assistant_sources,
            })

    # Save Assistant Response
    st.session_state.messages.append({

        "role": "assistant",

        "content": assistant_response,

        "sources": assistant_sources

    })
