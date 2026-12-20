#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
import tracemalloc
import urllib.request
from pathlib import Path

GREEN = "\033[92m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

LOG_DIR = Path.home() / ".arpy_logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
REDO_STACK: list[str] = []


def _fx(text: str, ar_fix=None) -> str:
    return ar_fix(text) if ar_fix else text


def edit_line(buffer: list[str], arg: str, ar_fix=None) -> None:
    arg = arg.strip()
    if not arg.isdigit():
        print(f"{YELLOW}{_fx('الاستخدام: عدل <رقم_السطر> (مثال: عدل 3)', ar_fix)}{RESET}")
        return
    idx = int(arg) - 1
    if idx < 0 or idx >= len(buffer):
        print(f"{RED}{_fx(f'رقم السطر غير موجود. السكربت يحتوي على {len(buffer)} سطر.', ar_fix)}{RESET}")
        return
    print(f"{CYAN}{_fx(f'السطر الحالي [{idx + 1}]:', ar_fix)}{RESET} {buffer[idx]}")
    new_line = input(f"{GREEN}{_fx('اكتب السطر الجديد (أو 0 / قف للإلغاء): ', ar_fix)}{RESET}")
    if new_line.strip() in ("0", "قف", "إلغاء", "الغاء"):
        print(f"{YELLOW}{_fx('تم إلغاء التعديل.', ar_fix)}{RESET}")
        return
    buffer[idx] = new_line
    print(f"{GREEN}{_fx(f'تم تحديث السطر [{idx + 1}] بنجاح.', ar_fix)}{RESET}")


ARABIC_KEYWORDS = [
    ("اطبع(...)", "print(...)", "طباعة نص أو متغير"),
    ("أدخل(...)", "input(...)", "استقبال مدخل من المستخدم"),
    ("إذا <شرط>:", "if <condition>:", "شرط أساسي"),
    ("وإلا_إذا <شرط>:", "elif <condition>:", "شرط بديل"),
    ("وإلا:", "else:", "في حال عدم تحقق الشروط"),
    ("لكل <س> في <مجموعة>:", "for <x> in <seq>:", "حلقة تكرار"),
    ("بينما <شرط>:", "while <condition>:", "حلقة شرطية"),
    ("دالة <اسم>(...):", "def <name>(...):", "تعريف دالة"),
    ("أرجع <قيمة>", "return <value>", "إرجاع نتيجة"),
    ("حاول: / عدا:", "try: / except:", "التقاط الأخطاء"),
    ("استورد <مكتبة>", "import <lib>", "استدعاء مكتبة"),
    ("نهاية", "(إغلاق المسافة)", "إنهاء الشرط أو الحلقة"),
    ("صحيح / خطأ / لاشيء", "True / False / None", "القيم المنطقية"),
]


def show_dictionary(ar_fix=None) -> None:
    print(f"\n{BOLD}{CYAN}{_fx('=== قاموس بايثون العربي (arpy) ===', ar_fix)}{RESET}")
    for ar, py, desc in ARABIC_KEYWORDS:
        print(f"  {GREEN}{_fx(ar, ar_fix)}{RESET}  <-  {CYAN}{py}{RESET}  ({_fx(desc, ar_fix)})")
    print()


TEMPLATES = {
    "1": ("آلة حاسبة بسيطة", [
        'أ = رقم(أدخل("الرقم الأول: "))',
        'ب = رقم(أدخل("الرقم الثاني: "))',
        'اطبع("المجموع:", أ + ب)',
        'اطبع("الضرب:", أ * ب)',
    ]),
    "2": ("جلب بيانات من رابط (API)", [
        "استورد urllib.request",
        "استورد json",
        'رابط = "https://api.github.com"',
        "استجابة = urllib.request.urlopen(رابط)",
        "بيانات = json.loads(استجابة.read().decode())",
        'اطبع("تم الاتصال بنجاح، عدد المفاتيح:", طول(بيانات))',
    ]),
    "3": ("قراءة وكتابة ملف نصي", [
        'ملف = افتح("notes.txt", "w", encoding="utf-8")',
        'ملف.write("مرحباً من مترجم ليبيا العربي\\n")',
        "ملف.close()",
        'اطبع("تم حفظ الملف notes.txt بنجاح")',
    ]),
    "4": ("بوت تيليجرام (يحتاج requests)", [
        "استورد requests",
        'توكن = "ضع_التوكن_هنا"',
        'معرف = "ضع_المعرف_هنا"',
        'رسالة = "أهلاً من arpy على Termux"',
        'رابط = f"https://api.telegram.org/bot{توكن}/sendMessage"',
        'requests.post(رابط, data={"chat_id": معرف, "text": رسالة})',
        'اطبع("تم إرسال الرسالة")',
    ]),
    "5": ("حلقة تكرار وشرط مع نهاية", [
        "لكل س في مدى(1, 6):",
        "إذا س % 2 == 0:",
        'اطبع(س, "زوجي")',
        "وإلا:",
        'اطبع(س, "فردي")',
        "نهاية",
        "نهاية",
    ]),
}


def templates_menu(buffer: list[str], choice: str = "", ar_fix=None) -> None:
    choice = choice.strip()
    if not choice:
        print(f"\n{BOLD}{CYAN}{_fx('=== قوالب arpy الجاهزة ===', ar_fix)}{RESET}")
        for k, (title, _) in TEMPLATES.items():
            print(f"  {GREEN}[{k}]{RESET} {_fx(title, ar_fix)}")
        choice = input(f"\n{YELLOW}{_fx('اختر رقم القالب (أو 0 / قف للإلغاء): ', ar_fix)}{RESET}").strip()
    if choice in ("", "0", "قف", "إلغاء", "الغاء"):
        print(f"{YELLOW}{_fx('تم الإلغاء.', ar_fix)}{RESET}")
        return
    if choice not in TEMPLATES:
        print(f"{RED}{_fx('رقم القالب غير صحيح.', ar_fix)}{RESET}")
        return
    if buffer:
        ans = input(f"{YELLOW}{_fx('سيتم استبدال السكربت الحالي بالقالب. متابعة؟ (نعم/قف): ', ar_fix)}{RESET}").strip()
        if ans not in ("نعم", "y", "yes", "ن"):
            print(f"{YELLOW}{_fx('تم الإلغاء.', ar_fix)}{RESET}")
            return
    title, lines = TEMPLATES[choice]
    buffer.clear()
    buffer.extend(lines)
    print(f"{GREEN}{_fx(f'تم تحميل قالب: {title}', ar_fix)}{RESET}")


STDLIB = getattr(sys, "stdlib_module_names", {
    "os", "sys", "time", "datetime", "math", "random", "socket", "json",
    "pathlib", "subprocess", "shutil", "re", "threading", "multiprocessing",
    "hashlib", "secrets", "base64", "urllib", "csv", "sqlite3", "ast",
    "tracemalloc", "importlib", "collections", "itertools", "functools",
})
AR_PIP = {"الطلبات": "requests", "تجميل_الويب": "beautifulsoup4", "بيلو": "pillow", "الصور": "pillow", "بانداس": "pandas", "نامباي": "numpy"}


