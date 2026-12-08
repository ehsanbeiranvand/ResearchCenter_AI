# راهنمای راه‌اندازی سرور ResearchCenter_AI روی سیستم دیگر

این راهنما بر اساس همان چیزی است که روی کامپیوتر فعلی آزمودیم (ویندوز، پایتون 3.10، Ollama، qwen2.5:3b، bge-m3، chromadb==1.5.9). هیچ‌کدام از دو گزینه روی سیستم دیگری آزموده نشده‌اند: بخش ویندوز از همان دستورهای آزموده‌شده‌ی این کامپیوتر ساخته شده، ولی بخش لینوکس کاملاً آزموده نیست و ممکن است جزئیاتی (نسخه‌ی بسته‌ها، مسیرها) نیاز به اصلاح داشته باشد. بعد از نصب، بررسی دودی پایان راهنما را اجرا کن.

## مشخصات پیشنهادی سرور
- RAM: حداقل 16 گیگابایت (روی کامپیوتر 7.8 گیگی فعلی هر دو مدل با زحمت جا می‌شوند)
- CPU: حداقل 4 هسته. سرعت جواب مستقیماً به CPU بستگی دارد؛ زمان واقعی را روی خود سرور اندازه بگیر
- دیسک: حداقل 15 گیگابایت خالی
- GPU لازم نیست
- پایتون 3.10 (اوبونتو 22.04 همین نسخه را دارد؛ نسخه‌های جدیدتر اوبونتو پایتون جدیدتر دارند و ممکن است نسخه‌ی بسته‌ها فرق کند)

## قدم ۱: آماده‌سازی بسته‌ی انتقال (روی کامپیوتر فعلی)

۱. پروژه را بدون venv، پشتیبان‌ها، بایگانی و لاگ‌ها (لاگ شامل سؤال‌های کاربران است) در یک پوشه‌ی موقت جمع کن و زیپ کن:

```powershell
robocopy $env:USERPROFILE\ResearchCenter_AI C:\Temp\rc_deploy /E /XD venv .venv __pycache__ vector_db_backup archive logs
Compress-Archive -Path C:\Temp\rc_deploy\* -DestinationPath C:\Temp\ResearchCenter_AI_deploy.zip
```

`vector_db` باید داخل زیپ باشد. پوشه‌های `documents` و `extracted_cache` فقط برای ساخت دوباره‌ی ایندکس لازم‌اند، ولی همراه ماندنشان ضرر ندارد.

۲. اگر سرور مقصد به Hugging Face دسترسی ندارد، کش مدل bge-m3 را هم ببر (حدود 2 تا 3 گیگابایت). `Compress-Archive` فایل‌های بزرگ‌تر از 2 گیگ را قبول نمی‌کند، پس از tar استفاده کن:

```powershell
tar -czf C:\Temp\bge-m3-cache.tar.gz -C "$env:USERPROFILE\.cache\huggingface\hub" models--BAAI--bge-m3
```

اگر سرور مقصد به Hugging Face دسترسی دارد، این مرحله لازم نیست؛ مدل خودش دانلود می‌شود.

۳. مدل Ollama را بعداً با `ollama pull` می‌گیریم. اگر سرور مقصد به رجیستری Ollama هم دسترسی ندارد، پوشه‌ی `$env:USERPROFILE\.ollama\models` را هم ببر (در قدم‌های بعد آمده).

## گزینه‌ی الف: سرور ویندوز دیگر

۱. نصب پایتون 3.10 (از python.org، تیک «Add python to PATH») و Ollama برای ویندوز.

۲. زیپ را باز کن، مثلاً در `C:\ResearchCenter_AI`، و:

```powershell
cd C:\ResearchCenter_AI
py -3.10 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

**خروجی مورد انتظار:** نصب بدون خطا تمام شود. اگر روی بسته‌ای خطا داد، همان خط را از `requirements.txt` بردار و دوباره بزن.

۳. مدل Ollama:

```powershell
ollama pull qwen2.5:3b
ollama list
```

**خروجی مورد انتظار:** `qwen2.5:3b` در فهرست باشد.

۴. اگر کش bge-m3 را همراه آورده‌ای، آن را باز کن و تنظیم آفلاین بگذار:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.cache\huggingface\hub" | Out-Null
tar -xzf C:\Temp\bge-m3-cache.tar.gz -C "$env:USERPROFILE\.cache\huggingface\hub"
setx HF_HUB_OFFLINE 1
```

(بعد از `setx` یک ترمینال تازه باز کن.)

۵. فایل `start_server.ps1`: مسیر داخل آن (`Set-Location`) را به مسیر جدید عوض کن. اگر RAM سرور 16 گیگ یا بیشتر است، خط `$env:WARMUP_EMBEDDING = "0"` را حذف کن تا مدل embedding هم از اول در حافظه بماند. بعد:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_server.ps1
```

۶. راه‌اندازی خودکار و نخوابیدن (بعد از ورود به ویندوز): همان دستورهای `powercfg` و `Register-ScheduledTask` که قبلاً برایت فرستادم، با مسیر جدید.

## گزینه‌ی ب: سرور لینوکس (اوبونتو 22.04)

۱. بسته‌ها:

```bash
sudo apt update
sudo apt install -y python3.10-venv python3-pip nginx unzip curl
```

۲. انتقال و باز کردن پروژه:

```bash
sudo mkdir -p /opt/ResearchCenter_AI
sudo chown $USER:$USER /opt/ResearchCenter_AI
unzip ResearchCenter_AI_deploy.zip -d /opt/ResearchCenter_AI
cd /opt/ResearchCenter_AI
```

۳. venv و بسته‌ها. چون `requirements.txt` روی ویندوز ساخته شده، خط `torch` را کنار می‌گذاریم تا نسخه‌ی CPU (سبک) نصب شود، و بسته‌ی مخصوص ویندوز را حذف می‌کنیم:

```bash
python3.10 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
grep -v -i -E '^(torch==|pywin32)' requirements.txt > req_linux.txt
./venv/bin/pip install -r req_linux.txt
```

اگر `pip` از بسته‌ی مخصوص ویندوز دیگری خطا داد، همان خط را از `req_linux.txt` بردار.

۴. نصب Ollama و مدل:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:3b
ollama list
```

