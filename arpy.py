import difflib
import json
import os
from pathlib import Path
import re
import readline
import shutil
import subprocess
import urllib.request
import sys
import time
import traceback

try:
    import arabic_reshaper
    from bidi.algorithm import get_display

    def ar_fix(text: str) -> str:
        lines = []
        for line in text.splitlines():
            if any("\u0600" <= ch <= "\u06ff" for ch in line):
                lines.append(get_display(arabic_reshaper.reshape(line)))
            else:
                lines.append(line)
        return "\n".join(lines)
except ImportError:
    def ar_fix(text: str) -> str:
        return text

RESET = "\033[0m"
C_NUM = "\033[96m"
C_SYM = "\033[91m"
C_KW = "\033[92m"
C_STR = "\033[93m"
C_ERR = "\033[91m"
C_INFO = "\033[1;93m"

KEYWORDS = {
    "والا اذا": "elif",
    "لاشيء": "None",
    "استورد": "import",
    "اطبع": "print",
    "ادخل": "input",
    "طالما": "while",
    "ارجع": "return",
    "استمر": "continue",
    "توقف": "break",
    "اخيرا": "finally",
    "حاول": "try",
    "دالة": "def",
    "والا": "else",
    "اذا": "if",
    "لكل": "for",
    "مدى": "range",
    "باسم": "as",
    "خطأ": "False",
    "صح": "True",
    "ليس": "not",
    "مرر": "pass",
    "الا": "except",
    "من": "from",
    "في": "in",
    "طول": "len",
    "عشري": "float",
    "عدد": "int",
    "نص": "str",
    "او": "or",
    "و": "and",
}

# (الاسم العربي، اسم الاستيراد، اسم التثبيت في pip أو None للمدمجة، الوصف)
FAMOUS_100 = [
    ("الملفات", "os", None, "التعامل مع الملفات والنظام"),
    ("النظام", "sys", None, "إعدادات ومخرجات بايثون"),
    ("الوقت", "time", None, "التوقيت والانتظار"),
    ("التاريخ", "datetime", None, "التاريخ والوقت"),
    ("الحساب", "math", None, "الدوال الرياضية"),
    ("العشوائي", "random", None, "الأرقام والاختيارات العشوائية"),
    ("الشبكة", "socket", None, "اتصالات الشبكة والمنافذ"),
    ("جيسون", "json", None, "قراءة وحفظ بيانات JSON"),
    ("المسارات", "pathlib", None, "إدارة مسارات الملفات بسهولة"),
    ("الاوامر", "subprocess", None, "تشغيل أوامر Termux"),
    ("النسخ", "shutil", None, "نسخ ونقل وحذف المجلدات"),
    ("التعابير", "re", None, "البحث المتقدم في النصوص"),
    ("الخيوط", "threading", None, "تشغيل مهام متوازية"),
    ("العمليات", "multiprocessing", None, "استغلال أنوية المعالج"),
    ("التشفير", "hashlib", None, "التجزئة MD5 و SHA256"),
    ("الاسرار", "secrets", None, "توليد رموز وكلمات سر آمنة"),
    ("القاعدة64", "base64", None, "تشفير وفك Base64"),
    ("الروابط", "urllib", None, "معالجة الروابط وطلبات الويب"),
    ("الجدول_csv", "csv", None, "قراءة وكتابة ملفات CSV"),
    ("سكيولايت", "sqlite3", None, "قواعد بيانات SQLite المحلية"),
    ("الضغط_zip", "zipfile", None, "ضغط وفك ملفات ZIP"),
    ("الضغط_tar", "tarfile", None, "ضغط وفك ملفات TAR"),
    ("السجل", "logging", None, "تسجيل أحداث البرنامج"),
    ("خيارات_الامر", "argparse", None, "قراءة خيارات سطر الأوامر"),
    ("المتزامن", "asyncio", None, "البرمجة غير المتزامنة"),
    ("الطلبات", "requests", "requests", "إرسال طلبات ويب HTTP"),
    ("الطلبات_السريعة", "httpx", "httpx", "طلبات HTTP حديثة وسريعة"),
    ("الشبكة_السريعة", "aiohttp", "aiohttp", "طلبات ويب غير متزامنة"),
    ("الشوربة", "bs4", "beautifulsoup4", "استخراج البيانات من صفحات HTML"),
    ("الكاشط", "scrapy", "scrapy", "زحف وسحب بيانات المواقع"),
    ("المتصفح", "selenium", "selenium", "أتمتة المتصفح"),
    ("بلايرايت", "playwright", "playwright", "أتمتة متصفح حديثة"),
    ("التلجرام", "telebot", "pyTelegramBotAPI", "بناء بوتات تلجرام"),
    ("تيليثون", "telethon", "telethon", "عميل وبوتات تلجرام المتقدمة"),
    ("ديسكورد", "discord", "discord.py", "بناء بوتات ديسكورد"),
    ("فلاسك", "flask", "flask", "إنشاء مواقع وواجهات API خفيفة"),
    ("فاست_ابي", "fastapi", "fastapi", "بناء واجهات API سريعة"),
    ("جانغو", "django", "django", "إطار عمل مواقع متكامل"),
    ("يوفكورن", "uvicorn", "uvicorn", "خادم تشغيل FastAPI"),
    ("جداول", "pandas", "pandas", "تحليل الجداول والبيانات"),
    ("مصفوفات", "numpy", "numpy", "الحسابات العلمية والمصفوفات"),
    ("رسوم", "matplotlib", "matplotlib", "رسم المخططات البيانية"),
    ("رسوم_متقدمة", "seaborn", "seaborn", "رسوم إحصائية احترافية"),
    ("علوم", "scipy", "scipy", "الحوسبة العلمية والهندسية"),
    ("تعلم_الالة", "sklearn", "scikit-learn", "الذكاء الاصطناعي الكلاسيكي"),
    ("تنسرفلو", "tensorflow", "tensorflow", "التعلم العميق TensorFlow"),
    ("بايتورش", "torch", "torch", "التعلم العميق PyTorch"),
    ("ترانسفورمرز", "transformers", "transformers", "نماذج اللغات والذكاء الاصطناعي"),
    ("جيميني", "google.genai", "google-genai", "الربط مع Gemini API"),
    ("اوبن_اي", "openai", "openai", "الربط مع OpenAI API"),
    ("الصور", "PIL", "pillow", "تعديل ومعالجة الصور"),
    ("الرؤية", "cv2", "opencv-python", "معالجة الفيديو والصور"),
    ("قراءة_الصور", "pytesseract", "pytesseract", "استخراج النص من الصور OCR"),
    ("يوتيوب", "yt_dlp", "yt-dlp", "تنزيل الفيديو والصوت"),
    ("الصوت", "pydub", "pydub", "قص وتعديل الملفات الصوتية"),
    ("النطق", "gTTS", "gTTS", "تحويل النص إلى صوت"),
    ("بي_دي_اف", "pypdf", "pypdf", "قراءة ودمج ملفات PDF"),
    ("انشاء_pdf", "reportlab", "reportlab", "إنشاء ملفات PDF"),
    ("وورد", "docx", "python-docx", "إنشاء وتعديل ملفات Word"),
    ("اكسل", "openpyxl", "openpyxl", "قراءة وتعديل ملفات Excel"),
    ("باوربوينت", "pptx", "python-pptx", "إنشاء عروض PowerPoint"),
    ("باركود", "qrcode", "qrcode", "إنشاء رموز QR"),
    ("الالوان", "colorama", "colorama", "تلوين نصوص الطرفية"),
    ("الجمال", "rich", "rich", "تنسيق وجداول جميلة في الطرفية"),
    ("التقدم", "tqdm", "tqdm", "شريط تقدم للعمليات"),
    ("ادوات_الطرفية", "click", "click", "بناء أوامر طرفية احترافية"),
    ("اسئلة_تفاعلية", "questionary", "questionary", "قوائم اختيار تفاعلية"),
    ("العربية", "arabic_reshaper", "arabic-reshaper", "توصيل الحروف العربية"),
    ("الاتجاه", "bidi", "python-bidi==0.4.2", "ترتيب النصوص العربية RTL"),
    ("الترجمة", "deep_translator", "deep-translator", "ترجمة النصوص بين اللغات"),
    ("كشف_اللغة", "langdetect", "langdetect", "معرفة لغة النص"),
    ("البيئة", "dotenv", "python-dotenv", "قراءة إعدادات ملف .env"),
    ("يامل", "yaml", "pyyaml", "قراءة وكتابة ملفات YAML"),
    ("تومل", "toml", "toml", "قراءة ملفات TOML"),
    ("اكس_ام_ال", "lxml", "lxml", "معالجة سريعة لـ XML و HTML"),
    ("تشفير_متقدم", "cryptography", "cryptography", "تشفير قوي AES و RSA"),
    ("اس_اس_اتش", "paramiko", "paramiko", "الاتصال بالخوادم عبر SSH"),
    ("سكابي", "scapy", "scapy", "تحليل وصناعة حزم الشبكة"),
    ("ماب_الشبكة", "nmap", "python-nmap", "فحص الشبكة عبر Nmap"),
    ("استعلام_dns", "dns", "dnspython", "فحص نطاقات DNS"),
    ("مراقبة_الجهاز", "psutil", "psutil", "مراقبة المعالج والرام والبطارية"),
    ("بيانات_وهمية", "faker", "faker", "توليد أسماء وبيانات تجريبية"),
    ("التحقق", "pydantic", "pydantic", "التحقق من صحة البيانات"),
    ("الجدولة", "schedule", "schedule", "تشغيل مهام مجدولة"),
    ("مراقب_الملفات", "watchdog", "watchdog", "مراقبة تغييرات المجلدات"),
    ("الاختبار", "pytest", "pytest", "اختبار الأكواد تلقائياً"),
    ("المنسق", "black", "black", "تنسيق كود بايثون"),
    ("الفاحص", "flake8", "flake8", "فحص جودة وأخطاء الكود"),
    ("ماي_اسكيو_ال", "pymysql", "pymysql", "الاتصال بقواعد MySQL"),
    ("بوستجرس", "psycopg2", "psycopg2-binary", "الاتصال بقواعد PostgreSQL"),
    ("مونجو", "pymongo", "pymongo", "الاتصال بقواعد MongoDB"),
    ("ريديس", "redis", "redis", "الاتصال بذاكرة Redis"),
    ("الكيمائي", "sqlalchemy", "sqlalchemy", "إدارة قواعد البيانات ORM"),
    ("العاب", "pygame", "pygame", "برمجة ألعاب ثنائية الأبعاد"),
    ("العاب_ثلاثية", "ursina", "ursina", "ألعاب ثلاثية الأبعاد"),
    ("واجهات", "customtkinter", "customtkinter", "واجهات رسومية حديثة"),
    ("بريد", "yagmail", "yagmail", "إرسال رسائل بريد إلكتروني"),
    ("جغرافيا", "geopy", "geopy", "حساب المسافات والإحداثيات"),
    ("مناطق_زمنية", "pytz", "pytz", "تحويل المناطق الزمنية"),
    ("تغليف", "PyInstaller", "pyinstaller", "تحويل السكربت لملف تنفيذي"),
]