def prepare_requirements(text: str, ar_fix=None) -> None:
    pkgs = set()
    for m in re.finditer(r"^\s*(?:import|from)\s+([a-zA-Z0-9_]+)", text, re.M):
        pkgs.add(m.group(1))
    for m in re.finditer(r"^\s*(?:استورد|من)\s+([^\s.]+)", text, re.M):
        pkgs.add(AR_PIP.get(m.group(1), m.group(1)))
    missing = sorted(p for p in pkgs if p not in STDLIB and importlib.util.find_spec(p) is None)
    if not missing:
        print(f"{GREEN}{_fx('جميع المكتبات المطلوبة مثبتة مسبقاً.', ar_fix)}{RESET}")
        return
    print(f"{CYAN}{_fx(f'جاري فحص حجم {len(missing)} مكتبة ناقصة لحماية الباقة...', ar_fix)}{RESET}")
    total = 0
    for p in missing:
        size = 0
        try:
            with urllib.request.urlopen(f"https://pypi.org/pypi/{p}/json", timeout=5) as r:
                urls = json.loads(r.read().decode()).get("urls", [])
                if urls:
                    size = int(urls[0].get("size", 0))
        except Exception:
            pass
        total += size
        lbl = f"{size/1024:.1f} KB" if 0 < size < 1048576 else (f"{size/1048576:.2f} MB" if size else "غير معروف")
        print(f"  - {YELLOW}{p}{RESET}: {lbl}")
    tot_lbl = f"{total/1024:.1f} KB" if 0 < total < 1048576 else (f"{total/1048576:.2f} MB" if total else "غير معروف")
    print(f"{BOLD}{_fx(f'الحجم الإجمالي التقديري: {tot_lbl}', ar_fix)}{RESET}")
    ans = input(f"{GREEN}{_fx('تثبيت المكتبات الناقصة الآن؟ (نعم/قف): ', ar_fix)}{RESET}").strip()
    if ans in ("نعم", "y", "yes", "ن"):
        subprocess.run([sys.executable, "-m", "pip", "install", *missing], check=False)
    else:
        print(f"{YELLOW}{_fx('تم إلغاء التثبيت حفاظاً على الباقة.', ar_fix)}{RESET}")


def copy_to_clipboard(text: str, ar_fix=None) -> None:
    if not text.strip():
        print(f"{YELLOW}{_fx('السكربت فارغ، لا يوجد شيء لنسخه.', ar_fix)}{RESET}")
        return
    if shutil.which("termux-clipboard-set") is None:
        print(f"{YELLOW}{_fx('لتفعيل النسخ نفذ: pkg install termux-api', ar_fix)}{RESET}")
        return
    proc = subprocess.run(["termux-clipboard-set"], input=text, text=True, check=False)
    msg = "تم نسخ السكربت إلى الحافظة بنجاح." if proc.returncode == 0 else "تعذر النسخ إلى الحافظة."
    print(f"{GREEN if proc.returncode == 0 else RED}{_fx(msg, ar_fix)}{RESET}")


def run_background(script_path: str, ar_fix=None) -> None:
    p = Path(script_path)
    if not p.exists():
        print(f"{RED}{_fx('الملف غير موجود:', ar_fix)} {script_path}{RESET}")
        return
    log_file = LOG_DIR / f"{p.stem}.log"
    with open(log_file, "a", encoding="utf-8") as lf:
        lf.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
        proc = subprocess.Popen([sys.executable, str(p)], stdout=lf, stderr=lf, start_new_session=True)
    print(f"{GREEN}{_fx(f'تم التشغيل في الخلفية (PID: {proc.pid})', ar_fix)}{RESET}")
    print(f"{CYAN}{_fx(f'لمتابعة المخرجات اكتب: سجل {p.stem}', ar_fix)}{RESET}")


def view_log(name: str, ar_fix=None) -> None:
    name = name.strip()
    if not name:
        logs = sorted(p.stem for p in LOG_DIR.glob("*.log"))
        print(f"{CYAN}{_fx('السجلات المتاحة:', ar_fix)}{RESET} {', '.join(logs) if logs else _fx('لا توجد سجلات', ar_fix)}")
        return
    lf = LOG_DIR / f"{name}.log"
    if not lf.exists():
        print(f"{RED}{_fx('لا يوجد سجل بهذا الاسم.', ar_fix)}{RESET}")
        return
    print(f"\n{BOLD}{CYAN}{_fx(f'=== آخر 30 سطر من سجل ({name}) ===', ar_fix)}{RESET}")
    for line in lf.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]:
        print(line)
    print()


def benchmark_script(py_code: str, ar_fix=None) -> None:
    if not py_code.strip():
        print(f"{YELLOW}{_fx('لا يوجد كود لقياس أدائه.', ar_fix)}{RESET}")
        return
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        exec(compile(py_code, "<arpy-benchmark>", "exec"), {"__name__": "__main__"})
        st = _fx("نجح التنفيذ", ar_fix)
    except Exception as e:
        st = f"{_fx('توقف بخطأ:', ar_fix)} {e}"
    dt = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"\n{BOLD}{CYAN}{_fx('=== تقرير الأداء ===', ar_fix)}{RESET}")
    print(f"  {_fx('الحالة:', ar_fix)} {st}")
    print(f"  {_fx('زمن التنفيذ:', ar_fix)} {dt * 1000:.2f} ms")
    print(f"  {_fx('أعلى استهلاك RAM:', ar_fix)} {peak / 1024:.2f} KB\n")


def redo_line(buffer: list[str], ar_fix=None) -> None:
    if not REDO_STACK:
        print(f"{YELLOW}{_fx('لا يوجد سطر محذوف لإعادته.', ar_fix)}{RESET}")
        return
    restored = REDO_STACK.pop()
    buffer.append(restored)
    print(f"{GREEN}{_fx('تمت إعادة السطر:', ar_fix)} {restored}{RESET}")


def open_file_to_buffer(filepath: str, buffer: list[str], ar_fix=None) -> None:
    p = Path(filepath).expanduser()
    if not p.exists():
        p_home = Path.home() / filepath
        if p_home.exists():
            p = p_home
        else:
            print(f"{RED}{_fx('الملف غير موجود:', ar_fix)} {filepath}{RESET}")
            return
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    buffer.clear()
    buffer.extend(lines)
    print(f"{GREEN}{_fx(f'تم فتح {p.name} ({len(lines)} سطر). اكتب 10 للعرض أو 18 للتعديل.', ar_fix)}{RESET}")


LIB_EXAMPLES = {
    "os": ("استورد os", 'اطبع(os.getcwd())'),
    "sys": ("استورد sys", 'اطبع(sys.version)'),
    "time": ("استورد time", 'time.sleep(1); اطبع("تم")'),
    "datetime": ("استورد datetime", 'اطبع(datetime.datetime.now())'),
    "math": ("استورد math", 'اطبع(math.sqrt(16))'),
    "random": ("استورد random", 'اطبع(random.randint(1, 10))'),
    "json": ("استورد json", 'اطبع(json.dumps({"اسم": "ليبيا"}, ensure_ascii=False))'),
    "re": ("استورد re", 'اطبع(re.findall(r"\\d+", "arpy 2026"))'),
    "hashlib": ("استورد hashlib", 'اطبع(hashlib.sha256(b"libya").hexdigest())'),
    "requests": ("استورد requests", 'اطبع(requests.get("https://api.github.com").status_code)'),
}


def get_lib_example(imp_name: str, ar_name: str) -> tuple[str, str]:
    if imp_name in LIB_EXAMPLES:
        return LIB_EXAMPLES[imp_name]
    return (f"استورد {imp_name}", f"اطبع(dir({imp_name})[:5])")



