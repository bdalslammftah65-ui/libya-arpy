# -*- coding: utf-8 -*-
# arpy-fix: tests v2
import ast, importlib, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))  # نختبر ملفات هذا المجلد وليس نسخة أخرى في HOME
import arpy, arpy_scripts
from arpy_scripts import render_script

TQ = '"' * 3


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def test_transpiler():
    T = arpy.transpile
    check("import math" in T("استورد math"), "استورد")
    ns = {}
    arpy.run_arabic("س = 7 * 6\nاطبع(س)", ns=ns)
    check(ns.get("س") == 42, "فشل التنفيذ العربي")
    out = T("x = " + TQ + "\nاذا من في\n" + TQ + "\nاطبع(x)")
    check("اذا من في" in out and "if from in" not in out, "نص ثلاثي متعدد الأسطر يُترجم خطأً")
    check("len([1,2])" in T('اطبع(f"{طول([1,2])}")'), "تعبير داخل f-string لا يُترجم")
    out = T("اذا صح:\n# ملاحظة:\nاطبع(1)\nنهاية\nاطبع(2)")
    ast.parse(out)
    check(out.splitlines()[-1] == "print(2)", "تعليق ينتهي بنقطتين يفسد المسافات")
    out = T("اذا صح:\nexception_count = 1\nنهاية")
    ast.parse(out)
    check(out.splitlines()[1].startswith("    exception_count"), "متغير يبدأ بـ except يفسد المسافات")
    check(arpy._auto_fix_kw("عدد_الطلاب = 5\nاطبع(عدد_الطلاب)")[0] is None, "التصحيح التلقائي يعبث بأسماء المستخدم")
    check(arpy._auto_fix_kw('اطبع("مرحبا بكم في ليبيا")')[0] is None, "التصحيح التلقائي يعبث بالنصوص")
    fixed = arpy._auto_fix_kw('اطبعع("x")')[0]
    check(fixed and fixed.startswith("اطبع("), "التصحيح التلقائي لا يصلح الكلمات المفتاحية")
    print("✅ المترجم العربي: نجح (بما فيه النصوص الثلاثية وf-string والمسافات والتصحيح التلقائي)")


def test_scripts():
    titles, codes, total = [], [], 0
    for sid, title, mod_name, attr in arpy_scripts.SECTIONS:
        items = getattr(importlib.import_module("arpy_scripts." + mod_name), attr)
        check(len(items) == 100, f"القسم {sid} ({mod_name}) يحتوي {len(items)} بدلاً من 100")
        for idx, (t, desc, fields, tpl) in enumerate(items, 1):
            where = f"قسم {sid} سكربت {idx} ({t})"
            keys = [k for k, _, _ in fields]
            check(len(set(keys)) == len(keys), "مفتاح حقل مكرر: " + where)
            for k in keys:
                check("{{" + k + "}}" in tpl, f"الحقل {k} غير مستخدم أو بصيغة خاطئة: " + where)
            check(not (set(re.findall(r"\{\{(\w+)\}\}", tpl)) - set(keys)), "متغير بلا حقل: " + where)
            code = render_script(tpl, {k: d for k, _, d in fields})
            check(not re.search(r"\{\{\w+\}\}", code), "بقي متغير غير مستبدل: " + where)
            try:
                ast.parse(code)
            except SyntaxError as e:
                raise AssertionError(f"خطأ صياغة في {where}: {e}")
            titles.append(t)
            codes.append(tpl.strip())
        total += len(items)
    check(len(set(titles)) == len(titles), "عناوين مكررة")
    check(len(set(codes)) == len(codes), "أكواد مكررة")
    print(f"✅ السكربتات: {total}/{total} سليمة بالاستبدال الفعلي {{{{متغير}}}} + AST + بلا تكرار")


def test_library_and_meta():
    names = [x[0] for x in arpy.FAMOUS_100]
    imps = [x[1] for x in arpy.FAMOUS_100]
    check(len(names) == 400, f"عدد المكتبات {len(names)} بدلاً من 400")
    check(len(set(names)) == len(names), "أسماء عربية مكررة في FAMOUS_100")
    check(len(set(imps)) == len(imps), "أسماء استيراد مكررة في FAMOUS_100")
    readme = ROOT / "README.md"
    if readme.exists():
        check(arpy.__version__ in readme.read_text(encoding="utf-8"), "رقم الإصدار في README لا يطابق arpy.__version__")
    print(f"✅ المكتبات: {len(names)} بلا تكرار | الإصدار {arpy.APP_NAME} v{arpy.__version__}")


if __name__ == "__main__":
    test_transpiler()
    test_scripts()
    test_library_and_meta()