EXTRA_100 = [
    ("مؤقت_احداث", "sched", None, "جدولة أحداث خفيفة"),
    ("مقارنة_نصوص", "difflib", None, "مقارنة النصوص واكتشاف الفروق"),
    ("عدادات", "collections", None, "قواميس وعدادات متقدمة"),
    ("تكرارات", "itertools", None, "أدوات التكرار والدمج"),
    ("دوال_متقدمة", "functools", None, "تحسين الدوال والتخزين المؤقت"),
    ("عشري_دقيق", "decimal", None, "حسابات مالية دقيقة بدون كسور خاطئة"),
    ("كسور", "fractions", None, "العمليات الرياضية بالكسور"),
    ("احصاء", "statistics", None, "المتوسط والانحراف المعياري"),
    ("ضغط_جيزيب", "gzip", None, "ضغط وفك ملفات gz"),
    ("ملفات_مؤقتة", "tempfile", None, "إنشاء ملفات ومجلدات مؤقتة"),
    ("بحث_ملفات", "glob", None, "البحث عن الملفات بالأنماط"),
    ("تقويم", "calendar", None, "عرض التقويم وحساب الأيام"),
    ("منصة", "platform", None, "معلومات النظام والمعالج"),
    ("بيئة_معزولة", "venv", None, "إنشاء بيئات بايثون معزولة"),
    ("نسخ_عميق", "copy", None, "نسخ الكائنات والقوائم بأمان"),
    ("طوابير", "queue", None, "طوابير البيانات للخيوط المتوازية"),
    ("استقبال_بريد", "imaplib", None, "قراءة البريد الإلكتروني IMAP"),
    ("ارسال_بريد", "smtplib", None, "إرسال البريد الإلكتروني SMTP"),
    ("خادم_محلي", "http.server", None, "تشغيل خادم ويب محلي سريع"),
    ("اشارات", "signal", None, "التحكم في إشارات إيقاف البرنامج"),
    ("تورنادو", "tornado", "tornado", "خادم ويب غير متزامن"),
    ("سانيك", "sanic", "sanic", "إطار ويب فائق السرعة"),
    ("ستارليت", "starlette", "starlette", "أساس FastAPI للويب"),
    ("ملفات_متزامنة", "aiofiles", "aiofiles", "قراءة الملفات غير المتزامنة"),
    ("ويب_سوكيت", "websockets", "websockets", "اتصالات WebSocket الفورية"),
    ("كلاود_سكرابر", "cloudscraper", "cloudscraper", "تجاوز حماية Cloudflare البسيطة"),
    ("ميكانيكال_سوب", "mechanicalsoup", "MechanicalSoup", "أتمتة نماذج المواقع"),
    ("فحص_الترافيك", "mitmproxy", "mitmproxy", "تحليل طلبات الشبكة"),
    ("سيليري", "celery", "celery", "طوابير المهام الخلفية"),
    ("مجدول_متقدم", "apscheduler", "APScheduler", "جدولة المهام المتقدمة"),
    ("بلوتلي", "plotly", "plotly", "رسوم بيانية تفاعلية"),
    ("بوكيه", "bokeh", "bokeh", "رسوم تفاعلية للويب"),
    ("ستريمليت", "streamlit", "streamlit", "إنشاء لوحات بيانات ويب بسرعة"),
    ("جراديو", "gradio", "gradio", "واجهات ويب لنماذج الذكاء الاصطناعي"),
    ("داسك", "dask", "dask", "معالجة البيانات الضخمة"),
    ("بولارز", "polars", "polars", "جداول بيانات فائقة السرعة"),
    ("ميديا_بايب", "mediapipe", "mediapipe", "تتبع اليد والوجه بالكاميرا"),
    ("تمييز_الوجه", "face_recognition", "face-recognition", "التعرف على الوجوه في الصور"),
    ("لانج_شين", "langchain", "langchain", "بناء تطبيقات الذكاء الاصطناعي"),
    ("لانج_جراف", "langgraph", "langgraph", "وكلاء ذكاء اصطناعي مترابطين"),
    ("سبايسي", "spacy", "spacy", "معالجة اللغات الطبيعية"),
    ("ادوات_اللغة", "nltk", "nltk", "تحليل النصوص واللغات"),
    ("ويسبر", "whisper", "openai-whisper", "تحويل الصوت إلى نص بالذكاء"),
    ("صوت_ايدج", "edge_tts", "edge-tts", "تحويل النص لصوت واقعي مجاناً"),
    ("ناطق_محلي", "pyttsx3", "pyttsx3", "نطق النصوص بدون إنترنت"),
    ("تعديل_فيديو", "moviepy", "moviepy", "قص ودمج وتعديل الفيديو"),
    ("صور_متحركة", "imageio", "imageio", "قراءة وكتابة الصور وGIF"),
    ("جداول_pdf", "pdfplumber", "pdfplumber", "استخراج الجداول من ملفات PDF"),
    ("قارئ_pdf_سريع", "fitz", "PyMuPDF", "قراءة وتحويل PDF بسرعة عالية"),
    ("ماركداون", "markdown", "markdown", "تحويل Markdown إلى HTML"),
    ("قوالب_جنجا", "jinja2", "Jinja2", "قوالب HTML والنصوص"),
    ("اكسل_سريع", "xlsxwriter", "XlsxWriter", "إنشاء ملفات Excel منسقة"),
    ("جداول_طرفية", "tabulate", "tabulate", "طباعة جداول مرتبة في الطرفية"),
    ("الوان_بسيطة", "termcolor", "termcolor", "تلوين بسيط لنصوص الطرفية"),
    ("شعارات_نصية", "pyfiglet", "pyfiglet", "كتابة شعارات ASCII كبيرة"),
    ("سجل_متطور", "loguru", "loguru", "تسجيل أخطاء وأحداث احترافي"),
    ("تايبر", "typer", "typer", "بناء أدوات سطر أوامر حديثة"),
    ("قوائم_انكوايرر", "InquirerPy", "InquirerPy", "قوائم اختيار تفاعلية"),
    ("اختبار_ضغط", "locust", "locust", "اختبار تحمل المواقع للضغط"),
    ("شهادات_امان", "certifi", "certifi", "شهادات SSL الموثوقة"),
    ("رموز_jwt", "jwt", "PyJWT", "إنشاء وفحص رموز JWT"),
    ("تشفير_كلمات", "bcrypt", "bcrypt", "تشفير كلمات المرور بأمان"),
    ("مخزن_كلمات", "passlib", "passlib", "إدارة وتشفير كلمات السر"),
    ("تحقق_ثنائي", "pyotp", "pyotp", "توليد رموز التحقق 2FA"),
    ("استخراج_نطاق", "tldextract", "tldextract", "فصل النطاق الأساسي للرابط"),
    ("معلومات_النطاق", "whois", "python-whois", "معرفة بيانات مالك النطاق"),
    ("عنوان_ماك", "getmac", "getmac", "معرفة عنوان MAC للشبكة"),
    ("منفذ_سيريال", "serial", "pyserial", "الاتصال بالأردوينو والمنافذ"),
    ("بلوتوث", "bleak", "bleak", "الاتصال بأجهزة بلوتوث BLE"),
    ("اشعارات", "plyer", "plyer", "إرسال إشعارات النظام"),
    ("كيفي", "kivy", "kivy", "بناء تطبيقات أندرويد ببايثون"),
    ("فليت", "flet", "flet", "بناء تطبيقات موبايل وويب جميلة"),
    ("تكنتر", "tkinter", None, "واجهات رسومية مدمجة"),
    ("السلحفاة", "turtle", None, "الرسم التعليمي بالسلاحف"),
    ("اركيد", "arcade", "arcade", "برمجة ألعاب ثنائية الأبعاد"),
    ("اوبن_جي_ال", "OpenGL", "PyOpenGL", "رسوم ثلاثية الأبعاد متقدمة"),
    ("تشغيل_صوت", "playsound", "playsound", "تشغيل ملف صوتي بسطر واحد"),
    ("كيبورد", "keyboard", "keyboard", "قراءة ومحاكاة ضغطات المفاتيح"),
    ("ماوس", "pyautogui", "pyautogui", "أتمتة الماوس ولوحة المفاتيح"),
    ("حافظة", "pyperclip", "pyperclip", "النسخ واللصق من الحافظة"),
    ("لقطة_شاشة", "mss", "mss", "التقاط صور الشاشة بسرعة"),
    ("ضغط_7z", "py7zr", "py7zr", "ضغط وفك ملفات 7z"),
    ("فك_رار", "rarfile", "rarfile", "فك ضغط ملفات RAR"),
    ("صور_ايفون", "pillow_heif", "pillow-heif", "فتح صور HEIC الخاصة بالآيفون"),
    ("بيانات_الصورة", "exifread", "ExifRead", "قراءة معلومات الكاميرا من الصور"),
    ("باركود_خطي", "barcode", "python-barcode", "إنشاء باركود المنتجات"),
    ("سحابة_كلمات", "wordcloud", "wordcloud", "رسم سحابة الكلمات الشائعة"),
    ("معادلات", "sympy", "sympy", "حل المعادلات الرياضية بالرموز"),
    ("هندسة_خرائط", "shapely", "shapely", "تحليل الأشكال الهندسية"),
    ("خرائط_تفاعلية", "folium", "folium", "رسم خرائط تفاعلية"),
    ("بيانات_جغرافية", "geopandas", "geopandas", "تحليل البيانات الجغرافية"),
    ("سكيولايت_متزامن", "aiosqlite", "aiosqlite", "قواعد SQLite غير متزامنة"),
    ("جيت", "git", "GitPython", "التعامل مع مستودعات Git"),
    ("جيت_هاب", "github", "PyGithub", "التحكم في GitHub عبر API"),
    ("دوكير", "docker", "docker", "إدارة حاويات Docker"),
    ("اختبار_ذكي", "hypothesis", "hypothesis", "توليد اختبارات ذكية للأكواد"),
    ("تغطية_الاختبار", "coverage", "coverage", "قياس نسبة اختبار الكود"),
    ("مدير_الحزم", "pip", None, "مدير تثبيت مكتبات بايثون"),
    ("تجهيز_حزم", "setuptools", "setuptools", "بناء وتجهيز حزم بايثون"),
    ("تحويل_سريع", "nuitka", "Nuitka", "تحويل بايثون لملف تنفيذي سريع"),
]
FAMOUS_100.extend(EXTRA_100)

LIBS = {ar: imp for ar, imp, _, _ in FAMOUS_100}
PIP_MAP = {ar: pip_pkg for ar, _, pip_pkg, _ in FAMOUS_100}

EXTRA_AR_KW = {
    "إذا": "if",
    "اذا": "if",
    "وإلا_إذا": "elif",
    "وإلا": "else",
    "والا": "else",
    "أدخل": "input",
    "أرجع": "return",
    "النصوص": "string",
    "اختر": "choice",
    "ادمج": "join",
    "أضف": "append",
    "قسّم": "split",
    "نظف_نص": "strip",
    "استبدل": "replace",
    "كبير": "upper",
    "صغير": "lower",
    "الحروف": "ascii_letters",
    "الأرقام": "digits",
    "الرئيسي": "__main__",
    "الاسم_الحالي": "__name__",
}
for _ar, _py in EXTRA_AR_KW.items():
    KEYWORDS.setdefault(_ar, _py)


FAMOUS_EXTRA_100 = [('غني', 'rich', 'rich', 'تنسيق الجداول والألوان بالطرفية'), ('شريط_التقدم', 'tqdm', 'tqdm', 'شريط تقدم احترافي للحلقات'), ('تلوين', 'colorama', 'colorama', 'ألوان النصوص في الطرفية'), ('أوامر_احترافية', 'click', 'click', 'بناء أدوات سطر الأوامر'), ('محرر_طرفية', 'prompt_toolkit', 'prompt_toolkit', 'واجهات إدخال تفاعلية بالطرفية'), ('يوتيوب_تحميل', 'yt_dlp', 'yt-dlp', 'تنزيل الفيديو والصوت من المواقع'), ('طلبات_سريعة', 'httpx', 'httpx', 'عميل HTTP متزامن وغير متزامن'), ('اتصال_غير_متزامن', 'aiohttp', 'aiohttp', 'طلبات ويب غير متزامنة عالية السرعة'), ('فاست_ايه_بي_اي', 'fastapi', 'fastapi', 'بناء واجهات برمجة سريعة'), ('فلاسك', 'flask', 'Flask', 'إطار عمل ويب خفيف'), ('جانغو', 'django', 'Django', 'إطار عمل ويب متكامل'), ('خادم_ويب', 'uvicorn', 'uvicorn', 'تشغيل خوادم ASGI السريعة'), ('مقابس_الويب', 'websockets', 'websockets', 'اتصال ثنائي الاتجاه WebSocket'), ('سيلينيوم', 'selenium', 'selenium', 'أتمتة المتصفح'), ('بلاي_رايت', 'playwright', 'playwright', 'أتمتة المتصفح الحديثة'), ('تخطي_حماية', 'cloudscraper', 'cloudscraper', 'تجاوز حماية Cloudflare في الطلبات'), ('وكيل_متصفح', 'fake_useragent', 'fake-useragent', 'توليد User-Agent عشوائي'), ('اكسل', 'openpyxl', 'openpyxl', 'قراءة وكتابة ملفات Excel'), ('بي_دي_اف', 'pypdf', 'pypdf', 'دمج وقراءة ملفات PDF'), ('مستخرج_بي_دي_اف', 'pdfplumber', 'pdfplumber', 'استخراج الجداول والنصوص من PDF'), ('وورد', 'docx', 'python-docx', 'إنشاء وتعديل ملفات Word'), ('باوربوينت', 'pptx', 'python-pptx', 'إنشاء عروض PowerPoint'), ('يامل', 'yaml', 'PyYAML', 'قراءة وكتابة ملفات YAML'), ('تومل', 'tomllib', None, 'قراءة ملفات TOML مدمجة'), ('اكس_ام_ال', 'xmltodict', 'xmltodict', 'تحويل XML إلى قاموس بايثون'), ('كاشف_الترميز', 'chardet', 'chardet', 'معرفة ترميز النصوص والملفات'), ('تحقق_البيانات', 'pydantic', 'pydantic', 'التحقق من صحة هياكل البيانات'), ('حزم_الشبكة', 'scapy', 'scapy', 'تحليل وتوليد حزم الشبكة'), ('اس_اس_اتش', 'paramiko', 'paramiko', 'الاتصال الآمن SSH وتنفيذ الأوامر'), ('دي_ان_اس', 'dnspython', 'dnspython', 'فحص سجلات DNS والنطاقات'), ('تشفير_قوي', 'cryptography', 'cryptography', 'تشفير البيانات والشهادات بأمان'), ('تشفير_متقدم', 'Crypto', 'pycryptodome', 'خوارزميات التشفير AES وRSA'), ('فحص_منافذ', 'nmap', 'python-nmap', 'تشغيل فحص الشبكات Nmap'), ('اوبن_ايه_اي', 'openai', 'openai', 'الاتصال بنماذج OpenAI'), ('جيميناي', 'google.genai', 'google-genai', 'الاتصال بنماذج Google Gemini'), ('محولات_ذكاء', 'transformers', 'transformers', 'نماذج الذكاء الاصطناعي من HuggingFace'), ('بايتورش', 'torch', 'torch', 'التعلم العميق والشبكات العصبية'), ('تعلم_الي', 'sklearn', 'scikit-learn', 'خوارزميات التعلم الآلي'), ('حساب_علمي', 'scipy', 'scipy', 'حسابات علمية وهندسية متقدمة'), ('رسم_بياني', 'matplotlib', 'matplotlib', 'رسم المخططات والبيانات'), ('رسوم_احصائية', 'seaborn', 'seaborn', 'رسوم بيانية إحصائية متقدمة'), ('رؤية_حاسوبية', 'cv2', 'opencv-python', 'معالجة الصور والفيديو'), ('قراءة_صور', 'pytesseract', 'pytesseract', 'استخراج النص من الصور OCR'), ('نطق_نص', 'gtts', 'gTTS', 'تحويل النص إلى صوت MP3'), ('فهم_صوت', 'speech_recognition', 'SpeechRecognition', 'تحويل الصوت إلى نص'), ('صوتيات', 'pydub', 'pydub', 'تعديل وقص الملفات الصوتية'), ('فيديو', 'moviepy', 'moviepy', 'تحرير ومونتاج الفيديو'), ('قواعد_ORM', 'sqlalchemy', 'SQLAlchemy', 'إدارة قواعد البيانات باحترافية'), ('مونغو', 'pymongo', 'pymongo', 'الاتصال بقواعد MongoDB'), ('ريديس', 'redis', 'redis', 'التخزين المؤقت السريع Redis'), ('بوستغريس', 'psycopg2', 'psycopg2-binary', 'الاتصال بقواعد PostgreSQL'), ('ماي_اس_كيو_ال', 'mysql.connector', 'mysql-connector-python', 'الاتصال بقواعد MySQL'), ('اختبارات', 'pytest', 'pytest', 'كتابة وتشغيل اختبارات الأكواد'), ('منسق_كود', 'black', 'black', 'تنسيق كود بايثون تلقائياً'), ('مدقق_سريع', 'ruff', 'ruff', 'فحص وتدقيق الكود بسرعة فائقة'), ('فحص_انواع', 'mypy', 'mypy', 'فحص توافق أنواع المتغيرات'), ('مراقب_ملفات', 'watchdog', 'watchdog', 'مراقبة تغييرات الملفات لحظياً'), ('مجدول', 'schedule', 'schedule', 'جدولة تشغيل المهام دورياً'), ('مجدول_متقدم', 'apscheduler', 'APScheduler', 'جدولة مهام مرنة ومتقدمة'), ('مراقبة_نظام', 'psutil', 'psutil', 'مراقبة المعالج والرام والعمليات'), ('متغيرات_بيئة', 'dotenv', 'python-dotenv', 'قراءة إعدادات .env بأمان'), ('تواريخ_سهلة', 'arrow', 'arrow', 'التعامل البسيط مع التواريخ'), ('بيانات_وهمية', 'faker', 'Faker', 'توليد أسماء وإيميلات وهمية للاختبار'), ('رمز_استجابة', 'qrcode', 'qrcode', 'توليد صور QR Code'), ('قارئ_باركود', 'pyzbar', 'pyzbar', 'قراءة الباركود وQR من الصور'), ('ايموجي', 'emoji', 'emoji', 'إضافة وتحويل الإيموجي في النصوص'), ('تنسيق_بشري', 'humanize', 'humanize', 'عرض الأرقام والأحجام بشكل مقروء'), ('اعادة_محاولة', 'tenacity', 'tenacity', 'إعادة محاولة المهام الفاشلة تلقائياً'), ('تخزين_مؤقت', 'cachetools', 'cachetools', 'تخزين نتائج الدوال في الذاكرة'), ('معالجة_متوازية', 'joblib', 'joblib', 'تسريع الحسابات وحفظ النماذج'), ('شبكات_رسوم', 'networkx', 'networkx', 'تحليل الشبكات والعلاقات البيانية'), ('مواقع_جغرافية', 'geopy', 'geopy', 'حساب المسافات والإحداثيات الجغرافية'), ('ارقام_هواتف', 'phonenumbers', 'phonenumbers', 'فحص وتنسيق أرقام الهواتف الدولية'), ('ترجمة_نصوص', 'deep_translator', 'deep-translator', 'ترجمة النصوص بين اللغات'), ('جداول_سريعة', 'polars', 'polars', 'معالجة الجداول الضخمة بسرعة فائقة'), ('دك_دي_بي', 'duckdb', 'duckdb', 'قاعدة بيانات تحليلية سريعة في الذاكرة'), ('ستريمليت', 'streamlit', 'streamlit', 'بناء تطبيقات ويب للبيانات بسرعة'), ('غراديو', 'gradio', 'gradio', 'إنشاء واجهات ويب لنماذج الذكاء'), ('نايس_جوي', 'nicegui', 'nicegui', 'واجهات ويب حديثة بلغة بايثون'), ('باي_جيم', 'pygame', 'pygame', 'تطوير الألعاب ثنائية الأبعاد'), ('تخمين_نص', 'rapidfuzz', 'rapidfuzz', 'البحث الضبابي ومقارنة تشابه النصوص'), ('تنظيف_اتش_تي_ام_ال', 'lxml', 'lxml', 'تحليل XML وHTML بسرعة عالية'), ('تحليل_روابط', 'urllib.parse', None, 'تقسيم وتعديل الروابط مدمجة'), ('مقارنة_نصوص', 'difflib', None, 'مقارنة الفروقات بين نصين مدمجة'), ('ضغط_ملفات', 'zipfile', None, 'إنشاء وفك ملفات ZIP مدمجة'), ('ضغط_جي_زيب', 'gzip', None, 'ضغط وفك gzip مدمجة'), ('تغليف_مؤقت', 'tempfile', None, 'إنشاء ملفات ومجلدات مؤقتة مدمجة'), ('انواع_بيانات', 'dataclasses', None, 'إنشاء كلاسات بيانات مختصرة مدمجة'), ('تعداد', 'enum', None, 'تعريف الثوابت المرقمة Enum مدمجة'), ('سجلات_النظام', 'logging', None, 'تسجيل أحداث وأخطاء البرنامج مدمجة'), ('تحليل_وسطاء', 'argparse', None, 'قراءة خيارات سطر الأوامر مدمجة'), ('نسخ_عميق', 'copy', None, 'نسخ الكائنات والقوائم بعمق مدمجة'), ('طباعة_منسقة', 'pprint', None, 'طباعة القواميس المعقدة بوضوح مدمجة'), ('احصاء_مدمج', 'statistics', None, 'المتوسط والوسيط والانحراف مدمجة'), ('كسور_دقيقة', 'decimal', None, 'حسابات مالية دقيقة بدون أخطاء عشرية مدمجة'), ('ادوات_تكرار', 'itertools', None, 'توليد التباديل والتوافيق والتكرار مدمجة'), ('ادوات_دوال', 'functools', None, 'تسريع الدوال وتمريرها مدمجة'), ('هياكل_بيانات', 'collections', None, 'عداد العناصر والقوائم السريعة مدمجة'), ('تفاعلات_النظام', 'platform', None, 'معرفة نوع المعالج والنظام مدمجة'), ('ملفات_كونفج', 'configparser', None, 'قراءة وكتابة ملفات INI مدمجة'), ('اختبار_مدمج', 'unittest', None, 'إطار الاختبارات المدمج في بايثون')]
_seen_imps = {x[1] for x in FAMOUS_100}
for _item in FAMOUS_EXTRA_100:
    if _item[1] not in _seen_imps:
        FAMOUS_100.append(_item)
        _seen_imps.add(_item[1])