def self_audit_tool(ar_fix=None, transpile_fn=None) -> None:
    import ast, importlib.util, shutil
    print(f"\n{BOLD}{CYAN}{_fx('=== الفحص الشامل لسلامة أداة arpy ===', ar_fix)}{RESET}")
    issues = 0

    def _ok(msg):
        print(f"  {GREEN}{_fx('[سليم]', ar_fix)}{RESET} {_fx(msg, ar_fix)}")

    def _warn(msg):
        print(f"  {YELLOW}{_fx('[تنبيه]', ar_fix)}{RESET} {_fx(msg, ar_fix)}")

    def _err(msg):
        nonlocal issues
        issues += 1
        print(f"  {RED}{_fx('[خطأ/نقص]', ar_fix)}{RESET} {_fx(msg, ar_fix)}")

    # 1. فحص الملفات والصياغة البرمجية (AST)
    for fname in ("arpy.py", "arpy_addons.py"):
        fp = Path.home() / fname
        if not fp.exists():
            _err(f"الملف مفقود: {fname}")
            continue
        try:
            ast.parse(fp.read_text(encoding="utf-8"))
            _ok(f"صياغة {fname} سليمة بدون أخطاء نحوية")
        except SyntaxError as e:
            _err(f"خطأ نحوي في {fname} سطر {e.lineno}: {e.msg}")

    # 2. فحص التوصيلات الحيوية داخل arpy.py
    arpy_p = Path.home() / "arpy.py"
    if arpy_p.exists():
        txt = arpy_p.read_text(encoding="utf-8")
        if '{"__name__": "__main__"}' in txt:
            _ok("تشغيل __main__ مفعّل في run_arabic")
        else:
            _err("run_arabic لا يمرر __name__ == __main__")

        if "ar_fix(ol.lstrip())" in txt:
            _ok("تشكيل العربية مفعّل في أمر عرب")
        else:
            _warn("أمر عرب قد يعرض الحروف مقطعة (ينقصه ar_fix)")

        if "handle_addon_command" in txt and "resolve_menu_num" in txt:
            _ok("ربط الميزات الإضافية والترقيم مكتمل")
        else:
            _err("ربط الميزات الإضافية غير مكتمل في main")

    # 3. اختبار محرك الترجمة
    if transpile_fn:
        try:
            res = transpile_fn('اطبع("اختبار")').strip()
            if 'print("اختبار")' in res:
                _ok("محرك الترجمة العربي -> بايثون يعمل بدقة")
            else:
                _err(f"نتيجة ترجمة غير متوقعة: {res}")
        except Exception as e:
            _err(f"فشل اختبار الترجمة: {e}")

    # 4. فحص مكتبات وملحقات Termux
    for mod, desc in (("arabic_reshaper", "توصيل الحروف"), ("bidi", "اتجاه النص RTL")):
        if importlib.util.find_spec(mod):
            _ok(f"مكتبة {mod} ({desc}) متوفرة")
        else:
            _warn(f"مكتبة {mod} غير مثبتة (قد تتقطع الحروف)")

    if shutil.which("termux-clipboard-set"):
        _ok("أداة النسخ للحافظة (termux-api) متوفرة")
    else:
        _warn("termux-clipboard-set غير مثبتة (أمر 22 نسخ لن يعمل)")

    free_mb = shutil.disk_usage(Path.home()).free / (1024 * 1024)
    if free_mb > 100:
        _ok(f"المساحة الحرة كافية ({free_mb / 1024:.1f} GB)")
    else:
        _warn(f"المساحة الحرة منخفضة جداً ({free_mb:.0f} MB)")

    print("-" * 44)
    if issues == 0:
        print(f"{GREEN}{BOLD}{_fx('النتيجة: الأداة سليمة وجاهزة 100% بدون أخطاء.', ar_fix)}{RESET}\n")
    else:
        print(f"{RED}{BOLD}{_fx(f'النتيجة: تم اكتشاف {issues} مشكلة/نقص تحتاج إصلاح.', ar_fix)}{RESET}\n")


def smart_correct_buffer(buffer: list[str], ar_fix=None) -> None:
    if not buffer:
        print(f"{YELLOW}{_fx('المحرر فارغ، اكتب كوداً أولاً لتصحيحه.', ar_fix)}{RESET}")
        return

    ar_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    typo_map = {
        "اذا": "إذا",
        "إلا": "وإلا",
        "والا": "وإلا",
        "وإلا_اذا": "وإلا_إذا",
        "والا_اذا": "وإلا_إذا",
        "داله": "دالة",
        "ارجع": "أرجع",
        "نهايه": "نهاية",
        "خطا": "خطأ",
        "ادخل": "أدخل",
    }
    block_openers = ("إذا ", "إذا(", "لكل ", "بينما ", "دالة ", "صنف ", "حاول", "عدا")
    colon_heads = ("إذا ", "وإلا_إذا ", "لكل ", "بينما ", "دالة ", "صنف ")
    exact_colons = ("وإلا", "حاول", "عدا")

    changes = []
    fixed_lines = []
    open_blocks = 0

    for idx, orig in enumerate(buffer, 1):
        ind = orig[:len(orig) - len(orig.lstrip())]
        body = orig.lstrip()
        if not body:
            fixed_lines.append(orig)
            continue

        # حماية النصوص داخل علامات التنصيص
        strs = []
        tmp = re.sub(r'(["\'])(?:\\.|(?!\1).)*\1', lambda m: (strs.append(m.group(0)), f"__S{len(strs)-1}__")[1], body)

        # تصحيح أرقام وعلامات كيبورد الهاتف
        tmp = tmp.translate(ar_digits)
        tmp = tmp.replace("،", ",").replace("؛", ";").replace("﴿", "(").replace("﴾", ")")

        # تصحيح الأخطاء الإملائية في الأوامر
        for bad, good in typo_map.items():
            tmp = re.sub(rf"(?<!\w){bad}(?!\w)", good, tmp)

        # إغلاق الأقواس الناقصة في السطر
        diff_paren = tmp.count("(") - tmp.count(")")
        if diff_paren > 0:
            tmp += ")" * diff_paren
        diff_brack = tmp.count("[") - tmp.count("]")
        if diff_brack > 0:
            tmp += "]" * diff_brack

        # إضافة النقطتين ':' المفقودة في نهاية الشروط والحلقات والدوال
        t_strip = tmp.rstrip()
        if any(t_strip.startswith(h) for h in colon_heads) and not t_strip.endswith(":"):
            tmp = t_strip + ":"
        elif t_strip in exact_colons:
            tmp = t_strip + ":"

        # استعادة النصوص
        for i, s in enumerate(strs):
            tmp = tmp.replace(f"__S{i}__", s, 1)

        # إغلاق الدالة تلقائياً إذا جاءت اطبع مباشرة بعد أرجع
        if tmp.startswith("اطبع(") and open_blocks > 0 and fixed_lines and fixed_lines[-1].lstrip().startswith("أرجع"):
            fixed_lines.append("نهاية")
            open_blocks -= 1
            changes.append(f"سطر {idx}: إضافة (نهاية) لإغلاق الدالة قبل الطباعة")

        # حساب توازن البلوكات و"نهاية"
        if any(tmp.startswith(b) for b in ("إذا ", "إذا(", "لكل ", "بينما ", "دالة ", "صنف ", "حاول")):
            open_blocks += 1
        elif tmp.strip() == "نهاية":
            if open_blocks > 0:
                open_blocks -= 1
            else:
                changes.append(f"سطر {idx}: حذف (نهاية) زائدة")
                continue

        new_line = f"{ind}{tmp}"
        if new_line != orig:
            changes.append(f"سطر {idx}: تم تصحيح الصياغة")
        fixed_lines.append(new_line)

    while open_blocks > 0:
        fixed_lines.append("نهاية")
        open_blocks -= 1
        changes.append("إضافة (نهاية) ناقصة في آخر الكود")

    if not changes:
        print(f"{GREEN}{_fx('الكود سليم ومنسق تماماً، لا توجد أخطاء شائعة.', ar_fix)}{RESET}")
        return

    print(f"\n{BOLD}{CYAN}{_fx('=== تقرير المصحح الذكي ===', ar_fix)}{RESET}")
    for c in changes:
        print(f"  {YELLOW}• { _fx(c, ar_fix) }{RESET}")
    buffer.clear()
    buffer.extend(fixed_lines)
    print(f"{GREEN}{_fx('تم تطبيق التصحيحات! اكتب 10 للعرض أو 01 للتشغيل.', ar_fix)}{RESET}\n")


def backup_all_scripts(ar_fix=None) -> None:
    import zipfile
    ts = time.strftime("%Y%m%d_%H%M%S")
    zip_path = Path.home() / f"arpy_backup_{ts}.zip"
    count = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in (Path.home() / "arpy.py", Path.home() / "arpy_addons.py"):
            if f.exists():
                zf.write(f, f.name)
                count += 1
        for folder in (Path.home() / ".arpy_scripts", Path.home() / "arpy_scripts"):
            if folder.exists():
                for sf in folder.rglob("*"):
                    if sf.is_file():
                        zf.write(sf, f"scripts/{sf.name}")
                        count += 1
    kb = zip_path.stat().st_size / 1024
    print(f"{GREEN}{_fx(f'تم حفظ النسخة الاحتياطية ({count} ملفات، {kb:.1f} KB):', ar_fix)}{RESET}")
    print(f"  {CYAN}{zip_path}{RESET}")


