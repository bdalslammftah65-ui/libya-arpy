# -*- coding: utf-8 -*-
# arpy-fix: package v2
import importlib
import json as _fjson
import os
import re
import sys
from pathlib import Path

SECTIONS = [
    ("1", "الأمن السيبراني والفحص الدفاعي", "sec1_cyber", "SEC1_SCRIPTS"),
    ("2", "الشبكات والويب", "sec2_net", "SEC2_SCRIPTS"),
    ("3", "أتمتة Termux والملفات", "sec3_termux", "SEC3_SCRIPTS"),
    ("4", "البوتات والإشعارات", "sec4_bots", "SEC4_SCRIPTS"),
    ("5", "الأدوات المساعدة والبيانات", "sec5_tools", "SEC5_SCRIPTS"),
    ("6", "الأمن السيبراني المتقدم (Pro SOC/DFIR)", "sec6_cyber_pro", "SEC6_SCRIPTS"),
    ("7", "ويب 3 والعقود الذكية (Web3 & Solidity)", "sec7_web3", "SEC7_SCRIPTS"),
    ("8", "الذكاء الاصطناعي وأدوات المطورين (AI & Dev)", "sec8_ai_dev", "SEC8_SCRIPTS"),
]

_SECTION_CACHE = {}
_FAV_FILE = Path.home() / ".arpy_favs.json"


def _dbg(err, where=""):
    if os.environ.get("ARPY_DEBUG"):
        print(f"[arpy-debug] {where}: {type(err).__name__}: {err}", file=sys.stderr)


def _fx(s, ar_fix=None):
    return ar_fix(s) if ar_fix else s


def _load_section(mod_name, attr):
    key = (mod_name, attr)
    if key in _SECTION_CACHE:
        return _SECTION_CACHE[key]
    try:
        mod = importlib.import_module(f"arpy_scripts.{mod_name}")
        items = list(getattr(mod, attr, []))
    except Exception as e:
        print(f"\033[91m[!] section load failed: {mod_name}: {type(e).__name__}: {e}\033[0m")
        return []
    _SECTION_CACHE[key] = items
    return items


def _esc(v):
    # تهريب آمن للقيمة داخل نص بايثون بعلامات ' أو " (لا يعتمد على repr)
    return (str(v).replace("\\", "\\\\").replace("'", "\\'").replace('"', '\\"')
            .replace("\n", "\\n").replace("\r", "\\r"))


def render_script(tpl, vals):
    out = tpl
    for k, v in vals.items():
        out = out.replace("{{" + k + "}}", _esc(v))
    return out