FAMOUS_EXTRA_300 = [('جيسون_فائق', 'orjson', 'orjson', 'أسرع مكتبة لقراءة وكتابة JSON'), ('جيسون_سريع', 'ujson', 'ujson', 'تحليل JSON فائق السرعة بلغة C'), ('حزم_ثنائية', 'msgpack', 'msgpack', 'تشفير وتصغير البيانات مثل JSON'), ('ايوغرام', 'aiogram', 'aiogram', 'بناء بوتات تيليجرام غير متزامنة'), ('تيليثون', 'telethon', 'Telethon', 'التحكم في حساب وبوتات تيليجرام'), ('بايروغرام', 'pyrogram', 'Pyrogram', 'مكتبة تيليجرام سريعة وحديثة'), ('ديسكورد', 'discord', 'discord.py', 'تطوير بوتات ديسكورد'), ('تويبي', 'tweepy', 'tweepy', 'التعامل مع واجهة X / تويتر'), ('ريديت', 'praw', 'praw', 'التعامل مع واجهة Reddit'), ('خلاصات_ار_اس_اس', 'feedparser', 'feedparser', 'قراءة خلاصات الأخبار RSS'), ('استخراج_مقالات', 'trafilatura', 'trafilatura', 'استخراج النصوص النظيفة من الويب'), ('سليكتولاكس', 'selectolax', 'selectolax', 'تحليل HTML بسرعة عالية جداً'), ('بارسل', 'parsel', 'parsel', 'استخراج البيانات من HTML بسهولة'), ('باي_كويري', 'pyquery', 'pyquery', 'تحليل الصفحات بأسلوب jQuery'), ('يارا', 'yara', 'yara-python', 'فحص الملفات لاكتشاف البرمجيات الخبيثة'), ('محلل_تنفيذي', 'pefile', 'pefile', 'تحليل ملفات EXE وPE'), ('كابستون', 'capstone', 'capstone', 'تفكيك الأكواد البرمجية Disassembler'), ('أدوات_اختراق_أخلاقي', 'pwntools', 'pwntools', 'أدوات اختبارات الاختراق وCTF'), ('فريدا', 'frida', 'frida', 'فحص وتحليل التطبيقات أثناء التشغيل'), ('تقدم_حي', 'alive_progress', 'alive-progress', 'أشرطة تحميل متحركة جميلة'), ('سبينر', 'yaspin', 'yaspin', 'مؤشرات انتظار متحركة بالطرفية'), ('جداول_جميلة', 'prettytable', 'prettytable', 'عرض البيانات في جداول ASCII'), ('واجهات_نصية', 'textual', 'textual', 'بناء تطبيقات طرفية متقدمة TUI'), ('طرفية_مباركة', 'blessed', 'blessed', 'التحكم بألوان وموضع النص بالطرفية'), ('فاير', 'fire', 'fire', 'تحويل أي دالة إلى أداة سطر أوامر'), ('دوكوبت', 'docopt', 'docopt', 'بناء واجهة أوامر من نص المساعدة'), ('اوميغا_كونف', 'omegaconf', 'omegaconf', 'إدارة ملفات الإعدادات YAML'), ('لوقورو', 'loguru', 'loguru', 'تسجيل الأخطاء والسجلات بسطر واحد'), ('ستركت_لوق', 'structlog', 'structlog', 'تسجيل سجلات منظمة JSON'), ('سنتري', 'sentry_sdk', 'sentry-sdk', 'مراقبة وتتبع الأخطاء تلقائياً'), ('بروميثيوس', 'prometheus_client', 'prometheus-client', 'تصدير مؤشرات الأداء والمراقبة'), ('تجميد_الوقت', 'freezegun', 'freezegun', 'تجميد التاريخ أثناء اختبار الكود'), ('محاكاة_طلبات', 'responses', 'responses', 'محاكاة استجابات requests للاختبار'), ('ترتيب_استيراد', 'isort', 'isort', 'ترتيب أسطر import تلقائياً'), ('فحص_اسلوب', 'flake8', 'flake8', 'فحص جودة وتنسيق كود بايثون'), ('محلل_كود', 'pylint', 'pylint', 'فحص شامل لأخطاء ومعايير الكود'), ('بانديت_أمان', 'bandit', 'bandit', 'فحص ثغرات الأمان في كود بايثون'), ('بويتري', 'poetry', 'poetry', 'إدارة الحزم والمشاريع الحديثة'), ('مدير_يو_في', 'uv', 'uv', 'أسرع مثبت مكتبات وبيئات بايثون'), ('تجميد_تطبيق', 'PyInstaller', 'pyinstaller', 'تحويل السكربت إلى ملف تنفيذي'), ('سيليري', 'celery', 'celery', 'تشغيل المهام الموزعة في الخلفية'), ('بيكا_طوابير', 'pika', 'pika', 'الاتصال بخادم RabbitMQ'), ('بروتوباف', 'google.protobuf', 'protobuf', 'تشفير بيانات Protocol Buffers'), ('بايتات_مهيكلة', 'struct', None, 'تحويل الأرقام إلى بايتات ثنائية مدمجة'), ('ذاكرة_ملفات', 'mmap', None, 'قراءة الملفات الضخمة في الذاكرة مدمجة'), ('طابور_اولوية', 'heapq', None, 'خوارزميات كومة الأولوية مدمجة'), ('بحث_ثنائي', 'bisect', None, 'البحث السريع في القوائم المرتبة مدمجة'), ('مراجع_ضعيفة', 'weakref', None, 'إدارة المراجع دون استهلاك الذاكرة مدمجة'), ('ترميزات', 'codecs', None, 'تحويل ترميز النصوص والملفات مدمجة'), ('يونيكود', 'unicodedata', None, 'معلومات وخصائص حروف Unicode مدمجة'), ('تقويم', 'calendar', None, 'عرض وحساب أيام الشهور مدمجة'), ('كسور', 'fractions', None, 'الحساب بالكسور البسيطة بدقة مدمجة'), ('رياضيات_معقدة', 'cmath', None, 'الحسابات للأعداد المركبة مدمجة'), ('توقيع_اتش_ماك', 'hmac', None, 'التحقق من الرسائل بتوقيع HMAC مدمجة'), ('ضغط_زدليب', 'zlib', None, 'ضغط وفك البيانات السريع مدمجة'), ('ضغط_بي_زد', 'bz2', None, 'ضغط الملفات بنسبة عالية bzip2 مدمجة'), ('ضغط_ال_زد', 'lzma', None, 'ضغط XZ عالي الكفاءة مدمجة'), ('أرشيف_تار', 'tarfile', None, 'إنشاء وفك أرشيفات .tar.gz مدمجة'), ('تحليل_اوامر', 'shlex', None, 'تقسيم أوامر الطرفية بأمان مدمجة'), ('بحث_ملفات', 'glob', None, 'البحث عن الملفات بالأنماط *.py مدمجة'), ('مطابقة_اسماء', 'fnmatch', None, 'مطابقة أسماء الملفات بالنجوم مدمجة'), ('خصائص_ملف', 'stat', None, 'قراءة صلاحيات وحالة الملفات مدمجة'), ('ادخال_سري', 'getpass', None, 'إدخال كلمة المرور بدون إظهارها مدمجة'), ('تشغيل_غير_متزامن', 'asyncio', None, 'البرمجة غير المتزامنة async/await مدمجة'), ('مجمعات_المهام', 'concurrent.futures', None, 'تشغيل مهام متوازية بسهولة مدمجة'), ('طوابير_خيوط', 'queue', None, 'طوابير آمنة بين الخيوط مدمجة'), ('مجدول_مدمج', 'sched', None, 'جدولة تنفيذ الدوال زمنياً مدمجة'), ('سياق_امن', 'contextlib', None, 'أدوات إدارة السياق with مدمجة'), ('اصناف_مجردة', 'abc', None, 'تعريف الكلاسات المجردة مدمجة'), ('تلميحات_الانواع', 'typing', None, 'تحديد أنواع المتغيرات والدوال مدمجة'), ('فحص_كائنات', 'inspect', None, 'فحص الدوال والمعاملات والكود مدمجة'), ('تفكيك_بايثون', 'dis', None, 'عرض تعليمات بايت كود بايثون مدمجة'), ('حفظ_كائنات', 'pickle', None, 'حفظ واسترجاع كائنات بايثون مدمجة'), ('رف_بيانات', 'shelve', None, 'تخزين دائم للكائنات كقاموس مدمجة'), ('اكس_ام_ال_مدمج', 'xml.etree.ElementTree', None, 'قراءة وبناء XML مدمجة'), ('محلل_ويب_مدمج', 'html.parser', None, 'تحليل صفحات HTML مدمجة'), ('بريد_مدمج', 'smtplib', None, 'إرسال رسائل البريد الإلكتروني مدمجة'), ('استقبال_بريد', 'imaplib', None, 'قراءة رسائل البريد الإلكتروني مدمجة'), ('بروتوكول_اف_تي_بي', 'ftplib', None, 'رفع وتنزيل الملفات عبر FTP مدمجة'), ('خادم_مدمج', 'http.server', None, 'تشغيل خادم ويب محلي مدمجة'), ('عناوين_اي_بي', 'ipaddress', None, 'حساب وفحص عناوين IP والشبكات مدمجة'), ('اتصال_امن', 'ssl', None, 'تشفير اتصالات الشبكة TLS/SSL مدمجة'), ('تضمين_سي', 'ctypes', None, 'استدعاء مكتبات C والنظام مدمجة'), ('تحليل_سرعة', 'cProfile', None, 'قياس زمن كل دالة في الكود مدمجة'), ('قياس_دقيق', 'timeit', None, 'قياس سرعة تنفيذ الأسطر الصغيرة مدمجة'), ('منقح_اخطاء', 'pdb', None, 'تتبع الكود خطوة بخطوة مدمجة'), ('بيئة_معزولة', 'venv', None, 'إنشاء بيئات بايثون مستقلة مدمجة'), ('جامع_القمامة', 'gc', None, 'التحكم في تحرير الذاكرة مدمجة'), ('عند_الخروج', 'atexit', None, 'تنفيذ دالة تلقائياً عند إغلاق البرنامج مدمجة'), ('التفاف_نص', 'textwrap', None, 'تنسيق وتقسيم الفقرات الطويلة مدمجة')]
_seen300 = {x[1] for x in FAMOUS_100}
for _it in FAMOUS_EXTRA_300:
    if len(FAMOUS_100) >= 300:
        break
    if _it[1] not in _seen300:
        FAMOUS_100.append(_it)
        _seen300.add(_it[1])