def instant_convert_and_run(filepath: str, transpile_fn, ar_fix=None) -> None:
    p = Path(filepath.strip()).expanduser()
    if not p.exists():
        for cand in (Path.home() / filepath.strip(), Path.home() / ".arpy_scripts" / filepath.strip()):
            if cand.exists():
                p = cand
                break
        else:
            print(f"{RED}{_fx('الملف غير موجود:', ar_fix)} {filepath}{RESET}")
            return
    ar_code = p.read_text(encoding="utf-8", errors="replace")
    py_code = transpile_fn(ar_code) if transpile_fn else ar_code
    out_py = p.with_suffix(".py")
    out_py.write_text(py_code, encoding="utf-8")
    print(f"{GREEN}{_fx(f'تم التحويل إلى {out_py.name}، جاري التشغيل...', ar_fix)}{RESET}")
    subprocess.run([sys.executable, str(out_py)], check=False)


ERROR_LOG_FILE = LOG_DIR / "errors.log"


def log_arpy_error(err_text: str) -> None:
    try:
        with open(ERROR_LOG_FILE, "a", encoding="utf-8") as ef:
            ef.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {err_text}\n")
    except Exception:
        pass


def view_error_log(ar_fix=None) -> None:
    if not ERROR_LOG_FILE.exists():
        print(f"{GREEN}{_fx('سجل الأخطاء نظيف! لم تُسجّل أي أخطاء بعد.', ar_fix)}{RESET}")
        return
    lines = ERROR_LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"\n{BOLD}{CYAN}{_fx('=== آخر 20 خطأ مسجل ===', ar_fix)}{RESET}")
    for ln in lines[-20:]:
        print(f"  {RED}•{RESET} {_fx(ln, ar_fix)}")
    print()


def explain_line_arabic(buffer: list[str], arg: str, ar_fix=None) -> None:
    if not buffer:
        print(f"{YELLOW}{_fx('المحرر فارغ، اكتب كوداً أولاً لشرحه.', ar_fix)}{RESET}")
        return
    if not arg.strip().isdigit():
        print(f"{YELLOW}{_fx('الاستخدام: شرح <رقم_السطر> (مثال: شرح 1)', ar_fix)}{RESET}")
        return
    idx = int(arg.strip()) - 1
    if idx < 0 or idx >= len(buffer):
        print(f"{RED}{_fx(f'رقم السطر غير موجود (المتاح 1 إلى {len(buffer)}).', ar_fix)}{RESET}")
        return
    ln = buffer[idx].strip()
    print(f"\n{CYAN}{_fx(f'شرح السطر [{idx + 1}]:', ar_fix)}{RESET} {ln}")
    tips = []
    if ln.startswith(("استورد ", "import ", "من ", "from ")):
        tips.append("يستدعي مكتبة خارجية أو مدمجة لاستخدام أدواتها في السكربت.")
    if ln.startswith(("إذا ", "if ", "وإلا_إذا ", "elif ")):
        tips.append("يفحص شرطاً منطقياً؛ إذا تحقق ينفذ الأسطر التي تحته حتى كلمة نهاية.")
    if ln.startswith(("وإلا", "else")):
        tips.append("ينفذ هذا الجزء فقط إذا لم تتحقق الشروط السابقة.")
    if ln.startswith(("لكل ", "for ")):
        tips.append("حلقة تكرار تمر على العناصر واحداً تلو الآخر.")
    if ln.startswith(("بينما ", "while ")):
        tips.append("حلقة تكرار تستمر بالعمل ما دام الشرط صحيحاً.")
    if ln.startswith(("دالة ", "def ")):
        tips.append("يعرّف دالة جديدة (مهمة جاهزة يمكن استدعاؤها باسمها لاحقاً).")
    if ln.startswith(("أرجع ", "return ")):
        tips.append("يُرجع النتيجة النهائية من الدالة إلى المكان الذي استدعاها.")
    if ln == "نهاية":
        tips.append("يغلق كتلة الشرط أو الحلقة أو الدالة ويرجع المسافة البادئة للخارج.")
    if "اطبع(" in ln or "print(" in ln:
        tips.append("يعرض النص أو القيمة على الشاشة للمستخدم.")
    if "أدخل(" in ln or "ادخل(" in ln or "input(" in ln:
        tips.append("يتوقف وينتظر من المستخدم إدخال نص أو رقم من لوحة المفاتيح.")
    if "=" in ln and not any(op in ln for op in ("==", "!=", ">=", "<=")):
        tips.append("يحفظ قيمة في متغير بالذاكرة لاستخدامه لاحقاً.")
    if not tips:
        tips.append("سطر برمجي ينفذ تعليمة أو استدعاء دالة في بايثون.")
    for t in tips:
        print(f"  {GREEN}• {_fx(t, ar_fix)}{RESET}")
    print()


def create_venv(name: str, ar_fix=None) -> None:
    name = name.strip()
    if not name:
        print(f"{YELLOW}{_fx('الاستخدام: بيئة <اسم_المشروع>', ar_fix)}{RESET}")
        return
    venv_dir = Path.home() / ".arpy_venvs" / name
    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"{CYAN}{_fx(f'جاري إنشاء بيئة بايثون معزولة ({name})...', ar_fix)}{RESET}")
    res = subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=False)
    if res.returncode == 0:
        print(f"{GREEN}{_fx('تم إنشاء البيئة بنجاح! لتفعيلها في Termux اكتب:', ar_fix)}{RESET}")
        print(f"  {YELLOW}source {venv_dir}/bin/activate{RESET}\n")
    else:
        print(f"{RED}{_fx('تعذر إنشاء البيئة المعزولة.', ar_fix)}{RESET}")


def share_over_wifi(ar_fix=None) -> None:
    import http.server, socket, socketserver
    ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass
    port = 8080
    share_dir = Path.home() / ".arpy_scripts"
    if not share_dir.exists() or not any(share_dir.iterdir()):
        share_dir = Path.home()

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(share_dir), **kwargs)
        def log_message(self, format, *args):
            pass

    print(f"\n{GREEN}{_fx('تم تشغيل خادم المشاركة على الشبكة المحلية:', ar_fix)}{RESET}")
    print(f"  {BOLD}{CYAN}http://{ip}:{port}{RESET}")
    print(f"  {_fx('المجلد المشارك:', ar_fix)} {share_dir}")
    print(f"{YELLOW}{_fx('افتح الرابط في متصفح الكمبيوتر أو هاتف آخر، واضغط CTRL+C للإيقاف.', ar_fix)}{RESET}\n")
    try:
        with socketserver.TCPServer(("0.0.0.0", port), QuietHandler) as httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print(f"\n{YELLOW}{_fx('تم إيقاف خادم المشاركة.', ar_fix)}{RESET}\n")
    except OSError as e:
        print(f"{RED}{_fx(f'المنفذ {port} مشغول حالياً: {e}', ar_fix)}{RESET}")