**خروجی مورد انتظار:** `qwen2.5:3b` در فهرست باشد. اگر دانلود ممکن نیست، پوشه‌ی `models` را از ویندوز به `/usr/share/ollama/.ollama/models` کپی کن (مسیر را با دستور زیر ببین)، مالکیتش را به کاربر `ollama` بده و سرویس را ریستارت کن. این مسیر ممکن است در نسخه‌ی تو فرق کند:

```bash
sudo chown -R ollama:ollama /usr/share/ollama/.ollama/models
sudo systemctl restart ollama
ollama list
```

۵. مدل bge-m3: اگر به Hugging Face دسترسی داری، با اجرای این دستور یک بار دانلود می‌شود:

```bash
./venv/bin/python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"
```

اگر دسترسی نداری، کش را از قدم ۱ بیاور و باز کن:

```bash
mkdir -p ~/.cache/huggingface/hub
tar -xzf bge-m3-cache.tar.gz -C ~/.cache/huggingface/hub
```

و در فایل سرویس پایین `Environment=HF_HUB_OFFLINE=1` را نگه دار.

۶. سرویس systemd. فایل `/etc/systemd/system/researchcenter.service` را بساز (`YOUR_USER` را با نام کاربر عوض کن):

```ini
[Unit]
Description=ResearchCenter_AI
After=network.target ollama.service

[Service]
User=YOUR_USER
WorkingDirectory=/opt/ResearchCenter_AI
Environment=HF_HUB_OFFLINE=1
EnvironmentFile=-/etc/researchcenter.env
ExecStart=/opt/ResearchCenter_AI/venv/bin/python -m streamlit run frontend/app.py --server.fileWatcherType none --server.headless true --server.address 127.0.0.1 --server.port 8501
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

اگر کد دسترسی می‌خواهی (اختیاری)، آن را در فایل جدا بگذار تا داخل خود سرویس دیده نشود:

```bash
sudo sh -c 'echo "ACCESS_CODE=YOUR_LONG_CODE" > /etc/researchcenter.env'
sudo chmod 600 /etc/researchcenter.env
```

سرویس را فعال کن:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now researchcenter
sudo systemctl status researchcenter --no-pager
```

**خروجی مورد انتظار:** `active (running)`. چون `WARMUP_EMBEDDING` تنظیم نشده، هر دو مدل از اول بارگذاری می‌شوند و اولین بالا آمدن چند دقیقه طول می‌کشد. لاگ زنده:

```bash
journalctl -u researchcenter -f
```

۷. Nginx (برای ورود از بیرون). فایل `/etc/nginx/sites-available/researchcenter` را بساز (`example.ir` را با دامنه‌ی خودت عوض کن):

```nginx
server {
    listen 80;
    server_name example.ir;

    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 86400;
    }
}
```

هدرهای `Upgrade` و `Connection` لازم‌اند، چون Streamlit با WebSocket کار می‌کند. `proxy_read_timeout` بلند است چون سؤال اول ممکن است چند دقیقه طول بکشد.

```bash
sudo ln -s /etc/nginx/sites-available/researchcenter /etc/nginx/sites-enabled/researchcenter
sudo nginx -t
sudo systemctl reload nginx
```

**خروجی مورد انتظار:** `nginx -t` بگوید `syntax is ok`.

۸. HTTPS (نیاز دارد دامنه به IP سرور اشاره کند):

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d example.ir
```

۹. فایروال: فقط SSH و وب باز باشد (پورت 8501 از بیرون بسته بماند):

```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

## بررسی دودی (فقط همین، طبق تصمیم)

۱. سرویس بالا آمده باشد:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8501
```

**خروجی مورد انتظار:** `200`.

۲. صفحه را در مرورگر باز کن (با دامنه یا آدرس سرور) و یک سؤال بپرس؛ زمان بالا آمدن اولیه و زمان تا اولین کلمه‌ی جواب را یادداشت کن.

۳. لاگ را ببین و `total_seconds` را برای فایل پیشرفت ثبت کن:

```bash
tail -n 3 /opt/ResearchCenter_AI/logs/usage_log.jsonl
```

## مشکلات رایج
- **خطای خواندن `vector_db`:** نسخه‌ی `chromadb` با نسخه‌ی کامپیوتر فعلی فرق دارد. نسخه‌ی دقیق (`chromadb==1.5.9`) را نصب کن.
- **دانلود bge-m3 گیر می‌کند:** سرور Hugging Face را نمی‌بیند؛ از کش انتقالی و `HF_HUB_OFFLINE=1` استفاده کن.
- **پاسخ خیلی کند:** `ollama ps` را بزن؛ ستون `PROCESSOR` باید `100% CPU` و `UNTIL` باید `Forever` باشد. اگر RAM کم است، `free -h` را ببین.
- **صفحه باز می‌شود ولی جواب نمی‌آید:** در Nginx هدرهای WebSocket را بررسی کن، و `journalctl -u researchcenter -f` را برای خطا ببین.
- **تغییر در `app.py`:** چون `fileWatcherType none` است، بعد از هر تغییر `sudo systemctl restart researchcenter` بزن.
- **ایندکس دوباره‌سازی:** هشدار فایل پیشرفت (پاک شدن chunkهای جدول) را فراموش نکن.