for _k, _v in {
    "بينما": "while",
    "حاول": "try",
    "عدا": "except",
    "أخيراً": "finally",
    "أوقف": "break",
    "استمر": "continue",
    "رقم": "int",
}.items():
    KEYWORDS.setdefault(_k, _v)

ALL_MAP = {**KEYWORDS, **LIBS}
SORTED_KEYS = sorted(ALL_MAP.keys(), key=len, reverse=True)
PATTERN = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, SORTED_KEYS)) + r")(?!\w)")
STR_PATTERN = re.compile(r'(["\'])(?:\\.|(?!\1).)*\1')
CHAR_NORM = str.maketrans({
    "\ufd3e": "(",
    "\ufd3f": ")",
    "،": ",",
    "؛": ";",
    **{chr(0x0660 + i): str(i) for i in range(10)},
})

PY_KWS = set(KEYWORDS.values())
TOKEN_RE = re.compile(
    r"""("[^"\\]*(?:\\.[^"\\]*)*"|'[^'\\]*(?:\\.[^'\\]*)*')"""
    r'|(\b\d+(?:\.\d+)?\b)'
    r'|([()+\-_=*/<>:.,\[\]{}%])'
    r'|(\b[A-Za-z_]\w*\b)'
)


def colorize_code(code: str) -> str:
    def repl(m):
        if m.group(1):
            return f"{C_STR}{m.group(1)}{RESET}"
        if m.group(2):
            return f"{C_NUM}{m.group(2)}{RESET}"
        if m.group(3):
            return f"{C_SYM}{m.group(3)}{RESET}"
        word = m.group(4)
        if word in PY_KWS:
            return f"{C_KW}{word}{RESET}"
        return word

    return TOKEN_RE.sub(repl, code)


def translate_line(line: str) -> str:
    strings = []

    def hide_str(m):
        strings.append(m.group(0))
        return f"__STR_{len(strings) - 1}__"

    temp = STR_PATTERN.sub(hide_str, line)
    if "#" in temp:
        code_part, comment_part = temp.split("#", 1)
        comment_part = "#" + comment_part
    else:
        code_part, comment_part = temp, ""

    code_part = code_part.translate(CHAR_NORM)
    code_part = PATTERN.sub(lambda m: ALL_MAP[m.group(1)], code_part)
    temp = code_part + comment_part

    for i, s in enumerate(strings):
        temp = temp.replace(f"__STR_{i}__", s, 1)
    return temp


def transpile(ar_code: str) -> str:
    lines = ar_code.splitlines()
    use_end_blocks = any(l.strip() == "نهاية" for l in lines)
    out = []
    indent = 0

    for raw in lines:
        s = raw.strip()
        if not s:
            out.append("")
            continue
        if s == "نهاية":
            indent = max(0, indent - 1)
            continue
        if use_end_blocks:
            tr_s = translate_line(s)
            if tr_s.startswith(("elif ", "else:", "except", "finally:")):
                indent = max(0, indent - 1)
            py_line = ("    " * indent) + tr_s
            out.append(py_line)
            if s.endswith(":"):
                indent += 1
        else:
            leading = raw[: len(raw) - len(raw.lstrip())]
            out.append(leading + translate_line(s))

    return "\n".join(out)


def explain_error(err: Exception) -> str:
    msg = str(err)
    if isinstance(err, ModuleNotFoundError):
        mod = getattr(err, "name", "") or msg
        return f"[خطأ مكتبة] المكتبة '{mod}' غير مثبتة. اكتب: ثبت {mod}"
    if isinstance(err, IndentationError):
        return f"[خطأ تنسيق] مشكلة في المسافات البادئة عند السطر {err.lineno}: تأكد من كتابة 'نهاية' أو ضبط المسافات."
    if isinstance(err, SyntaxError):
        return f"[خطأ كتابة] خطأ نحوي في السطر {err.lineno}: تأكد من الأقواس أو النقطتين ':' ({err.msg})."
    if isinstance(err, NameError):
        return f"[خطأ اسم] اسم غير معرّف ({msg}). تأكد من كتابة الاسم أو استيراد المكتبة."
    if isinstance(err, ZeroDivisionError):
        return "[خطأ حسابي] لا يمكن القسمة على صفر."
    if isinstance(err, TypeError):
        return f"[خطأ نوع] عدم توافق بين أنواع البيانات ({msg})."
    if isinstance(err, ValueError):
        return f"[خطأ قيمة] قيمة غير صالحة ({msg})."
    return f"[خطأ أثناء التشغيل] {type(err).__name__}: {msg}"


def run_arabic(ar_code: str, show_only: bool = False):
    py_code = transpile(ar_code)
    if show_only:
        print(f"\n{C_INFO}{ar_fix('--- الكود المترجم إلى بايثون ---')}{RESET}")
        print(colorize_code(py_code))
        print(f"{C_INFO}--------------------------------{RESET}")
        return
    try:
        compiled = compile(py_code, "<سكربت_عربي>", "exec")
    except Exception as e:
        msg_e = explain_error(e); log_arpy_error(msg_e); print(f"{C_ERR}{ar_fix(msg_e)}{RESET}")
        return
    try:
        def _ar_print(*args, **kwargs):
            print(*(ar_fix(str(a)) if isinstance(a, str) else a for a in args), **kwargs)
        def _ar_input(prompt=""):
            return input(ar_fix(str(prompt)) if prompt else "")
        exec(compiled, {"__name__": "__main__", "print": _ar_print, "input": _ar_input})
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)
        line_no = tb[-1].lineno if tb else "?"
        msg_e = f'في السطر {line_no}: {explain_error(e)}'; log_arpy_error(msg_e); print(f"{C_ERR}{ar_fix(msg_e)}{RESET}")


def norm_ar(s: str) -> str:
    return s.lower().replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")


def show_catalog(query: str = ""):
    q = query.strip().lower()
    show_all = q == "الكل"
    if show_all:
        q = ""
    if q.isdigit():
        idx = int(q)
        if 1 <= idx <= len(FAMOUS_100):
            ar, imp, pip_pkg, desc = FAMOUS_100[idx - 1]
            tag = "مدمجة" if pip_pkg is None else f"ثبت {ar}"
            print(f"\n{C_NUM}{idx:03d}{RESET}. {C_KW}{ar_fix(ar)}{RESET} ({imp}) - {ar_fix(desc)} [{C_STR}{ar_fix(tag)}{RESET}]")
            ex1, ex2 = get_lib_example(imp, ar)
            print(f"  {C_INFO}{ar_fix('مثال سريع:')}{RESET} {C_KW}{ar_fix(ex1)}{RESET}  |  {C_STR}{ar_fix(ex2)}{RESET}\n")
            if pip_pkg is not None:
                ans = input(ar_fix(f"تثبيت {ar} الآن؟ (نعم/لا): ")).strip()
                if ans in ("نعم", "y", "yes", "ن"):
                    install_pkg(ar)
            return
    nq = norm_ar(q)
    print(f"\n{C_INFO}{ar_fix(f'=== دليل أشهر {len(FAMOUS_100)} مكتبة بايثون ===')}{RESET}")
    if q in ("مدمجة", "مدمجه"):
        items = [(idx, ar, imp, pip_pkg, desc) for idx, (ar, imp, pip_pkg, desc) in enumerate(FAMOUS_100, 1) if pip_pkg is None]
    elif q in ("مثبتة", "مثبته"):
        import importlib.util
        items = [(idx, ar, imp, pip_pkg, desc) for idx, (ar, imp, pip_pkg, desc) in enumerate(FAMOUS_100, 1) if importlib.util.find_spec(imp.split(".")[0]) is not None]
    elif len(nq) == 1:
        items = [
            (idx, ar, imp, pip_pkg, desc)
            for idx, (ar, imp, pip_pkg, desc) in enumerate(FAMOUS_100, 1)
            if norm_ar(ar).startswith(nq) or imp.lower().startswith(q)
        ]
    else:
        items = [
            (idx, ar, imp, pip_pkg, desc)
            for idx, (ar, imp, pip_pkg, desc) in enumerate(FAMOUS_100, 1)
            if not q or (nq in norm_ar(ar) or q in imp.lower() or nq in norm_ar(desc))
        ]
    if not items:
        print(f"{C_ERR}{ar_fix('لم يتم العثور على مكتبة مطابقة.')}{RESET}\n")
        return
    for n, (idx, ar, imp, pip_pkg, desc) in enumerate(items, 1):
        tag = "مدمجة" if pip_pkg is None else f"ثبت {ar}"
        print(f"{C_NUM}{idx:03d}{RESET}. {C_KW}{ar_fix(ar)}{RESET} ({imp}) - {ar_fix(desc)} [{C_STR}{ar_fix(tag)}{RESET}]")
        if not q and not show_all and n % 20 == 0 and n < len(items):
            ans = input(ar_fix(f"--- عرض {n} من {len(items)} | Enter للتالي، رقم المكتبة للاختيار، ق للإيقاف: ")).strip()
            if ans.isdigit():
                show_catalog(ans)
                break
            if ans in ("ق", "q", "خروج"):
                break
    print()



def get_pypi_size(pip_name: str) -> str:
    pkg = pip_name.split("==")[0]
    url = f"https://pypi.org/pypi/{pkg}/json"
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            data = json.loads(r.read().decode("utf-8"))
        urls = data.get("urls", [])
        if not urls:
            return "غير معروف"
        size_bytes = next((u["size"] for u in urls if u.get("packagetype") == "bdist_wheel"), urls[0].get("size", 0))
        if size_bytes >= 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.2f} MB"
        return f"{size_bytes / 1024:.1f} KB"
    except Exception:
        return "تعذر جلب الحجم"


def show_size(target: str):
    name = target.strip()
    if not name:
        print(f"{C_ERR}{ar_fix('اكتب اسم المكتبة بعد كلمة حجم، مثل: حجم الطلبات')}{RESET}")
        return
    if name in PIP_MAP:
        pip_name = PIP_MAP[name]
        if pip_name is None:
            print(f"{C_INFO}{ar_fix(f'مكتبة {name} مدمجة في بايثون (0 KB).')}{RESET}")
            return
    else:
        pip_name = name
    sz = get_pypi_size(pip_name)
    print(f"{C_INFO}{ar_fix(f'حجم حزمة {pip_name} الأساسي: {sz} (قد تزيد قليلاً مع المكتبات التابعة)')}{RESET}")


def install_pkg(target: str):
    name = target.strip()
    if not name:
        print(f"{C_ERR}{ar_fix('اكتب اسم المكتبة بعد كلمة ثبت، مثل: ثبت الطلبات')}{RESET}")
        return
    if name in PIP_MAP:
        pip_name = PIP_MAP[name]
        if pip_name is None:
            print(f"{C_INFO}{ar_fix(f'مكتبة {name} مدمجة في بايثون ولا تحتاج تثبيت!')}{RESET}")
            return
    else:
        pip_name = name
    sz = get_pypi_size(pip_name)
    print(f"{C_INFO}{ar_fix(f'حزمة {pip_name} - الحجم الأساسي: {sz}')}{RESET}")
    ans = input(ar_fix("متابعة التثبيت؟ (نعم/لا): ")).strip()
    if ans not in ("نعم", "y", "yes"):
        print(f"{C_INFO}{ar_fix('تم إلغاء التثبيت.')}{RESET}")
        return
    print(f"{C_INFO}{ar_fix(f'جاري تثبيت: {pip_name} ...')}{RESET}")
    subprocess.run([sys.executable, "-m", "pip", "install", pip_name])



SCRIPTS_DIR = Path.home() / "arpy_scripts"


def save_script(name: str, lines: list[str]):
    name = name.strip()
    if not name or not lines:
        print(f"{C_ERR}{ar_fix('اكتب اسماً وتأكد من وجود سكربت لحفظه، مثل: احفظ حاسبة')}{RESET}")
        return
    SCRIPTS_DIR.mkdir(exist_ok=True)
    target = SCRIPTS_DIR / f"{name}.arpy"
    target.write_text("\n".join(lines), encoding="utf-8")
    print(f"{C_INFO}{ar_fix(f'تم حفظ السكربت في: {target.name}')}{RESET}")


def run_saved(name: str):
    name = name.strip()
    target = SCRIPTS_DIR / f"{name}.arpy"
    if not target.exists():
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على سكربت باسم: {name}')}{RESET}")
        return
    print(f"{C_KW}╰──▶{RESET}")
    run_arabic(target.read_text(encoding="utf-8"))


def list_scripts():
    if not SCRIPTS_DIR.exists():
        print(f"{C_INFO}{ar_fix('لا توجد سكربتات محفوظة بعد.')}{RESET}")
        return
    files = sorted(SCRIPTS_DIR.glob("*.arpy"))
    if not files:
        print(f"{C_INFO}{ar_fix('لا توجد سكربتات محفوظة بعد.')}{RESET}")
        return
    print(f"{C_INFO}{ar_fix('=== سكربتاتك المحفوظة ===')}{RESET}")
    for i, f in enumerate(files, 1):
        print(f"  {C_NUM}{i}.{RESET} {C_KW}{ar_fix(f.stem)}{RESET}")