def bot_generator(ar_fix=None) -> None:
    print(f"\n{CYAN}{BOLD}=== " + _fx("منشئ البوتات بدون IP", ar_fix) + f" ==={RESET}")
    opts = [
        ("1", "بوت تيليجرام عربي (Polling - يعمل على Termux بدون IP)"),
        ("2", "بوت إشعارات فورية ntfy.sh (بدون توكن أو حساب)"),
        ("3", "بوت ديسكورد Webhook (إرسال تقارير وتنبيهات بدون IP)"),
        ("4", "بوت سحابي GitHub Actions (يعمل والهاتف مغلق 24/7)"),
        ("5", "بوت مراقبة أخبار RSS تلقائي (بدون مكتبات خارجية)"),
    ]
    for k, v in opts:
        print(f"  {GREEN}{k}.{RESET} {YELLOW}{_fx(v, ar_fix)}{RESET}")
    ch = input(f"{CYAN}{_fx('اختر نوع البوت (1-5 أو 0 للإلغاء): ', ar_fix)}{RESET}").strip()
    if ch in ("0", "قف", ""):
        return
    if ch == "1":
        _telegram_bot_generator(ar_fix)
        return
    if ch == "2":
        topic = input(f"{GREEN}{_fx('اسم القناة السرية في ntfy (مثال: libya_my_alerts): ', ar_fix)}{RESET}").strip() or "libya_alerts_demo"
        fname = input(f"{GREEN}{_fx('اسم ملف الحفظ (مثال: ntfy_bot.py): ', ar_fix)}{RESET}").strip() or "ntfy_bot.py"
        code = f"""#!/usr/bin/env python3
import urllib.request

TOPIC = {topic!r}

def send_alert(title: str, message: str):
    req = urllib.request.Request(
        f"https://ntfy.sh/{{TOPIC}}",
        data=message.encode("utf-8"),
        headers={{"Title": title.encode("utf-8"), "Priority": "high"}},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        print("تم الإرسال:", r.status)

if __name__ == "__main__":
    send_alert("تنبيه من Termux", "البوت يعمل بنجاح بدون IP!")
"""
        Path(fname).write_text(code, encoding="utf-8")
        print(f"{GREEN}{_fx(f'تم إنشاء {fname}. اشترك في القناة {topic} عبر تطبيق ntfy أو المتصفح.', ar_fix)}{RESET}")
        return
    if ch == "3":
        wh = input(f"{GREEN}{_fx('رابط Discord Webhook: ', ar_fix)}{RESET}").strip() or "https://discord.com/api/webhooks/PUT_ID/PUT_TOKEN"
        fname = input(f"{GREEN}{_fx('اسم ملف الحفظ (مثال: discord_bot.py): ', ar_fix)}{RESET}").strip() or "discord_bot.py"
        code = f"""#!/usr/bin/env python3
import json, urllib.request

WEBHOOK_URL = {wh!r}

def send_discord(text: str):
    payload = json.dumps({{"content": text, "username": "LIBYA Bot"}}).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=payload,
        headers={{"Content-Type": "application/json", "User-Agent": "LIBYA-Bot/1.0"}},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        print("تم الإرسال:", r.status)

if __name__ == "__main__":
    send_discord("مرحباً من بوت بايثون العربي بدون سيرفر!")
"""
        Path(fname).write_text(code, encoding="utf-8")
        print(f"{GREEN}{_fx(f'تم إنشاء {fname} بنجاح.', ar_fix)}{RESET}")
        return
    if ch == "4":
        folder = input(f"{GREEN}{_fx('اسم مجلد المشروع السحابي (مثال: cloud_bot): ', ar_fix)}{RESET}").strip() or "cloud_bot"
        target_url = input(f"{GREEN}{_fx('رابط الموقع/API للمراقبة (مثال: https://example.com): ', ar_fix)}{RESET}").strip() or "https://example.com"
        topic = input(f"{GREEN}{_fx('قناة ntfy للتنبيهات (مثال: libya_cloud_99): ', ar_fix)}{RESET}").strip() or "libya_cloud_99"
        p = Path(folder)
        wf = p / ".github" / "workflows"
        wf.mkdir(parents=True, exist_ok=True)
        (p / "bot.py").write_text(f"""#!/usr/bin/env python3
import urllib.request

URL = {target_url!r}
NTFY_TOPIC = {topic!r}

def notify(msg: str):
    req = urllib.request.Request(f"https://ntfy.sh/{{NTFY_TOPIC}}", data=msg.encode("utf-8"), method="POST")
    urllib.request.urlopen(req, timeout=15)

try:
    req = urllib.request.Request(URL, headers={{"User-Agent": "Mozilla/5.0"}})
    with urllib.request.urlopen(req, timeout=20) as r:
        print("Status:", r.status)
except Exception as e:
    notify(f"تنبيه: تعذر الوصول إلى {{URL}} - {{e}}")
""", encoding="utf-8")
        (wf / "bot.yml").write_text("""name: Cloud Bot
on:
  schedule:
    - cron: '*/30 * * * *'
  workflow_dispatch:
jobs:
  run-bot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: python3 bot.py
""", encoding="utf-8")
        (p / "README_AR.txt").write_text(
            "1. أنشئ مستودعاً جديداً على GitHub.\n"
            "2. ارفع محتويات هذا المجلد (مع مجلد .github المخفي).\n"
            "3. سيعمل البوت تلقائياً كل 30 دقيقة مجاناً حتى لو كان هاتفك مغلقاً.\n",
            encoding="utf-8",
        )
        print(f"{GREEN}{_fx(f'تم تجهيز المشروع السحابي داخل المجلد: {folder}', ar_fix)}{RESET}")
        return
    if ch == "5":
        rss_url = input(f"{GREEN}{_fx('رابط خلاصة RSS: ', ar_fix)}{RESET}").strip() or "https://hnrss.org/frontpage"
        topic = input(f"{GREEN}{_fx('قناة ntfy (اتركه فارغاً للطباعة فقط): ', ar_fix)}{RESET}").strip()
        fname = input(f"{GREEN}{_fx('اسم ملف الحفظ (مثال: rss_bot.py): ', ar_fix)}{RESET}").strip() or "rss_bot.py"
        code = f"""#!/usr/bin/env python3
import time, urllib.request, xml.etree.ElementTree as ET

RSS_URL = {rss_url!r}
NTFY_TOPIC = {topic!r}
SEEN = set()

def check_feed():
    req = urllib.request.Request(RSS_URL, headers={{"User-Agent": "Mozilla/5.0"}})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    for item in root.findall(".//item")[:5]:
        title = item.findtext("title", "")
        link = item.findtext("link", "")
        if link and link not in SEEN:
            SEEN.add(link)
            msg = f"{{title}}\n{{link}}"
            print(msg)
            if NTFY_TOPIC:
                nreq = urllib.request.Request(f"https://ntfy.sh/{{NTFY_TOPIC}}", data=msg.encode("utf-8"), method="POST")
                urllib.request.urlopen(nreq, timeout=15)

if __name__ == "__main__":
    while True:
        try:
            check_feed()
        except Exception as e:
            print("خطأ:", e)
        time.sleep(300)
"""
        Path(fname).write_text(code, encoding="utf-8")
        print(f"{GREEN}{_fx(f'تم إنشاء {fname} بنجاح.', ar_fix)}{RESET}")
        return
    print(f"{YELLOW}{_fx('خيار غير معروف.', ar_fix)}{RESET}")