def _run_script_item(item, buffer, ar_fix=None):
    try:
        _record_recent(item[0])
    except Exception as e:
        _dbg(e, "record_recent")
    title, desc, fields, code_tpl = item
    print(f"\n\033[1;93m=== { _fx(title, ar_fix) } ===\033[0m")
    print(f"\033[96m{ _fx(desc, ar_fix) }\033[0m")
    vals = {}
    for key, prompt_txt, default in fields:
        hint = f" (الافتراضي: {default})" if default != "" else ""
        try:
            ans = input(_fx(f"{prompt_txt}{hint} (0 للإلغاء): ", ar_fix)).strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\033[93m{ _fx('تم الإلغاء.', ar_fix) }\033[0m")
            return
        if ans in ("0", "قف", "الغاء", "إلغاء"):
            print(f"\033[93m{ _fx('تم الإلغاء.', ar_fix) }\033[0m")
            return
        m = re.fullmatch(r"\[(.*)\]", ans)  # من كتب القيمة بين أقواس مربعة
        if m:
            ans = m.group(1).strip()
        vals[key] = ans if ans else default

    final_code = render_script(code_tpl, vals)

    print(f"\n\033[92m{ _fx('القيم المدخلة جاهزة.', ar_fix) }\033[0m")
    try:
        choice = input(_fx("هل تريد التشغيل الآن؟ (نعم / لا / محرر / نانو): ", ar_fix)).strip().lower()
    except (EOFError, KeyboardInterrupt):
        return
    if choice in ("نانو", "نون", "nano", "n"):
        import shutil, subprocess
        ed = shutil.which("nano") or shutil.which("vi")
        if not ed:
            print(f"\033[91m{ _fx('محرر nano غير مثبت (ثبّته بـ: pkg install nano).', ar_fix) }\033[0m")
            return
        tmp_f = Path.home() / ".arpy_nano_tmp.py"
        tmp_f.write_text(final_code + "\n", encoding="utf-8")
        subprocess.run([ed, str(tmp_f)])
        edited = tmp_f.read_text(encoding="utf-8", errors="ignore").splitlines()
        try:
            tmp_f.unlink()
        except Exception as e:
            _dbg(e, "nano_tmp")
        buffer.clear()
        buffer.extend(edited)
        print(f"\033[92m{ _fx('تم استلام التعديل من نانو (اكتب نفذ للتشغيل أو احفظ للحفظ):', ar_fix) }\033[0m")
        for idx_l, ln_c in enumerate(buffer, 1):
            print(f"  \033[96m{idx_l:02d}|\033[0m {ln_c}")
        return "EDIT"
    if choice in ("محرر", "م", "e", "edit"):
        buffer.clear()
        buffer.extend(final_code.splitlines())
        print(f"\033[92m{ _fx('تم فتح السكربت في المحرر:', ar_fix) }\033[0m")
        for idx_l, ln_c in enumerate(buffer, 1):
            print(f"  \033[96m{idx_l:02d}|\033[0m {ln_c}")
        return "EDIT"
    if choice in ("نعم", "ن", "y", "yes", "1", ""):
        print("\033[92m╰──▶\033[0m")
        try:
            exec(compile(final_code, f"<{title}>", "exec"), {"__name__": "__main__"})
        except Exception as e:
            print(f"\033[91m{ _fx(f'خطأ أثناء التنفيذ: {e}', ar_fix) }\033[0m")
    else:
        print(f"\033[93m{ _fx('تم الإلغاء بدون تشغيل.', ar_fix) }\033[0m")


def _find_item(title):
    for _sid, _sn, mod_name, attr in SECTIONS:
        for it in _load_section(mod_name, attr):
            if it[0] == title:
                return it
    return None


def _titles_menu(get_titles, header, buffer, ar_fix=None, can_unfav=False):
    while True:
        items = [it for it in (_find_item(t) for t in get_titles()) if it]
        if not items:
            print(f"\033[93m{ _fx('لا توجد عناصر هنا بعد.', ar_fix) }\033[0m")
            return None
        print(f"\n\033[1;93m{ _fx(header, ar_fix) }\033[0m")
        for idx, it in enumerate(items, 1):
            print(f"  \033[96m{idx:02d}.\033[0m \033[92m{ _fx(it[0], ar_fix) }\033[0m")
        hint = "رقم السكربت" + ("، *رقم للإزالة من المفضلة" if can_unfav else "") + "، 0 للرجوع: "
        try:
            ans = input(_fx(hint, ar_fix)).strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if ans in ("0", "قف", "رجوع", ""):
            return None
        if can_unfav and ans.startswith("*") and ans[1:].isdigit() and 1 <= int(ans[1:]) <= len(items):
            _toggle_fav(items[int(ans[1:]) - 1][0], ar_fix)
            continue
        if ans.isdigit() and 1 <= int(ans) <= len(items):
            if _run_script_item(items[int(ans) - 1], buffer, ar_fix) == "EDIT":
                return "EDIT"
        else:
            print(f"\033[91m{ _fx('رقم غير صحيح.', ar_fix) }\033[0m")


def scripts_menu(buffer, arg="", ar_fix=None):
    q = (arg or "").strip()
    if q:
        hits = []
        for s_id, s_name, mod_name, attr in SECTIONS:
            for idx, it in enumerate(_load_section(mod_name, attr), 1):
                if q.lower() in it[0].lower() or q.lower() in it[1].lower():
                    hits.append((s_name, idx, it))
        if not hits:
            print(f"\033[91m{ _fx('لم يتم العثور على سكربت مطابق.', ar_fix) }\033[0m")
            return
        print(f"\n\033[1;93m{ _fx(f'نتائج البحث ({len(hits)}):', ar_fix) }\033[0m")
        for i, (sn, _, it) in enumerate(hits[:25], 1):
            print(f"  \033[96m{i:02d}.\033[0m \033[92m{ _fx(it[0], ar_fix) }\033[0m - { _fx(it[1], ar_fix) }")
        try:
            sel = input(_fx("اختر رقم السكربت (أو 0 للإلغاء): ", ar_fix)).strip()
        except (EOFError, KeyboardInterrupt):
            return
        if sel.isdigit() and 1 <= int(sel) <= min(25, len(hits)):
            if _run_script_item(hits[int(sel) - 1][2], buffer, ar_fix) == "EDIT":
                return "EDIT"
        return

    while True:
        print(f"\n\033[1;93m{ _fx('=== مكتبة السكربتات الجاهزة ===', ar_fix) }\033[0m")
        for s_id, s_name, mod_name, attr in SECTIONS:
            cnt = len(_load_section(mod_name, attr))
            status = f"({cnt} سكربت)" if cnt else "(قريباً)"
            print(f"  \033[96m{s_id}.\033[0m \033[92m{ _fx(s_name, ar_fix) }\033[0m \033[93m{ _fx(status, ar_fix) }\033[0m")
        print(f"  \033[90m{ _fx('* المفضلة  |  السجل  |  أو اكتب اسماً للبحث', ar_fix) }\033[0m")
        try:
            pick = input(_fx("اختر رقم القسم (أو اسم للبحث، 0 للخروج): ", ar_fix)).strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pick in ("0", "قف", "خروج", ""):
            break
        if pick in ("*", "المفضلة", "مفضلة"):
            if _titles_menu(lambda: _load_favs().get("favs", []), "⭐ المفضلة", buffer, ar_fix, True) == "EDIT":
                return "EDIT"
            continue
        if pick in ("السجل", "آخر", "اخر"):
            if _titles_menu(lambda: _load_favs().get("recent", []), "🕘 آخر ما شغّلته", buffer, ar_fix) == "EDIT":
                return "EDIT"
            continue
        sec = next((s for s in SECTIONS if str(s[0]) == pick), None)
        if not sec:
            if scripts_menu(buffer, pick, ar_fix) == "EDIT":
                return "EDIT"
            continue
        items = _load_section(sec[2], sec[3])
        if not items:
            print(f"\033[93m{ _fx('هذا القسم قيد الإضافة حالياً.', ar_fix) }\033[0m")
            continue
        page = 0
        per = 10
        while True:
            start = page * per
            chunk = items[start:start + per]
            if not chunk:
                page = 0
                start = 0
                chunk = items[:per]
            favs = set(_load_favs().get("favs", []))
            print(f"\n\033[1;93m{ _fx(f'=== {sec[1]} ({start+1}-{start+len(chunk)} من {len(items)}) ===', ar_fix) }\033[0m")
            for idx, it in enumerate(chunk, start + 1):
                star = "⭐ " if it[0] in favs else ""
                print(f"  \033[96m{idx:03d}.\033[0m {star}\033[1;92m{ _fx(it[0], ar_fix) }\033[0m")
                print(f"       \033[90m{ _fx(it[1], ar_fix) }\033[0m")
            try:
                ans = input(_fx("رقم السكربت، *رقم للمفضلة، Enter للتالي، 0 للرجوع: ", ar_fix)).strip()
            except (EOFError, KeyboardInterrupt):
                break
            if ans in ("0", "قف", "رجوع"):
                break
            if ans == "":
                page = (page + 1) if (start + per < len(items)) else 0
                continue
            if ans.startswith("*") and ans[1:].isdigit() and 1 <= int(ans[1:]) <= len(items):
                _toggle_fav(items[int(ans[1:]) - 1][0], ar_fix)
                continue
            if ans.isdigit() and 1 <= int(ans) <= len(items):
                if _run_script_item(items[int(ans) - 1], buffer, ar_fix) == "EDIT":
                    return "EDIT"
            else:
                print(f"\033[91m{ _fx('رقم غير صحيح.', ar_fix) }\033[0m")


# === ميزة المفضلة وسجل التشغيل السريع ===
def _load_favs():
    try:
        d = _fjson.loads(_FAV_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"favs": [], "recent": []}
    except Exception:
        return {"favs": [], "recent": []}


def _save_favs(d):
    try:
        _FAV_FILE.write_text(_fjson.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        _dbg(e, "save_favs")


def _record_recent(title):
    d = _load_favs()
    rec = [x for x in d.get("recent", []) if x != title]
    rec.insert(0, title)
    d["recent"] = rec[:10]
    _save_favs(d)


def _toggle_fav(title, ar_fix=None):
    d = _load_favs()
    favs = d.get("favs", [])
    if title in favs:
        favs.remove(title)
        msg = f"تمت إزالة '{title}' من المفضلة."
    else:
        favs.append(title)
        msg = f"⭐ تم حفظ '{title}' في المفضلة."
    d["favs"] = favs
    _save_favs(d)
    print(_fx(msg, ar_fix))