def export_py(name: str, lines: list[str]):
    name = name.strip()
    if not name or not lines:
        print(f"{C_ERR}{ar_fix('اكتب اسماً وتأكد من وجود سكربت لتصديره، مثل: صدر حاسبة')}{RESET}")
        return
    SCRIPTS_DIR.mkdir(exist_ok=True)
    target = SCRIPTS_DIR / f"{name}.py"
    target.write_text(transpile("\n".join(lines)), encoding="utf-8")
    print(f"{C_INFO}{ar_fix(f'تم تصدير ملف بايثون القياسي: {target}')}{RESET}")


def quick_net():
    print(f"{C_INFO}{ar_fix('جاري فحص استقرار الإنترنت (10 حزم خفيفة)...')}{RESET}")
    subprocess.run(["ping", "-c", "10", "-s", "512", "8.8.8.8"])


REV_MAP = {v: k for k, v in KEYWORDS.items()}
for ar, imp, _, _ in FAMOUS_100:
    REV_MAP.setdefault(imp, ar)
REV_KEYS = sorted(REV_MAP.keys(), key=len, reverse=True)
REV_PATTERN = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, REV_KEYS)) + r")(?!\w)")

DANGER_RULES = [
    (r"\b(eval|exec)\s*\(", "تنفيذ كود ديناميكي مخفي (eval/exec) - خطورة عالية"),
    (r"base64\.b64decode", "فك تشفير نص مخفي (Base64) - راجع المحتوى قبل التشغيل"),
    (r"(shutil\.rmtree|os\.remove|os\.unlink|\.unlink\()", "أوامر حذف ملفات أو مجلدات"),
    (r"(os\.system|subprocess\.)", "تشغيل أوامر نظام خارجية"),
    (r"(api\.telegram\.org|discord\.com/api/webhooks|requests\.post)", "إرسال بيانات لجهة خارجية أو بوت"),
]


def cmd_undo(buffer: list[str]):
    if buffer:
        removed = buffer.pop()
        print(f"{C_INFO}{ar_fix(f'تم التراجع عن السطر: {removed}')}{RESET}")
    else:
        print(f"{C_ERR}{ar_fix('لا يوجد سطر للتراجع عنه.')}{RESET}")


def cmd_lines(buffer: list[str]):
    if not buffer:
        print(f"{C_INFO}{ar_fix('السكربت فارغ حالياً.')}{RESET}")
        return
    print(f"{C_INFO}{ar_fix('=== أسطر السكربت الحالي ===')}{RESET}")
    for i, ln in enumerate(buffer, 1):
        print(f"{C_NUM}{i:02d}{RESET} {C_SYM}|{RESET} {ln}")


def cmd_diag():
    total, used, free = shutil.disk_usage(Path.home())
    free_gb = free / (1024 ** 3)
    mem_info = ""
    try:
        for ln in Path("/proc/meminfo").read_text().splitlines():
            if ln.startswith("MemAvailable:"):
                kb = int(ln.split()[1])
                mem_info = f"{kb / 1024:.0f} MB"
                break
    except Exception:
        mem_info = "غير متاح"
    saved = len(list(SCRIPTS_DIR.glob("*.arpy"))) if SCRIPTS_DIR.exists() else 0
    print(f"{C_INFO}{ar_fix('=== تشخيص الهاتف والأداة ===')}{RESET}")
    print(f"  {ar_fix('إصدار بايثون:')} {sys.version.split()[0]}")
    print(f"  {ar_fix('المساحة الحرة:')} {free_gb:.2f} GB")
    print(f"  {ar_fix('الرام المتاحة:')} {mem_info}")
    print(f"  {ar_fix('السكربتات المحفوظة:')} {saved}")


def cmd_arabize(filepath: str, buffer: list[str] | None = None):
    arg = filepath.strip()
    if arg in ("", "لصق"):
        print(f"{C_INFO}{ar_fix('ألصق الكود الإنجليزي ثم اكتب (تم) في سطر جديد، أو (0 / قف) للإلغاء:')}{RESET}")
        pasted = []
        while True:
            ln = input()
            if ln.strip() in ("0", "قف"):
                print(f"{C_STR}{ar_fix('تم الإلغاء.')}{RESET}")
                return
            if ln.strip() in ("تم", "done"):
                break
            pasted.append(ln)
        raw_lines = pasted
    else:
        fp = Path(arg).expanduser()
        if not fp.exists():
            fp2 = SCRIPTS_DIR / arg
            if fp2.exists():
                fp = fp2
            else:
                print(f"{C_ERR}{ar_fix(f'الملف غير موجود: {filepath}')}{RESET}")
                return
        raw_lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()

    if not raw_lines:
        print(f"{C_STR}{ar_fix('لا يوجد كود لترجمته.')}{RESET}")
        return

    out_lines = []
    for line in raw_lines:
        strings = []
        temp = STR_PATTERN.sub(lambda m: (strings.append(m.group(0)), f"__STR_{len(strings)-1}__")[1], line)
        temp = REV_PATTERN.sub(lambda m: REV_MAP[m.group(1)], temp)
        for i, s in enumerate(strings):
            temp = temp.replace(f"__STR_{i}__", s, 1)
        out_lines.append(temp)

    print(f"\n{C_INFO}{ar_fix('--- النسخة المترجمة للعربية ---')}{RESET}")
    for ol in out_lines:
        ind = ol[:len(ol) - len(ol.lstrip())]
        print(f"{ind}{ar_fix(ol.lstrip())}")
    print(f"{C_INFO}--------------------------------{RESET}")

    if buffer is not None:
        ans = input(ar_fix("تحميل الكود العربي في المحرر للتشغيل (01) أو النسخ (22)؟ (نعم/لا): ")).strip()
        if ans in ("نعم", "y", "yes", "ن"):
            buffer.clear()
            buffer.extend(out_lines)
            print(f"{C_KW}{ar_fix(f'تم تحميل {len(out_lines)} سطر في المحرر.')}{RESET}")


def resolve_file(name: str) -> Path | None:
    name = name.strip()
    for cand in (Path(name).expanduser(), SCRIPTS_DIR / name, SCRIPTS_DIR / f"{name}.arpy", SCRIPTS_DIR / f"{name}.py"):
        if cand.exists() and cand.is_file():
            return cand
    return None