def _telegram_bot_generator(ar_fix=None) -> None:
    print(f"\n{BOLD}{CYAN}{_fx('=== منشئ بوت تيليجرام السريع (بدون مكتبات خارجية) ===', ar_fix)}{RESET}")
    token = input(f"{GREEN}{_fx('أدخل توكن البوت (أو 0 / قف للإلغاء): ', ar_fix)}{RESET}").strip()
    if token in ("", "0", "قف"):
        print(f"{YELLOW}{_fx('تم الإلغاء.', ar_fix)}{RESET}")
        return
    welcome = input(f"{GREEN}{_fx('رسالة الترحيب عند /start (Enter للافتراضي): ', ar_fix)}{RESET}").strip() or "أهلاً بك! هذا البوت يعمل عبر أداة ليبيا arpy."
    fname = input(f"{GREEN}{_fx('اسم ملف الحفظ (مثال: mybot.py): ', ar_fix)}{RESET}").strip() or "mybot.py"
    if not fname.endswith(".py"):
        fname += ".py"
    out_p = Path.home() / fname
    bot_code = f"""#!/usr/bin/env python3
import json, time, urllib.parse, urllib.request

TOKEN = {token!r}
API = f"https://api.telegram.org/bot{{TOKEN}}"

def send(chat_id, text):
    data = urllib.parse.urlencode({{"chat_id": chat_id, "text": text}}).encode()
    urllib.request.urlopen(f"{{API}}/sendMessage", data=data, timeout=10)

offset = 0
print("Bot is running...")
while True:
    try:
        url = f"{{API}}/getUpdates?timeout=25&offset={{offset}}"
        with urllib.request.urlopen(url, timeout=30) as r:
            updates = json.loads(r.read().decode()).get("result", [])
        for u in updates:
            offset = u["update_id"] + 1
            msg = u.get("message", {{}})
            cid = msg.get("chat", {{}}).get("id")
            txt = msg.get("text", "")
            if not cid:
                continue
            if txt == "/start":
                send(cid, {welcome!r})
            elif txt == "/help":
                send(cid, "الأوامر المتاحة: /start , /help")
            else:
                send(cid, f"وصلت رسالتك: {{txt}}")
    except Exception:
        time.sleep(3)
"""
    out_p.write_text(bot_code, encoding="utf-8")
    print(f"{GREEN}{_fx(f'تم إنشاء البوت في: {out_p}', ar_fix)}{RESET}")
    print(f"{CYAN}{_fx(f'لتشغيله في الخلفية اكتب: 23 ثم {out_p.name}', ar_fix)}{RESET}\n")


def obfuscate_script(filepath: str, transpile_fn=None, ar_fix=None) -> None:
    import base64, zlib
    p = Path(filepath.strip()).expanduser()
    if not p.exists():
        p = Path.home() / filepath.strip()
    if not p.exists():
        print(f"{RED}{_fx('الملف غير موجود:', ar_fix)} {filepath}{RESET}")
        return
    raw = p.read_text(encoding="utf-8", errors="replace")
    if p.suffix == ".arpy" and transpile_fn:
        raw = transpile_fn(raw)
    payload = base64.b64encode(zlib.compress(raw.encode("utf-8"), 9)).decode("ascii")
    out_p = p.with_name(f"{p.stem}_protected.py")
    out_p.write_text(
        f"# Protected by arpy (Libya)\nimport base64, zlib\nexec(zlib.decompress(base64.b64decode({payload!r})).decode('utf-8'))\n",
        encoding="utf-8",
    )
    print(f"{GREEN}{_fx(f'تم تشفير وحماية الكود في: {out_p.name}', ar_fix)}{RESET}")


def schedule_script(arg: str, ar_fix=None) -> None:
    parts = arg.strip().split(maxsplit=1)
    if len(parts) < 2 or not parts[0].isdigit():
        print(f"{YELLOW}{_fx('الاستخدام: جدولة <دقائق> <ملف.py> (مثال: جدولة 10 bot.py)', ar_fix)}{RESET}")
        return
    mins = max(1, int(parts[0]))
    fp = Path(parts[1].strip()).expanduser()
    if not fp.exists():
        fp = Path.home() / parts[1].strip()
    if not fp.exists():
        print(f"{RED}{_fx('الملف غير موجود:', ar_fix)} {parts[1]}{RESET}")
        return
    log_name = f"{fp.stem}_sched"
    log_file = LOG_DIR / f"{log_name}.log"
    runner = (
        f"import subprocess, sys, time\n"
        f"while True:\n"
        f"    with open({str(log_file)!r}, 'a', encoding='utf-8') as f:\n"
        f"        f.write(f'\\n=== {{time.strftime(\"%Y-%m-%d %H:%M:%S\")}} ===\\n')\n"
        f"        subprocess.run([sys.executable, {str(fp)!r}], stdout=f, stderr=f)\n"
        f"    time.sleep({mins * 60})\n"
    )
    proc = subprocess.Popen([sys.executable, "-c", runner], start_new_session=True)
    print(f"{GREEN}{_fx(f'تمت جدولة {fp.name} كل {mins} دقيقة (PID: {proc.pid})', ar_fix)}{RESET}")
    print(f"{CYAN}{_fx(f'لمتابعة السجل اكتب: سجل {log_name}', ar_fix)}{RESET}")


def run_with_telegram_notify(filepath: str, ar_fix=None) -> None:
    import urllib.parse
    fp = Path(filepath.strip()).expanduser()
    if not fp.exists():
        fp = Path.home() / filepath.strip()
    if not fp.exists():
        print(f"{RED}{_fx('الملف غير موجود:', ar_fix)} {filepath}{RESET}")
        return
    cfg_p = Path.home() / ".arpy_tg.json"
    cfg = json.loads(cfg_p.read_text(encoding="utf-8")) if cfg_p.exists() else {}
    token = cfg.get("token") or input(f"{GREEN}{_fx('أدخل توكن بوت الإشعارات: ', ar_fix)}{RESET}").strip()
    chat_id = cfg.get("chat_id") or input(f"{GREEN}{_fx('أدخل Chat ID الخاص بك: ', ar_fix)}{RESET}").strip()
    if token and chat_id:
        cfg_p.write_text(json.dumps({"token": token, "chat_id": chat_id}), encoding="utf-8")
    print(f"{CYAN}{_fx(f'جاري تشغيل {fp.name} وإرسال إشعار عند الانتهاء...', ar_fix)}{RESET}")
    t0 = time.perf_counter()
    res = subprocess.run([sys.executable, str(fp)], check=False)
    dt = time.perf_counter() - t0
    status_msg = f"✅ انتهى السكربت ({fp.name}) بنجاح خلال {dt:.1f} ثانية." if res.returncode == 0 else f"❌ توقف السكربت ({fp.name}) برمز خطأ {res.returncode} بعد {dt:.1f} ثانية."
    print(f"{GREEN if res.returncode == 0 else RED}{_fx(status_msg, ar_fix)}{RESET}")
    if token and chat_id:
        try:
            data = urllib.parse.urlencode({"chat_id": chat_id, "text": status_msg}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=10)
            print(f"{CYAN}{_fx('تم إرسال الإشعار إلى تيليجرام.', ar_fix)}{RESET}")
        except Exception as e:
            print(f"{YELLOW}{_fx(f'تعذر إرسال الإشعار: {e}', ar_fix)}{RESET}")


def diff_files(arg: str, ar_fix=None) -> None:
    import difflib
    parts = arg.strip().split()
    if len(parts) < 2:
        print(f"{YELLOW}{_fx('الاستخدام: قارن <ملف1> <ملف2>', ar_fix)}{RESET}")
        return
    p1, p2 = Path(parts[0]).expanduser(), Path(parts[1]).expanduser()
    if not p1.exists(): p1 = Path.home() / parts[0]
    if not p2.exists(): p2 = Path.home() / parts[1]
    if not p1.exists() or not p2.exists():
        print(f"{RED}{_fx('أحد الملفين غير موجود.', ar_fix)}{RESET}")
        return
    l1 = p1.read_text(encoding="utf-8", errors="replace").splitlines()
    l2 = p2.read_text(encoding="utf-8", errors="replace").splitlines()
    diff = list(difflib.unified_diff(l1, l2, fromfile=p1.name, tofile=p2.name, lineterm=""))
    if not diff:
        print(f"{GREEN}{_fx('الملفان متطابقان تماماً.', ar_fix)}{RESET}")
        return
    print(f"\n{BOLD}{CYAN}{_fx(f'=== الفروقات بين {p1.name} و {p2.name} ===', ar_fix)}{RESET}")
    for line in diff:
        if line.startswith("+") and not line.startswith("+++"):
            print(f"{GREEN}{line}{RESET}")
        elif line.startswith("-") and not line.startswith("---"):
            print(f"{RED}{line}{RESET}")
        elif line.startswith("@@"):
            print(f"{CYAN}{line}{RESET}")
        else:
            print(line)
    print()

