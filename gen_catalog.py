import json
import re

RAW = "/root/biblegateway/bg_langs_full.json"
OUT = "/root/bible/data/versions_all.json"

MAP = {
    "EN": "en", "ES": "es", "ZH": "zh", "ID": "id", "SV": "sv", "TL": "tl", "TH": "th",
    "PT": "pt", "RU": "ru", "DE": "de", "FR": "fr", "IT": "it", "LA": "la", "AR": "ar",
    "KO": "ko", "JA": "ja", "HI": "hi", "VI": "vi", "NL": "nl", "PL": "pl", "HU": "hu",
    "BG": "bg", "EL": "el", "HE": "he", "UK": "uk", "SW": "sw", "AM": "am", "BN": "bn",
    "MY": "my", "TA": "ta", "TE": "te", "UR": "ur", "FA": "fa", "TR": "tr", "RO": "ro",
    "CS": "cs", "SK": "sk", "SL": "sl", "HR": "hr", "SR": "sr", "MK": "mk", "SQ": "sq",
    "FI": "fi", "DA": "da", "NO": "no", "IS": "is", "ET": "et", "LV": "lv", "LT": "lt",
    "BE": "be", "KA": "ka", "HY": "hy", "AZ": "az", "KK": "kk", "UZ": "uz", "MN": "mn",
    "NE": "ne", "SI": "si", "KM": "km", "LO": "lo", "MI": "mi", "MS": "ms", "AF": "af",
    "SWA": "sw", "ARB": "ar", "HIN": "hi", "FIL": "tl",
}

rows = []
seen = set()
for label, versions in json.load(open(RAW, encoding="utf-8")).items():
    m = re.match(r"^(.*?)\s*\(([A-Za-z0-9\-]+)\)\s*$", label)
    if m:
        lang_name, lang_code = m.group(1), m.group(2)
    else:
        lang_name, lang_code = label, label
    iso = MAP.get(lang_code.upper(), lang_code.lower())
    for code, title in versions:
        if code in seen:
            continue
        seen.add(code)
        rows.append({"code": code, "name": title, "lang": iso, "lang_label": label})

rows.sort(key=lambda r: r["code"])
json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("versions:", len(rows))
print("languages:", sorted(set(r["lang"] for r in rows)))