def cmd_inspect(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    py_code = transpile(raw) if fp.suffix == ".arpy" else raw
    print(f"\n{C_INFO}{ar_fix(f'=== تقرير فحص: {fp.name} ===')}{RESET}")

    issues = 0
    try:
        compile(py_code, fp.name, "exec")
        print(f"  {C_KW}[✓] {ar_fix('البنية البرمجية سليمة ومكتملة نحوياً.')}{RESET}")
    except Exception as e:
        issues += 1
        print(f"  {C_ERR}[!] {ar_fix('السكربت غير مكتمل أو فيه خطأ:')} {ar_fix(explain_error(e))}{RESET}")

    if re.search(r"\b(TODO|FIXME|pass)\b|\.\.\.", py_code):
        issues += 1
        print(f"  {C_STR}[!] {ar_fix('توجد علامات نقص أو أجزاء مؤجلة (pass / TODO / ...).')}{RESET}")

    dangers = 0
    for pat, desc in DANGER_RULES:
        if re.search(pat, py_code):
            dangers += 1
            print(f"  {C_ERR}[تحذير أمني] {ar_fix(desc)}{RESET}")

    if dangers == 0 and issues == 0:
        print(f"  {C_KW}{ar_fix('النتيجة: يبدو السكربت آمناً ومكتملاً.')}{RESET}")
    elif dangers > 0:
        print(f"  {C_ERR}{ar_fix(f'النتيجة: تم رصد {dangers} تحذيرات أمنية، راجعها قبل التشغيل!')}{RESET}")
    print()


def cmd_customize(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    found = []
    seen = set()
    patterns = [
        ("رابط موقع", re.compile(r"https?://[^\s\x22\x27<>]+")),
        ("بريد إلكتروني", re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')),
        ("عنوان IP", re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')),
        ("رقم هاتف", re.compile(r"(?<=[\x22\x27])(?:\+\d{1,3}[\s-]?)?0?\d{8,12}(?=[\x22\x27])")),
        ("قيمة تجريبية", re.compile(r'\b(?:YOUR_[A-Z0-9_]+|example\.com|123456)\b')),
    ]
    for label, pat in patterns:
        for m in pat.finditer(raw):
            val = m.group(0)
            if val not in seen:
                seen.add(val)
                found.append((label, val))

    if not found:
        print(f"{C_INFO}{ar_fix('لم يتم العثور على روابط أو أرقام أو قيم قابلة للتخصيص في هذا الملف.')}{RESET}")
        return

    print(f"\n{C_INFO}{ar_fix(f'تم العثور على {len(found)} قيمة قابلة للتبديل في {fp.name}:')}{RESET}")
    updated = raw
    for label, val in found:
        print(f"  {C_STR}[{ar_fix(label)}]{RESET} {val}")
        new_val = input(ar_fix("  اكتب القيمة الجديدة (أو Enter للإبقاء عليها): ")).strip()
        if new_val:
            updated = updated.replace(val, new_val)

    out_path = fp.with_name(f"{fp.stem}_custom{fp.suffix}")
    out_path.write_text(updated, encoding="utf-8")
    print(f"{C_KW}{ar_fix(f'تم حفظ النسخة المخصصة في: {out_path}')}{RESET}\n")

def show_help():
    print(f"\n{C_INFO}{ar_fix('=== الأوامر الخاصة (اكتب الرقم أو الأمر) ===')}{RESET}")
    items = [
        ("01", "نفذ / نفد", "ترجمة وتشغيل السكربت"),
        ("02", "اعرض", "عرض كود بايثون المترجم بالألوان"),
        ("03", "مسح / نظف", "مسح السكربت الحالي"),
        ("04", "احفظ <اسم>", "حفظ السكربت لإعادة تشغيله"),
        ("05", "شغل <اسم>", "تشغيل سكربت محفوظ"),
        ("06", "ملفاتي", "عرض السكربتات المحفوظة"),
        ("07", "صدر <اسم>", "تصدير السكربت كملف .py عادي"),
        ("08", "نت", "فحص البينغ وفقدان الحزم بسرعة"),
        ("09", "تراجع", "حذف آخر سطر"),
        ("10", "اسطر", "عرض الأسطر مرقمة"),
        ("11", "تشخيص", "عرض حالة الرام والمساحة والنظام"),
        ("12", "عرب <ملف>", "ترجمة ملف بايثون إنجليزي إلى العربية"),
        ("13", "افحص <ملف>", "فحص السكربت من النقص والأكواد الخبيثة"),
        ("14", "خصص <ملف>", "استبدال الروابط والأرقام في السكربت بقيمك"),
        ("15", "دليل / مكتبات", "عرض أشهر 300 مكتبة (أو: .15)"),
        ("16", "ثبت <اسم>", "تثبيت مكتبة فورا (مثل: ثبت الطلبات)"),
        ("17", "خروج", "إغلاق البرنامج"),
    ]
    for num, cmd_name, desc in items:
        print(f"{C_NUM}{num}{RESET}. {C_KW}{ar_fix(cmd_name)}{RESET} - {C_INFO}{ar_fix(desc)}{RESET}")



def show_banner():
    print("\033[2J\033[H", end="", flush=True)
    g = "\033[1;92m"
    art = [
        f"{g}  ██╗     ██╗██████╗ ██╗   ██╗ █████╗ {RESET}",
        f"{g}  ██║     ██║██╔══██╗╚██╗ ██╔╝██╔══██╗{RESET}",
        f"{g}  ██║     ██║██████╔╝ ╚████╔╝ ███████║{RESET}",
        f"{g}  ██║     ██║██╔══██╗  ╚██╔╝  ██╔══██║{RESET}",
        f"{g}  ███████╗██║██████╔╝   ██║   ██║  ██║{RESET}",
        f"{g}  ╚══════╝╚═╝╚═════╝    ╚═╝   ╚═╝  ╚═╝{RESET}",
    ]
    print(f"{C_SYM}╔══════════════════════════════════════════╗{RESET}")
    for ln in art:
        print(ln)
    print(f"{C_INFO}          ★  {ar_fix('ليبيا - مترجم بايثون العربي')}  ★{RESET}")
    print(f"{C_SYM}╚══════════════════════════════════════════╝{RESET}")

    frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    bar_len = 18
    for i in range(bar_len + 1):
        spin = frames[i % len(frames)]
        filled = "━" * i
        empty = "─" * (bar_len - i)
        pct = int((i / bar_len) * 100)
        msg = ar_fix("جاري التشغيل")
        print(f"\r  {C_KW}{spin}{RESET} [{C_NUM}{filled}{C_SYM}▶{RESET}{empty}] {C_STR}{pct:3d}%{RESET} {C_INFO}{msg}{RESET}", end="", flush=True)
        time.sleep(0.05)
    print("\n")

from arpy_addons import handle_addon_command, get_addons_help, REDO_STACK, get_lib_example, log_arpy_error

MENU_MAP = {
    "1": ("نفذ", False), "2": ("اعرض", False), "3": ("مسح", False),
    "4": ("احفظ", True), "5": ("شغل", True), "6": ("ملفاتي", False),
    "7": ("صدر", True), "8": ("نت", False), "9": ("تراجع", False),
    "10": ("اسطر", False), "11": ("تشخيص", False), "12": ("عرب", True),
    "13": ("افحص", True), "14": ("خصص", True), "15": ("دليل", False),
    "16": ("ثبت", True), "17": ("خروج", False), "18": ("عدل", True),
    "19": ("قاموس", False), "20": ("قوالب", False), "21": ("تجهيز", False),
    "22": ("نسخ", False), "23": ("خلفية", True), "24": ("سجل", False),
    "25": ("أداء", False), "26": ("إعادة", False), "27": ("تنظيف", False),
    "28": ("افتح", True), "29": ("فحص_شامل", False), "30": ("مصحح_ذكي", False), "31": ("نسخ_احتياطي", False), "32": ("تحويل_فوري", True), "33": ("شرح", True), "34": ("بيئة", True), "35": ("مشاركة_واي_فاي", False), "36": ("سجل_الأخطاء", False), "37": ("منشئ_بوت", False), "38": ("تشفير_كود", True), "39": ("جدولة", True), "40": ("إشعار_انتهاء", True), "41": ("قارن", True),
}


MENU_MAP.update({
    "42": ("تثبيت_أمر", True),
    "43": ("روابط_السكربت", True),
    "44": ("بحث_نت", True),
    "45": ("اختبار_تلقائي", True),
    "46": ("ماكرو", True),
    "47": ("تتبع", True),
    "48": ("ابحث_في_ملفاتي", True),
    "49": ("وثق", True),
    "50": ("نظف_كود", True),
    "51": ("احصائياتي", False),
    "52": ("مراقب_موقع", True),
    "53": ("مشاركة_ملف", True),
    "54": ("محلل_أخطاء", True),
    "55": ("واجهة_ويب", True),
    "56": ("مشروع_جديد", True),
    "57": ("اختبار_API", True),
    "58": ("استخراج_بيانات", True),
    "59": ("مدير_المهام", False),
    "60": ("فحص_الأسرار", True),
    "61": ("تصدير_متطلبات", True),
})

def resolve_menu_num(cmd_str: str) -> str:
    s = cmd_str.strip()
    if s in ("000", "تعريف", "دليل_شامل"):
        print(f"{C_KW}▶ {ar_fix('فتح الدليل الشامل لتعريف الأداة')}{RESET}")
        return "تعريف"
    if s in ("0", "قف"):
        print(f"{C_STR}{ar_fix('تم الإلغاء / العودة للقائمة.')}{RESET}")
        return "__CANCEL__"
    if (s.startswith(".") and s[1:].isdigit()) or (s.endswith(".") and s[:-1].isdigit()):
        n = int(s.strip("."))
        if 1 <= n <= len(FAMOUS_100):
            lib_name = FAMOUS_100[n - 1][0]
            print(f"{C_KW}▶ {ar_fix(f'الدليل: {lib_name} ({n:03d})')}{RESET}")
            return f"دليل {n}"
        print(f"{C_ERR}{ar_fix(f'لا توجد مكتبة بهذا الرقم الآن (المتاح .1 إلى .{len(FAMOUS_100)}).')}{RESET}")
        return "__CANCEL__"
    if s.isdigit():
        n = int(s)
        if str(n) in MENU_MAP:
            base, needs_arg = MENU_MAP[str(n)]
            print(f"{C_KW}▶ {ar_fix(f'تشغيل الأمر: {base}')}{RESET}")
            if needs_arg:
                val = input(ar_fix(f"أدخل المطلوب لأمر ({base}) (أو لصق لـ عرب، 0 / قف للإلغاء): ")).strip()
                if base == "عرب" and val in ("", "لصق"):
                    return "عرب لصق"
                if val in ("", "0", "قف", "ل", "إلغاء", "الغاء"):
                    print(f"{C_STR}{ar_fix('تم التراجع عن الأمر والعودة.')}{RESET}")
                    return "__CANCEL__"
                return f"{base} {val}".strip()
            return base
        print(f"{C_ERR}{ar_fix('لا يوجد أمر بهذا الرقم الآن (المتاح 01 إلى 61).')}{RESET}")
        return "__CANCEL__"
    return cmd_str
    if s.isdigit():
        n = int(s)
        if str(n) in MENU_MAP:
            base, needs_arg = MENU_MAP[str(n)]
            print(f"{C_KW}▶ {ar_fix(f'تشغيل الأمر: {base}')}{RESET}")
            if needs_arg:
                val = input(ar_fix(f"أدخل المطلوب لأمر ({base}): ")).strip()
                return f"{base} {val}".strip()
            return base
    return cmd_str
    if s.isdigit():
        n = int(s)
        if str(n) in MENU_MAP:
            base, needs_arg = MENU_MAP[str(n)]
            if needs_arg:
                val = input(ar_fix(f"أدخل المطلوب لأمر ({base}): ")).strip()
                return f"{base} {val}".strip()
            return base
    return cmd_str


EXPLAIN_MAP = {
    "افحص": ("فحص أي ملف سكربت من الأخطاء البرمجية والأكواد الخبيثة قبل تشغيله.", "افحص test.py  (أو اكتب afhas ثم أدخل الاسم)"),
    "خصص": ("استخراج الروابط والأرقام والإيميلات من سكربت واستبدالها بقيمك.", "خصص script.py"),
    "عرب": ("تحويل ملف بايثون إنجليزي إلى كلمات بايثون العربية لتفهمه.", "عرب script.py  (أو: عرب لصق)"),
    "دليل": ("عرض أشهر 200 مكتبة بايثون، أو البحث بأول حرف أو كلمة.", "دليل م  |  دليل صور  |  دليل الكل"),
    "حجم": ("معرفة حجم تحميل المكتبة من الإنترنت قبل تثبيتها.", "حجم الطلبات  |  حجم الصور"),
    "ثبت": ("تثبيت مكتبة بايثون بعد عرض حجمها وأخذ موافقتك.", "ثبت الطلبات"),
    "احفظ": ("حفظ السكربت الذي كتبته الآن لإعادة تشغيله لاحقاً.", "احفظ حاسبة"),
    "شغل": ("تشغيل سكربت سبق أن حفظته بأمر احفظ.", "شغل حاسبة"),
    "صدر": ("تصدير سكربتك العربي كملف .py إنجليزي عادي.", "صدر حاسبة"),
    "نت": ("فحص سريع للبينغ وفقدان الحزم باستهلاك بيانات ضئيل جداً.", "نت"),
    "تشخيص": ("عرض المساحة الحرة والرام المتاحة وإصدار بايثون.", "تشخيص"),
    "000": ("فتح الدليل الشامل لتعريف الأداة والقائمة المرقمة.", "000"),
    "00": ("إعادة تنفيذ آخر أمر كتبته فوراً.", "00"),
}


def ask_arg_interactive(base: str, mode: str) -> str:
    cands = []
    if mode == "file":
        if SCRIPTS_DIR.exists():
            cands.extend([f.name for f in sorted(SCRIPTS_DIR.iterdir()) if f.is_file()])
        cands.extend([f.name for f in sorted(Path.home().iterdir()) if f.is_file() and f.suffix in (".py", ".arpy")])
        cands = cands[:10]
        if cands:
            print(f"{C_INFO}{ar_fix('ملفات متاحة:')}{RESET}")
            for i, name in enumerate(cands, 1):
                print(f"  {C_NUM}{i}.{RESET} {name}")
        val = input(ar_fix(f"اكتب رقم الملف أو اسمه لأمر ({base}) (أو 0 للإلغاء): ")).strip()
        if val.isdigit() and 1 <= int(val) <= len(cands):
            return cands[int(val) - 1]
    elif mode == "save":
        val = input(ar_fix(f"اكتب اسماً للسكربت لأمر ({base}) (أو 0 للإلغاء): ")).strip()
    else:
        val = input(ar_fix(f"اكتب اسم المكتبة بالعربية أو الإنجليزية لأمر ({base}) (أو 0 للإلغاء): ")).strip()
    if val in ("", "0", "قف", "إلغاء", "الغاء"):
        print(f"{C_STR}{ar_fix('تم الإلغاء.')}{RESET}")
        return ""
    return val


def cmd_explain(topic: str = ""):
    keys = list(EXPLAIN_MAP.keys())
    t = topic.strip()
    if not t:
        print(f"{C_INFO}{ar_fix('الأوامر المتاح شرحها:')}{RESET}")
        for i, k in enumerate(keys, 1):
            print(f"  {C_NUM}{i:02d}.{RESET} {C_KW}{ar_fix(k)}{RESET}")
        t = input(ar_fix("اكتب رقم الأمر أو اسمه (أو 0 للإلغاء): ")).strip()
        if t in ("", "0", "قف"):
            return
    if t.isdigit() and 1 <= int(t) <= len(keys):
        t = keys[int(t) - 1]
    if t in EXPLAIN_MAP:
        desc, ex = EXPLAIN_MAP[t]
        print(f"\n{C_KW}▶ {ar_fix(t)}:{RESET} {ar_fix(desc)}")
        print(f"  {C_STR}{ar_fix('مثال الاستخدام:')}{RESET} {ar_fix(ex)}\n")
    else:
        print(f"{C_ERR}{ar_fix(f'لا يوجد شرح مسجل لـ ({t}). اكتب اشرح لعرض القائمة.')}{RESET}")


def cmd_examples():
    demo = (
        'اطبع("مرحباً من ليبيا!")\n'
        'الرقم = 7\n'
        'اذا الرقم > 5:\n'
        'اطبع("الرقم أكبر من 5")\n'
        'والا:\n'
        'اطبع("الرقم صغير")\n'
        'نهاية\n'
        'لكل س في مدى(1, 4):\n'
        'اطبع("خطوة:", س)\n'
        'نهاية'
    )
    print(f"\n{C_INFO}{ar_fix('=== مثال عملي جاهز (كود عربي + نتيجته) ===')}{RESET}")
    print(demo)
    print(f"{C_KW}╰──▶ {ar_fix('النتيجة بعد الترجمة والتشغيل:')}{RESET}")
    run_arabic(demo)
    print()


def cmd_noon(name: str = ""):
    if not shutil.which("nano"):
        print(f"{C_INFO}{ar_fix('جاري تثبيت محرر nano لأول مرة...')}{RESET}")
        subprocess.run(["pkg", "install", "-y", "nano"])
    SCRIPTS_DIR.mkdir(exist_ok=True)
    fname = name.strip() or "temp_paste.py"
    if not fname.endswith((".py", ".arpy")):
        fname += ".py"
    target = SCRIPTS_DIR / fname
    print(f"{C_INFO}{ar_fix('سيفتح محرر نون الآن: الصق السكربت ثم اضغط Ctrl+X ثم Y ثم Enter للعودة.')}{RESET}")
    time.sleep(1.2)
    subprocess.run(["nano", str(target)])
    if not target.exists() or not target.read_text(encoding="utf-8", errors="ignore").strip():
        print(f"{C_STR}{ar_fix('الملف فارغ، تم الإلغاء.')}{RESET}")
        return
    print(f"\n{C_INFO}{ar_fix(f'تم حفظ السكربت مؤقتاً ({target.name}). ماذا تريد أن تفعل به؟')}{RESET}")
    print(f"  {C_NUM}1.{RESET} {ar_fix('فحص الأمان والاكتمال (افحص)')}")
    print(f"  {C_NUM}2.{RESET} {ar_fix('تخصيص الروابط والأرقام (خصص)')}")
    print(f"  {C_NUM}3.{RESET} {ar_fix('ترجمته للعربية (عرب)')}")
    print(f"  {C_NUM}4.{RESET} {ar_fix('تشغيل السكربت الآن')}")
    print(f"  {C_NUM}0.{RESET} {ar_fix('رجوع')}")
    ch = input(ar_fix("اختر رقماً: ")).strip()
    if ch == "1":
        cmd_inspect(str(target))
    elif ch == "2":
        cmd_customize(str(target))
    elif ch == "3":
        cmd_arabize(str(target), [])
    elif ch == "4":
        if target.suffix == ".arpy":
            run_arabic(target.read_text(encoding="utf-8"))
        else:
            subprocess.run([sys.executable, str(target)])


KNOWN_CMDS = [
    "مساعدة", "دليل", "مكتبات", "حجم", "ثبت", "احفظ", "شغل", "ملفاتي",
    "صدر", "نت", "تشخيص", "عرب", "افحص", "خصص", "نون", "نانو",
    "اشرح", "شرح", "امثلة", "جرب", "اسطر", "تراجع", "مسح", "نظف",
    "اعرض", "نفذ", "نفد", "شاشة", "واجهة", "خروج", "اخرج", "تعريف",
]


def maybe_suggest_typo(cmd: str) -> bool:
    if " " in cmd or "=" in cmd or "(" in cmd or ":" in cmd or not cmd:
        return False
    if not all(("\u0600" <= ch <= "\u06ff") or ch == "_" for ch in cmd):
        return False
    if cmd in ALL_MAP or cmd in KNOWN_CMDS:
        return False
    matches = difflib.get_close_matches(cmd, KNOWN_CMDS, n=1, cutoff=0.6)
    if matches:
        print(f"{C_STR}{ar_fix(f'لم أفهم ({cmd}) — هل تقصد: {matches[0]} ؟')}{RESET}")
        return True
    return False


MACRO_ON = False
MACRO_STEPS = []
STATS_FILE = SCRIPTS_DIR / ".stats.json"


def bump_stat(key: str):
    try:
        SCRIPTS_DIR.mkdir(exist_ok=True)
        data = json.loads(STATS_FILE.read_text(encoding="utf-8")) if STATS_FILE.exists() else {}
        data[key] = data.get(key, 0) + 1
        STATS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def cmd_install_cmd(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    cmd_name = input(ar_fix(f"اكتب اسم الأمر المختصر في Termux (مثلاً {fp.stem}): ")).strip() or fp.stem
    bin_dir = Path(os.environ.get("PREFIX", "/data/data/com.termux/files/usr")) / "bin"
    target = bin_dir / cmd_name
    runner = f'python3 "$HOME/arpy.py" "{fp}"' if fp.suffix == ".arpy" else f'python3 "{fp}" "$@"'
    target.write_text(f"#!/data/data/com.termux/files/usr/bin/sh\nexec {runner}\n", encoding="utf-8")
    target.chmod(0o755)
    print(f"{C_KW}{ar_fix(f'تم التثبيت! يمكنك الآن تشغيله من Termux مباشرة بكتابة: {cmd_name}')}{RESET}")


def cmd_scan_net(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    urls = sorted(set(re.findall(r"https?://[^\s\x22\x27<>]+", raw)))
    ips = sorted(set(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", raw)))
    ports = sorted(set(re.findall(r"(?:port\s*=|\.connect\([^,]+,)\s*(\d{2,5})", raw)))
    print(f"\n{C_INFO}{ar_fix(f'=== اتصالات الشبكة في {fp.name} ===')}{RESET}")
    print(f"  {ar_fix('الروابط:')} {urls if urls else 'لا يوجد'}")
    print(f"  {ar_fix('عناوين IP:')} {ips if ips else 'لا يوجد'}")
    print(f"  {ar_fix('المنافذ:')} {ports if ports else 'لا يوجد'}\n")


def cmd_search_pypi(pkg: str):
    pkg = pkg.strip()
    if not pkg:
        print(f"{C_ERR}{ar_fix('اكتب اسم المكتبة بالإنجليزية، مثل: بحث_نت requests')}{RESET}")
        return
    url = f"https://pypi.org/pypi/{pkg}/json"
    try:
        with urllib.request.urlopen(url, timeout=6) as r:
            data = json.loads(r.read().decode("utf-8"))
        info = data.get("info", {})
        print(f"\n{C_KW}{info.get('name')} v{info.get('version')}{RESET}")
        print(f"  {ar_fix('الوصف:')} {info.get('summary', '-')}")
        print(f"  {ar_fix('الحجم:')} {get_pypi_size(pkg)}")
        print(f"  {ar_fix('للتثبيت اكتب:')} ثبت {pkg}\n")
    except Exception:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على مكتبة باسم {pkg} في PyPI.')}{RESET}")


def cmd_fuzz_test(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    print(f"{C_INFO}{ar_fix(f'جاري اختبار {fp.name} بمدخلات تلقائية...')}{RESET}")
    tests = [("مدخل فارغ", "\n\n"), ("نص عشوائي", "اختبار\n123abc\n"), ("أرقام", "0\n-5\n999\n")]
    for label, inp in tests:
        cmd_exec = [sys.executable, str(Path.home() / "arpy.py"), str(fp)] if fp.suffix == ".arpy" else [sys.executable, str(fp)]
        try:
            res = subprocess.run(cmd_exec, input=inp, text=True, capture_output=True, timeout=4)
            status = f"{C_KW}نجح{RESET}" if res.returncode == 0 else f"{C_ERR}انهار (كود {res.returncode}){RESET}"
            print(f"  - {ar_fix(label)}: {ar_fix(status)}")
        except subprocess.TimeoutExpired:
            print(f"  - {ar_fix(label)}: {C_STR}{ar_fix('انتهى الوقت (ينتظر إدخالاً أطول)')}{RESET}")


def cmd_macro(arg: str):
    global MACRO_ON, MACRO_STEPS
    a = arg.strip()
    if a in ("", "بدء"):
        MACRO_ON = True
        MACRO_STEPS.clear()
        print(f"{C_KW}{ar_fix('بدأ تسجيل الماكرو! كل أمر تكتبه الآن سيُسجل، واكتب (ماكرو ايقاف) للانتهاء.')}{RESET}")
    elif a in ("ايقاف", "إيقاف", "قف"):
        MACRO_ON = False
        print(f"{C_INFO}{ar_fix(f'تم إيقاف التسجيل. عدد الخطوات المسجلة: {len(MACRO_STEPS)}')}{RESET}")
    elif a == "تشغيل":
        if not MACRO_STEPS:
            print(f"{C_STR}{ar_fix('لا توجد خطوات مسجلة في الماكرو.')}{RESET}")
            return
        print(f"{C_INFO}{ar_fix('تشغيل خطوات الماكرو:')}{RESET}")
        for step in MACRO_STEPS:
            print(f"  ▶ {step}")
    else:
        print(f"{C_INFO}{ar_fix('استخدم: ماكرو بدء | ماكرو ايقاف | ماكرو تشغيل')}{RESET}")


def cmd_trace(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    py_code = transpile(raw) if fp.suffix == ".arpy" else raw
    steps = [0]

    def tracer(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == "<trace>":
            steps[0] += 1
            if steps[0] > 35:
                return None
            locs = {k: v for k, v in frame.f_locals.items() if not k.startswith("__")}
            print(f"  {C_NUM}سطر {frame.f_lineno}:{RESET} {locs}")
        return tracer

    print(f"{C_INFO}{ar_fix(f'=== تتبع تنفيذ {fp.name} ===')}{RESET}")
    try:
        code_obj = compile(py_code, "<trace>", "exec")
        sys.settrace(tracer)
        exec(code_obj, {})
    except Exception as e:
        print(f"{C_ERR}{ar_fix(explain_error(e))}{RESET}")
    finally:
        sys.settrace(None)


def cmd_search_saved(query: str):
    q = query.strip().lower()
    if not q or not SCRIPTS_DIR.exists():
        print(f"{C_ERR}{ar_fix('اكتب كلمة للبحث في ملفاتك المحفوظة.')}{RESET}")
        return
    found = 0
    for f in sorted(SCRIPTS_DIR.iterdir()):
        if f.is_file() and f.suffix in (".arpy", ".py"):
            for i, ln in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if q in ln.lower():
                    print(f"  {C_KW}{f.name}{RESET} ({C_NUM}{i}{RESET}): {ln.strip()}")
                    found += 1
    if not found:
        print(f"{C_STR}{ar_fix('لم يتم العثور على نتائج في ملفاتك.')}{RESET}")


def cmd_doc_script(name: str):
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    imps = re.findall(r"^(?:import|from|استورد|من)\s+[^\n]+", raw, re.M)
    defs = re.findall(r"^(?:def|دالة)\s+([^(]+)", raw, re.M)
    header = (
        f"# === بطاقة توثيق {fp.name} ===\n"
        f"# المكتبات: {', '.join(imps) if imps else 'بدون'}\n"
        f"# الدوال: {', '.join(defs) if defs else 'بدون'}\n\n"
    )
    fp.write_text(header + raw, encoding="utf-8")
    print(f"{C_KW}{ar_fix(f'تمت إضافة التوثيق في أعلى {fp.name}')}{RESET}")


def cmd_clean_code(name: str):
    import ast
    fp = resolve_file(name)
    if not fp:
        print(f"{C_ERR}{ar_fix(f'لم يتم العثور على الملف: {name}')}{RESET}")
        return
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    out_lines = []
    for ln in raw.splitlines():
        s = ln.rstrip()
        if not s:
            out_lines.append("")
            continue
        ind = s[:len(s) - len(s.lstrip())]
        body = s.lstrip()
        # حماية النصوص والتعليقات
        strs = []
        tmp = STR_PATTERN.sub(lambda m: (strs.append(m.group(0)), f"__S{len(strs)-1}__")[1], body)
        cpart, comm = (tmp.split("#", 1)[0], "#" + tmp.split("#", 1)[1]) if "#" in tmp else (tmp, "")
        cpart = re.sub(r"[ \t]{2,}", " ", cpart)
        cpart = re.sub(r"\s*,\s*", ", ", cpart)
        cpart = re.sub(r"\(\s+", "(", cpart)
        cpart = re.sub(r"\s+\)", ")", cpart)
        cpart = re.sub(r"\s+:", ":", cpart)
        if "(" not in cpart:
            cpart = re.sub(r"\s*([+\-*/%]=?|==|!=|>=|<=|=)\s*", r" \1 ", cpart)
            cpart = re.sub(r"[ \t]{2,}", " ", cpart)
        tmp = cpart.rstrip() + (" " + comm.strip() if comm else "")
        for i, st in enumerate(strs):
            tmp = tmp.replace(f"__S{i}__", st, 1)
        out_lines.append(ind + tmp.rstrip())

    cleaned = "\n".join(out_lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip() + "\n"

    # فحص الاستيرادات غير المستخدمة
    unused = []
    try:
        tree = ast.parse(cleaned)
        used_names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    as_name = alias.asname or alias.name.split(".")[0]
                    if as_name not in used_names:
                        unused.append((node.lineno, as_name))
    except Exception:
        pass

    if unused:
        names_str = ", ".join(u[1] for u in unused)
        print(f"{C_STR}{ar_fix(f'[تنبيه] استيرادات غير مستخدمة: {names_str}')}{RESET}")
        ans = input(ar_fix("حذف الاستيرادات غير المستخدمة؟ (نعم/لا): ")).strip()
        if ans in ("نعم", "y", "yes", "ن"):
            bad_lines = {u[0] for u in unused}
            cleaned_lines = [l for i, l in enumerate(cleaned.splitlines(), 1) if i not in bad_lines]
            cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines)).strip() + "\n"

    fp.write_text(cleaned, encoding="utf-8")
    print(f"{C_KW}{ar_fix(f'تم تنظيف وتنسيق {fp.name} بنجاح.')}{RESET}")


def cmd_stats():
    if not STATS_FILE.exists():
        print(f"{C_INFO}{ar_fix('لا توجد إحصائيات مسجلة بعد.')}{RESET}")
        return
    data = json.loads(STATS_FILE.read_text(encoding="utf-8"))
    print(f"\n{C_INFO}{ar_fix('=== إحصائيات استخدامك ===')}{RESET}")
    for k, v in sorted(data.items(), key=lambda x: x[1], reverse=True):
        print(f"  {C_KW}{ar_fix(k)}:{RESET} {C_NUM}{v}{RESET}")
    print()

def cmd_site_monitor(url_arg: str):
    import hashlib, time, urllib.request
    u = url_arg.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    def fetch():
        t0 = time.time()
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read()
            ms = int((time.time() - t0) * 1000)
            return r.status, ms, len(body), hashlib.sha256(body).hexdigest()[:12]
    try:
        st, ms, sz, h = fetch()
        print(f"{C_KW}{ar_fix(f'الحالة: {st} | الزمن: {ms} ms | الحجم: {sz} بايت | البصمة: {h}')}{RESET}")
    except Exception as e:
        print(f"{C_ERR}{ar_fix(f'تعذر الوصول للموقع: {e}')}{RESET}")
        return
    ans = input(ar_fix("هل تريد مراقبة مستمرة كل 30 ثانية؟ (نعم/لا): ")).strip()
    if ans in ("نعم", "ن", "y", "yes"):
        topic = input(ar_fix("قناة ntfy للتنبيه عند التغيير (اختياري): ")).strip()
        last_h = h
        print(f"{C_INFO}{ar_fix('بدأت المراقبة... اضغط Ctrl+C للإيقاف')}{RESET}")
        try:
            while True:
                time.sleep(30)
                try:
                    st2, ms2, _, h2 = fetch()
                    if h2 != last_h:
                        last_h = h2
                        msg = f"تغيّر محتوى {u} (البصمة: {h2})"
                        print(f"{C_STR}{ar_fix(msg)}{RESET}")
                        if topic:
                            req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode("utf-8"), method="POST")
                            urllib.request.urlopen(req, timeout=10)
                    else:
                        print(f"{C_KW}[OK {st2} - {ms2}ms]{RESET}")
                except Exception as ex:
                    print(f"{C_ERR}{ar_fix(f'خطأ أثناء الفحص: {ex}')}{RESET}")
        except KeyboardInterrupt:
            print(f"\n{C_INFO}{ar_fix('تم إيقاف المراقبة.')}{RESET}")

def cmd_share_file(fname: str):
    import subprocess
    p = Path(fname.strip())
    if not p.exists():
        p = SCRIPTS_DIR / fname.strip()
    if not p.exists():
        print(f"{C_ERR}{ar_fix('الملف غير موجود.')}{RESET}")
        return
    print(f"{C_INFO}{ar_fix('جاري رفع الملف مؤقتاً (تجنب رفع ملفات سرية)...')}{RESET}")
    res = subprocess.run(["curl", "-sS", "-F", f"file=@{p}", "https://0x0.st"], capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.strip().startswith("http"):
        print(f"{C_KW}{ar_fix('رابط التنزيل المباشر:')}{RESET} {res.stdout.strip()}")
    else:
        print(f"{C_ERR}{ar_fix('فشل الرفع: ' + (res.stderr or res.stdout).strip())}{RESET}")

def _resolve_file(fname: str) -> Path | None:
    p = Path(fname.strip())
    if p.exists():
        return p
    p2 = SCRIPTS_DIR / fname.strip()
    return p2 if p2.exists() else None

def cmd_error_analyzer(fname: str):
    import re, subprocess, sys
    p = _resolve_file(fname)
    if not p:
        print(f"{C_ERR}{ar_fix('الملف غير موجود.')}{RESET}")
        return
    res = subprocess.run([sys.executable, str(p)], capture_output=True, text=True)
    if res.returncode == 0:
        print(f"{C_KW}{ar_fix('السكربت عمل بنجاح بدون أخطاء!')}{RESET}")
        if res.stdout:
            print(res.stdout.rstrip())
        return
    err = res.stderr.strip()
    print(f"{C_ERR}{err}{RESET}\n")
    hints = {
        "ModuleNotFoundError": "مكتبة ناقصة: ثبّتها بأمر ثبت <اسم_المكتبة>",
        "SyntaxError": "خطأ صياغة: تأكد من الأقواس والنقطتين (:) وعلامات التنصيص",
        "IndentationError": "خطأ مسافات بادئة: راجع ترتيب المسافات في بداية السطر",
        "NameError": "متغير أو دالة غير معرّفة: تأكد من كتابة الاسم بشكل صحيح",
        "TypeError": "نوع بيانات غير متوافق: مثلاً جمع نص مع رقم بدون str() أو int()",
        "KeyError": "مفتاح غير موجود في القاموس: استخدم dict.get() لتفادي الخطأ",
        "IndexError": "فهرس خارج نطاق القائمة: تأكد من طول القائمة قبل الوصول",
        "ZeroDivisionError": "قسمة على صفر: أضف شرطاً للتأكد أن المقسوم عليه != 0",
        "FileNotFoundError": "ملف غير موجود: تحقق من المسار أو الاسم",
    }
    lines = err.splitlines()
    last = lines[-1] if lines else ""
    m = re.search(r'line (\d+)', err)
    if m:
        ln = int(m.group(1))
        print(f"{C_INFO}{ar_fix(f'السطر المسبب للخطأ: {ln}')}{RESET}")
        src = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if 1 <= ln <= len(src):
            print(f"{C_STR}  {ln}: {src[ln-1]}{RESET}")
    for k, msg in hints.items():
        if k in last:
            print(f"{C_KW}{ar_fix('التفسير: ' + msg)}{RESET}")
            break

def cmd_web_ui(fname: str):
    import html, http.server, subprocess, sys, urllib.parse
    p = _resolve_file(fname)
    if not p:
        print(f"{C_ERR}{ar_fix('الملف غير موجود.')}{RESET}")
        return
    port = 8080
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            self._render("")
        def do_POST(self):
            ln = int(self.headers.get("Content-Length", 0))
            data = urllib.parse.parse_qs(self.rfile.read(ln).decode("utf-8", errors="replace"))
            inp = data.get("inp", [""])[0]
            r = subprocess.run([sys.executable, str(p)], input=inp, capture_output=True, text=True, timeout=20)
            out = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
            self._render(out)
        def _render(self, out: str):
            page = f"""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">
            <body style="font-family:sans-serif;max-width:650px;margin:24px auto;background:#111;color:#eee;padding:16px">
            <h2 style="color:#4ade80">{html.escape(p.name)}</h2>
            <form method="post">
            <textarea name="inp" rows="3" style="width:100%;padding:8px" placeholder="المدخلات (اختياري)"></textarea><br><br>
            <button type="submit" style="padding:10px 22px;background:#22c55e;border:0;color:#000;font-weight:bold;cursor:pointer">تشغيل</button>
            </form><pre style="background:#1e1e1e;padding:12px;margin-top:16px;white-space:pre-wrap;direction:ltr">{html.escape(out)}</pre></body></html>"""
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page.encode("utf-8"))
    print(f"{C_KW}{ar_fix(f'افتح المتصفح على: http://127.0.0.1:{port} (اضغط Ctrl+C للإيقاف)')}{RESET}")
    try:
        http.server.HTTPServer(("0.0.0.0", port), Handler).serve_forever()
    except KeyboardInterrupt:
        print(f"\n{C_INFO}{ar_fix('تم إيقاف واجهة الويب.')}{RESET}")

def cmd_new_project(name: str):
    proj = Path(name.strip())
    (proj / "src").mkdir(parents=True, exist_ok=True)
    (proj / "tests").mkdir(parents=True, exist_ok=True)
    (proj / "src" / "main.py").write_text('def main():\n    print("مرحباً من المشروع الجديد!")\n\nif __name__ == "__main__":\n    main()\n', encoding="utf-8")
    (proj / "tests" / "test_main.py").write_text('def test_sample():\n    assert 1 + 1 == 2\n', encoding="utf-8")
    (proj / "requirements.txt").write_text("", encoding="utf-8")
    (proj / ".gitignore").write_text("__pycache__/\n*.pyc\n.venv/\n.env\n", encoding="utf-8")
    (proj / "README.md").write_text(f"# {proj.name}\n\nمشروع بايثون منشأ عبر أداة LIBYA.\n", encoding="utf-8")
    print(f"{C_KW}{ar_fix(f'تم إنشاء هيكل المشروع الاحترافي في: {proj}')}{RESET}")

def cmd_api_tester(url_arg: str):
    import json, time, urllib.request
    u = url_arg.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    method = (input(ar_fix("النوع (GET / POST / PUT) [افتراضي GET]: ")).strip() or "GET").upper()
    body_raw = ""
    headers = {"User-Agent": "LIBYA-API-Tester/1.0"}
    if method in ("POST", "PUT", "PATCH"):
        body_raw = input(ar_fix("بيانات JSON (اختياري): ")).strip()
        if body_raw:
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(u, data=(body_raw.encode("utf-8") if body_raw else None), headers=headers, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ms = int((time.time() - t0) * 1000)
            raw = r.read().decode("utf-8", errors="replace")
            print(f"{C_KW}Status: {r.status} | Time: {ms} ms{RESET}")
            try:
                print(json.dumps(json.loads(raw), ensure_ascii=False, indent=2)[:2000])
            except Exception:
                print(raw[:1500])
    except Exception as e:
        print(f"{C_ERR}{ar_fix(f'فشل الطلب: {e}')}{RESET}")

def cmd_extract_data(url_arg: str):
    import html.parser, json, urllib.request
    u = url_arg.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    class Parser(html.parser.HTMLParser):
        def __init__(self):
            super().__init__()
            self.links, self.texts, self._skip = [], [], False
        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style"): self._skip = True
            if tag == "a":
                for k, v in attrs:
                    if k == "href" and v: self.links.append(v)
        def handle_endtag(self, tag):
            if tag in ("script", "style"): self._skip = False
        def handle_data(self, data):
            if not self._skip and data.strip():
                self.texts.append(data.strip())
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8", errors="replace")
        p = Parser()
        p.feed(raw)
        out = {"url": u, "links_count": len(p.links), "links": p.links[:100], "text_preview": p.texts[:50]}
        Path("extracted.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{C_KW}{ar_fix(f'تم استخراج {len(p.links)} رابطاً وحفظ النتيجة في extracted.json')}{RESET}")
    except Exception as e:
        print(f"{C_ERR}{ar_fix(f'تعذر الاستخراج: {e}')}{RESET}")

def cmd_task_manager():
    import os, signal
    procs = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == os.getpid():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()
            if "python" in cmd:
                statm = (entry / "statm").read_text().split()
                rss_mb = round((int(statm[1]) * 4096) / (1024 * 1024), 1) if len(statm) > 1 else 0
                procs.append((pid, rss_mb, cmd))
        except Exception:
            pass
    if not procs:
        print(f"{C_INFO}{ar_fix('لا توجد عمليات بايثون أخرى شغالة في الخلفية حالياً.')}{RESET}")
        return
    for i, (pid, mb, cmd) in enumerate(procs, 1):
        print(f"  {C_KW}{i}.{RESET} PID={pid} | {mb} MB | {C_STR}{cmd[:60]}{RESET}")
    ch = input(ar_fix("أدخل رقم العملية لإيقافها (أو 0 للعودة): ")).strip()
    if ch.isdigit() and 1 <= int(ch) <= len(procs):
        target_pid = procs[int(ch) - 1][0]
        try:
            os.kill(target_pid, signal.SIGTERM)
            print(f"{C_KW}{ar_fix(f'تم إيقاف العملية {target_pid}.')}{RESET}")
        except Exception as e:
            print(f"{C_ERR}{ar_fix(f'تعذر الإيقاف: {e}')}{RESET}")

def cmd_scan_secrets(target: str):
    import re
    p = Path(target.strip())
    if not p.exists():
        p = SCRIPTS_DIR / target.strip()
    if not p.exists():
        print(f"{C_ERR}{ar_fix('المسار غير موجود.')}{RESET}")
        return
    pats = [
        ("Telegram Bot Token", r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),
        ("Discord Webhook", r"https://discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]+"),
        ("GitHub Token", r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
        ("Generic API Key/Pass", r"(?i)(api_key|secret|password|token)\s*=\s*['\"][^'\"]{8,}['\"]"),
    ]
    files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file() and f.suffix in (".py", ".arpy", ".env", ".json", ".txt")]
    found = 0
    for f in files:
        txt = f.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(txt.splitlines(), 1):
            for label, rgx in pats:
                if re.search(rgx, line):
                    print(f"{C_ERR}[!] {f.name}:{idx} -> {label}{RESET}")
                    found += 1
    if not found:
        print(f"{C_KW}{ar_fix('نظيف! لم يتم العثور على أسرار أو توكنات مكشوفة.')}{RESET}")

def cmd_export_reqs(fname: str):
    import ast, importlib.metadata, sys
    p = _resolve_file(fname)
    if not p:
        print(f"{C_ERR}{ar_fix('الملف غير موجود.')}{RESET}")
        return
    txt = p.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(txt)
    except SyntaxError:
        txt = transpile(txt)
        tree = ast.parse(txt)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names: mods.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    stdlib = getattr(sys, "stdlib_module_names", set())
    reqs = []
    for m in sorted(mods - stdlib):
        try:
            ver = importlib.metadata.version(m)
            reqs.append(f"{m}=={ver}")
        except importlib.metadata.PackageNotFoundError:
            reqs.append(m)
    Path("requirements.txt").write_text("\n".join(reqs) + ("\n" if reqs else ""), encoding="utf-8")
    print(f"{C_KW}{ar_fix(f'تم إنشاء requirements.txt ({len(reqs)} مكتبة).')}{RESET}")

def main():
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            run_arabic(f.read())
        return

    print("\033[3J\033[2J\033[H", end="", flush=True)
    show_banner()
    print(f"{C_INFO}{ar_fix('اكتب 000 للتعريف الشامل، أو مساعدة أو دليل، ونفذ للتشغيل')}{RESET}")
    buffer = []
    last_cmd = ""
    try:
        while True:
            try:
                line = input(f"\001{C_KW}\002╭─▶ \001{RESET}\002" if not buffer else f"\001{C_NUM}\002│ ▸▶ \001{RESET}\002")
            except (EOFError, KeyboardInterrupt):
                print(f"\n{ar_fix('مع السلامة.')}")
                break
            raw_in = line.strip()
            if raw_in == "00":
                if not last_cmd:
                    print(f"{C_STR}{ar_fix('لا يوجد أمر سابق لإعادته.')}{RESET}")
                    continue
                print(f"{C_KW}▶ {ar_fix(f'إعادة آخر أمر: {last_cmd}')}{RESET}")
                cmd = last_cmd
            else:
                cmd = resolve_menu_num(raw_in)
            if cmd == "__CANCEL__":
                continue
            if cmd not in ("خروج", "اخرج"):
                last_cmd = cmd
            if cmd == "تراجع" and buffer:
                REDO_STACK.append(buffer[-1])
            if (cmd in ("اشرح", "شرح") and not buffer) or cmd.startswith("اشرح ") or (cmd.startswith("شرح ") and not cmd.split(" ", 1)[1].strip().isdigit()):
                cmd_explain("" if " " not in cmd else cmd.split(" ", 1)[1])
                continue
            if handle_addon_command(cmd, buffer, transpile, ar_fix, show_banner):
                continue
            if cmd in ("خروج", "اخرج"):
                break
            if cmd == "تراجع":
                cmd_undo(buffer)
                continue
            if cmd == "اسطر":
                cmd_lines(buffer)
                continue
            if cmd in ("شاشة", "واجهة"):
                show_banner()
                continue
            if cmd == "تشخيص":
                cmd_diag()
                continue
            if cmd == "عرب":
                cmd_arabize("لصق", buffer)
                continue
            if cmd.startswith("عرب "):
                cmd_arabize(cmd.split(" ", 1)[1], buffer)
                continue
            if cmd not in ("خروج", "اخرج", ""):
                bump_stat("إجمالي الأوامر")
                if MACRO_ON and not cmd.startswith("ماكرو"):
                    MACRO_STEPS.append(cmd)
            if cmd == "احصائياتي" or cmd == "إحصائياتي":
                cmd_stats()
                continue
            if cmd.startswith("مراقب_موقع "):
                cmd_site_monitor(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("مشاركة_ملف "):
                cmd_share_file(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("محلل_أخطاء "):
                cmd_error_analyzer(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("واجهة_ويب "):
                cmd_web_ui(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("مشروع_جديد "):
                cmd_new_project(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("اختبار_API "):
                cmd_api_tester(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("استخراج_بيانات "):
                cmd_extract_data(cmd.split(" ", 1)[1])
                continue
            if cmd == "مدير_المهام":
                cmd_task_manager()
                continue
            if cmd.startswith("فحص_الأسرار "):
                cmd_scan_secrets(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("تصدير_متطلبات "):
                cmd_export_reqs(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("تثبيت_أمر "):
                cmd_install_cmd(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("روابط_السكربت "):
                cmd_scan_net(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("بحث_نت "):
                cmd_search_pypi(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("اختبار_تلقائي "):
                cmd_fuzz_test(cmd.split(" ", 1)[1])
                continue
            if cmd == "ماكرو" or cmd.startswith("ماكرو "):
                cmd_macro("" if " " not in cmd else cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("تتبع "):
                cmd_trace(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("ابحث_في_ملفاتي "):
                cmd_search_saved(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("وثق "):
                cmd_doc_script(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("نظف_كود "):
                cmd_clean_code(cmd.split(" ", 1)[1])
                continue
            if cmd in ("نون", "نانو") or cmd.startswith(("نون ", "نانو ")):
                cmd_noon("" if " " not in cmd else cmd.split(" ", 1)[1])
                continue
            if cmd in ("امثلة", "أمثلة", "جرب"):
                cmd_examples()
                continue
            if cmd == "اشرح":
                cmd_explain()
                continue
            if cmd.startswith("اشرح "):
                cmd_explain(cmd.split(" ", 1)[1])
                continue
            if cmd == "افحص":
                v = ask_arg_interactive("افحص", "file")
                if v:
                    cmd_inspect(v)
                continue
            if cmd == "خصص":
                v = ask_arg_interactive("خصص", "file")
                if v:
                    cmd_customize(v)
                continue
            if cmd == "احفظ":
                v = ask_arg_interactive("احفظ", "save")
                if v:
                    save_script(v, buffer)
                continue
            if cmd == "شغل":
                v = ask_arg_interactive("شغل", "file")
                if v:
                    run_saved(v)
                continue
            if cmd == "صدر":
                v = ask_arg_interactive("صدر", "save")
                if v:
                    export_py(v, buffer)
                continue
            if cmd == "حجم":
                v = ask_arg_interactive("حجم", "pkg")
                if v:
                    show_size(v)
                continue
            if cmd == "ثبت":
                v = ask_arg_interactive("ثبت", "pkg")
                if v:
                    install_pkg(v)
                continue
            if cmd.startswith("افحص "):
                cmd_inspect(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("خصص "):
                cmd_customize(cmd.split(" ", 1)[1])
                continue
            if cmd == "نت":
                quick_net()
                continue
            if cmd == "ملفاتي":
                list_scripts()
                continue
            if cmd.startswith("احفظ "):
                save_script(cmd.split(" ", 1)[1], buffer)
                continue
            if cmd.startswith("شغل "):
                run_saved(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("صدر "):
                export_py(cmd.split(" ", 1)[1], buffer)
                continue
            if cmd in ("مساعدة", "المساعدة", "مساعده"):
                show_help()
                print(get_addons_help(ar_fix))
                continue
            if cmd in ("دليل", "مكتبات", "100", "200"):
                show_catalog()
                continue
            if cmd.startswith(("دليل ", "مكتبات ")):
                show_catalog(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("حجم "):
                show_size(cmd.split(" ", 1)[1])
                continue
            if cmd.startswith("ثبت "):
                install_pkg(cmd.split(" ", 1)[1])
                continue
            if cmd in ("مسح", "نظف"):
                buffer.clear()
                print(f"{C_INFO}{ar_fix('تم مسح السكربت.')}{RESET}")
                continue
            if cmd == "اعرض":
                print(f"{C_KW}╰──▶{RESET}")
                run_arabic("\n".join(buffer), show_only=True)
                continue
            if cmd in ("نفذ", "نفد"):
                if not buffer:
                    print(f"{C_STR}{ar_fix('المحرر فارغ، اكتب كوداً أو اكتب امثلة للتجربة.')}{RESET}")
                    continue
                print(f"{C_KW}╰──▶{RESET}")
                run_arabic("\n".join(buffer))
                buffer.clear()
                continue
            if not buffer and maybe_suggest_typo(cmd):
                continue
            buffer.append(line)


    finally:
        pass
if __name__ == "__main__":
    main()