def show_full_guide(ar_fix=None) -> None:
    sections = [
        (
            "القسم 1/5: ما هي أداة ليبيا (arpy) وكيف تبدأ؟",
            [
                "أداة ليبيا (arpy) هي مترجم بايثون عربي متكامل يعمل داخل Termux على أندرويد، مصمم لتكتب وتشغّل سكربتات بايثون بالعربية بدون الحاجة لإنترنت دائم.",
                "• كيف تكتب وتنفذ أول برنامج:",
                "  1) اكتب أوامر بايثون بالعربية سطراً بسطر في الشاشة الرئيسية.",
                "  2) اكتب (01) أو (نفذ) لترجمة الكود وتشغيله فوراً.",
                "  3) اكتب (02) أو (اعرض) لمشاهدة كود بايثون الإنجليزي المترجم بالألوان.",
                "  4) اكتب (03) أو (مسح) لتفريغ المحرر والبدء من جديد.",
            ],
        ),
        (
            "القسم 2/5: قواعد الكتابة بالعربية وكلمة (نهاية)",
            [
                "• الطباعة والإدخال: اطبع(...) للطباعة | أدخل(...) لأخذ مدخل من المستخدم | رقم(...) و نص(...) للتحويل.",
                "• الشروط والحلقات: إذا <شرط>: | وإلا_إذا <شرط>: | وإلا: | لكل <س> في <مجموعة>: | بينما <شرط>:",
                "• الدوال والأخطاء: دالة <اسم>(...): | أرجع <قيمة> | حاول: | عدا: | استورد <مكتبة>",
                "• أهمية كلمة (نهاية): اكتب (نهاية) في سطر مستقل لإغلاق أي شرط أو حلقة أو دالة، وستضبط الأداة المسافات البادئة تلقائياً.",
                "• كيبورد الهاتف: الأداة تحوّل تلقائياً الفاصلة (،) والأرقام العربية (٠١٢٣) والأقواس، أو استخدم (30. مصحح_ذكي) لإصلاح أي خطأ إملائي أو نقص نقطتين (:).",
            ],
        ),
        (
            "القسم 3/5: أوامر التحرير والحفظ والتشغيل المتقدم",
            [
                "• التعديل: (09) تراجع يحذف آخر سطر | (26) إعادة يسترجع آخر سطر محذوف | (10) اسطر يعرض الأسطر مرقّمة | (18) عدل <رقم> يعدّل سطراً محدداً.",
                "• الحفظ والملفات: (04) احفظ <اسم> | (05) شغل <اسم> | (06) ملفاتي | (07) صدر <اسم> يحفظ ملف .py | (28) افتح <ملف> يفتح ملفاً في المحرر | (32) تحويل_فوري <ملف> يحوّل ويشغّل فوراً | (31) نسخ_احتياطي يضغط كل ملفاتك في zip.",
                "• القوالب والنسخ والخلفية: (19) قاموس يعرض الكلمات المفتاحية | (20) قوالب يعطيك أكواداً جاهزة | (22) نسخ ينسخ للحافظة | (23) خلفية <ملف.py> يشغّل بالخلفية | (24) سجل يقرأ المخرجات | (25) أداء يقيس السرعة والرام | (27) تنظيف ينظف الشاشة مع بقاء كودك.",
            ],
        ),
        (
            "القسم 4/5: الترجمة العكسية والأمان والتشخيص والمبتدئين",
            [
                "• (12) عرب: يترجم كود بايثون إنجليزي إلى العربية من ملف (عرب file.py) أو باللصق المباشر (اضغط Enter ثم ألصق الكود واكتب تم)، ويمكنك تحميله للمحرر فوراً.",
                "• (13) افحص <ملف>: يكشف الأوامر الخبيثة أو النقص في السكربت قبل تشغيله.",
                "• (14) خصص <ملف>: يستخرج الروابط وأرقام الهواتف لتستبدلها بقيمك بسهولة.",
                "• (30) مصحح_ذكي: يصحح الإملاء، الأقواس، النقطتين (:)، ويوازن كلمات (نهاية) تلقائياً.",
                "• (33) شرح <رقم>: يشرح أي سطر في كودك بالعربية خطوة بخطوة للمبتدئين.",
                "• (34) بيئة <اسم>: ينشئ بيئة بايثون معزولة | (35) مشاركة_واي_فاي: يشارك ملفاتك عبر المتصفح | (36) سجل_الأخطاء: يعرض الأخطاء السابقة | (29) فحص_شامل: يفحص سلامة الأداة | (11) تشخيص و (08) نت: لفحص النظام والإنترنت.",
                "• الأتمتة المتقدمة: (37) منشئ_بوت يبني بوت تيليجرام كامل | (38) تشفير_كود <ملف> يحمي كودك قبل النشر | (39) جدولة <دقائق> <ملف> يشغّل دورياً | (40) إشعار_انتهاء <ملف> يرسل تنبيه تيليجرام عند الانتهاء | (41) قارن <ملف1> <ملف2> يكشف الفروقات بالألوان.",
            ],
        ),
        (
            "القسم 5/5: موسوعة الـ 400 مكتبة والاختصارات السريعة",
            [
                "• (15) دليل: يتصفح أشهر 400 مكتبة بايثون | (دليل مدمجة): يعرض المكتبات التي تعمل بدون إنترنت | (دليل مثبتة): يعرض المثبتة على هاتفك | (دليل <كلمة>): للبحث.",
                "• اختصار النقطة (.رقم): اكتب (.1) أو (.150) لفتح تفاصيل المكتبة ومثالها العربي السريع وتثبيتها مباشرة.",
                "• حماية الباقة: (16) ثبت <اسم> يعرض الحجم ويطلب تأكيدك | (21) تجهيز [ملف] يفحص كل المكتبات الناقصة ويحسب حجمها الإجمالي قبل التثبيت.",
                "• اختصارات سريعة: (000) يفتح هذا الدليل الشامل | (00) يعيد تشغيل آخر أمر | (0) أو (قف) يلغي أي أمر ويعيدك للقائمة | (17) خروج يغلق الأداة.",
            ],
        ),
    ]

    for i, (title, bullets) in enumerate(sections, 1):
        print(f"\n{BOLD}{CYAN}{_fx(f'=== {title} ===', ar_fix)}{RESET}")
        for b in bullets:
            print(f"  {YELLOW}{_fx(b, ar_fix)}{RESET}")
        if i < len(sections):
            ans = input(f"\n{GREEN}{_fx('اضغط Enter للقسم التالي (أو 0 / قف للخروج): ', ar_fix)}{RESET}").strip()
            if ans in ("0", "قف", "ق", "خروج"):
                break
    print()

def get_addons_help(ar_fix=None) -> str:
    items = [
        ("18", "عدل <رقم>", "تعديل سطر محدد في السكربت الحالي"),
        ("19", "قاموس", "عرض الكلمات المفتاحية ومقابلها في بايثون"),
        ("20", "قوالب [رقم]", "تحميل قالب كود عربي جاهز"),
        ("21", "تجهيز [ملف]", "فحص كل المكتبات الناقصة وحجمها قبل التثبيت"),
        ("22", "نسخ", "نسخ السكربت الحالي إلى حافظة الهاتف"),
        ("23", "خلفية <ملف.py>", "تشغيل سكربت في الخلفية وحفظ المخرجات"),
        ("24", "سجل [اسم]", "عرض سجل التشغيل في الخلفية"),
        ("25", "أداء", "قياس سرعة التنفيذ واستهلاك الرام"),
        ("26", "إعادة", "استرجاع آخر سطر تم حذفه بـ تراجع"),
        ("27", "تنظيف", "تنظيف الشاشة مع إبقاء السكربت الحالي"),
        ("28", "افتح <ملف>", "فتح ملف من الهاتف للتعديل في المحرر"),
        ("29", "فحص_شامل", "فحص شامل لسلامة الأداة واكتشاف النقص والأخطاء"),
        ("30", "مصحح_ذكي", "تصحيح الإملاء والأقواس والنقطتين ونهاية تلقائياً"),
        ("31", "نسخ_احتياطي", "ضغط السكربتات وملفات الأداة في ملف zip"),
        ("32", "تحويل_فوري <ملف>", "تحويل ملف عربي إلى .py وتشغيله فوراً"),
        ("33", "شرح <رقم>", "شرح أي سطر في السكربت بالعربية للمبتدئين"),
        ("34", "بيئة <اسم>", "إنشاء بيئة بايثون معزولة (venv) لمشروعك"),
        ("35", "مشاركة_واي_فاي", "مشاركة ملفاتك مع الكمبيوتر عبر الواي فاي"),
        ("36", "سجل_الأخطاء", "عرض سجل الأخطاء السابقة والحلول"),
        ("37", "منشئ_بوت", "توليد بوتات بدون IP (تيليجرام/ديسكورد/ntfy/سحابي)"),
        ("38", "تشفير_كود <ملف>", "تشفير وحماية الكود قبل مشاركته"),
        ("39", "جدولة <دقائق> <ملف>", "تشغيل سكربت تلقائياً كل فترة زمنية"),
        ("40", "إشعار_انتهاء <ملف>", "إرسال إشعار تيليجرام عند انتهاء السكربت"),
        ("41", "قارن <ملف1> <ملف2>", "مقارنة ملفين وعرض الفروقات بالألوان"),
        ("42", "تثبيت_أمر <ملف>", "تحويل السكربت لأمر Termux"),
        ("43", "روابط_السكربت <ملف>", "كشف روابط ومنافذ السكربت"),
        ("44", "بحث_نت <كلمة>", "البحث الحي في PyPI"),
        ("45", "اختبار_تلقائي <ملف>", "اختبار السكربت بمدخلات تلقائية"),
        ("46", "ماكرو [بدء|ايقاف|تشغيل]", "مسجل الخطوات"),
        ("47", "تتبع <ملف>", "تتبع المتغيرات سطراً بسطر"),
        ("48", "ابحث_في_ملفاتي <كلمة>", "البحث داخل سكربتاتك"),
        ("49", "وثق <ملف>", "توثيق السكربت تلقائياً"),
        ("50", "نظف_كود <ملف>", "تنظيف وتنسيق الكود"),
        ("51", "احصائياتي", "إحصائيات استخدامك"),
        ("52", "مراقب_موقع <رابط>", "فحص حالة موقع أو API والتنبيه عند التغيير"),
        ("53", "مشاركة_ملف <ملف>", "رفع ملف مؤقت وإعطاء رابط تنزيل مباشر"),
        ("54", "محلل_أخطاء <ملف>", "تشغيل السكربت وشرح الأخطاء بالعربية"),
        ("55", "واجهة_ويب <ملف>", "تحويل السكربت لأداة ويب تفاعلية"),
        ("56", "مشروع_جديد <اسم>", "إنشاء هيكل مشروع بايثون احترافي"),
        ("57", "اختبار_API <رابط>", "إرسال طلبات HTTP/JSON وقياس السرعة"),
        ("58", "استخراج_بيانات <رابط>", "سحب الروابط أو الجداول إلى JSON/CSV"),
        ("59", "مدير_المهام", "عرض وإيقاف البوتات والسكربتات الشغالة"),
        ("60", "فحص_الأسرار <مسار>", "كشف التوكنات والمفاتيح المنسية قبل النشر"),
        ("61", "تصدير_متطلبات <ملف>", "توليد requirements.txt بالإصدارات الفعلية"),
    ]
    out = [f"{CYAN}{n}{RESET}. {GREEN}{_fx(c, ar_fix)}{RESET} - {YELLOW}{BOLD}{_fx(d, ar_fix)}{RESET}" for n, c, d in items]
    out.append(f"{CYAN}{_fx('اختصارات: 000 = تعريف شامل | 00 = إعادة آخر أمر | .رقم = مكتبة | 0 / قف = إلغاء', ar_fix)}{RESET}")
    return "\n".join(out)


def handle_addon_command(cmd: str, buffer: list[str], transpile_fn=None, ar_fix=None, banner_fn=None) -> bool:
    parts = cmd.strip().split(maxsplit=1)
    if not parts:
        return False
    op, arg = parts[0], (parts[1].strip() if len(parts) > 1 else "")
    if op == "عدل":
        edit_line(buffer, arg, ar_fix); return True
    if op == "قاموس":
        show_dictionary(ar_fix); return True
    if op in ("سكربتات", "سكربتات_جاهزة"):
        from arpy_scripts import scripts_menu
        scripts_menu(buffer, arg, ar_fix); return True
    if op in ("قوالب", "قالب"):
        templates_menu(buffer, arg, ar_fix); return True
    if op == "تجهيز":
        txt = Path(arg).read_text(encoding="utf-8", errors="replace") if (arg and Path(arg).exists()) else "\n".join(buffer)
        prepare_requirements(txt, ar_fix); return True
    if op == "نسخ":
        copy_to_clipboard("\n".join(buffer), ar_fix); return True
    if op == "خلفية":
        run_background(arg, ar_fix) if arg else print(f"{YELLOW}{_fx('الاستخدام: خلفية <ملف.py>', ar_fix)}{RESET}"); return True
    if op == "سجل":
        view_log(arg, ar_fix); return True
    if op in ("أداء", "مؤقت"):
        raw = "\n".join(buffer)
        benchmark_script(transpile_fn(raw) if transpile_fn else raw, ar_fix); return True
    if op in ("إعادة", "اعادة"):
        redo_line(buffer, ar_fix); return True
    if op == "تنظيف":
        if banner_fn:
            banner_fn()
        print(f"{GREEN}{_fx(f'تم تنظيف الشاشة (السكربت محفوظ: {len(buffer)} أسطر).', ar_fix)}{RESET}")
        return True
    if op in ("فحص_شامل", "فحص_الأداة"):
        self_audit_tool(ar_fix, transpile_fn); return True
    if op in ("مصحح_ذكي", "صحح"):
        smart_correct_buffer(buffer, ar_fix); return True
    if op in ("نسخ_احتياطي", "نسخة"):
        backup_all_scripts(ar_fix); return True
    if op == "تحويل_فوري":
        instant_convert_and_run(arg, transpile_fn, ar_fix) if arg else print(f"{YELLOW}{_fx('الاستخدام: تحويل_فوري <ملف>', ar_fix)}{RESET}"); return True
    if op in ("تعريف", "دليل_شامل", "عن_الأداة"):
        show_full_guide(ar_fix); return True
    if op == "شرح":
        explain_line_arabic(buffer, arg, ar_fix); return True
    if op in ("بيئة", "بيئه"):
        create_venv(arg, ar_fix); return True
    if op in ("مشاركة_واي_فاي", "مشاركة"):
        share_over_wifi(ar_fix); return True
    if op in ("سجل_الأخطاء", "سجل_الاخطاء", "الاخطاء"):
        view_error_log(ar_fix); return True
    if op == "منشئ_بوت":
        bot_generator(ar_fix); return True
    if op == "تشفير_كود":
        obfuscate_script(arg, transpile_fn, ar_fix) if arg else print(f"{YELLOW}{_fx('الاستخدام: تشفير_كود <ملف>', ar_fix)}{RESET}"); return True
    if op in ("جدولة", "جدوله"):
        schedule_script(arg, ar_fix); return True
    if op in ("إشعار_انتهاء", "اشعار_انتهاء"):
        run_with_telegram_notify(arg, ar_fix) if arg else print(f"{YELLOW}{_fx('الاستخدام: إشعار_انتهاء <ملف.py>', ar_fix)}{RESET}"); return True
    if op == "قارن":
        diff_files(arg, ar_fix); return True
    if op == "افتح":
        open_file_to_buffer(arg, buffer, ar_fix) if arg else print(f"{YELLOW}{_fx('الاستخدام: افتح <اسم_الملف>', ar_fix)}{RESET}")
        return True
    return False
