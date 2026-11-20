"""Fetch openly licensed dish photos from Wikimedia Commons.

Run once at setup: python scripts/fetch_photos.py
Saves images to static/img/recipes and attribution to static/img/credits.json.
"""
import json
import os
import re
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "static", "img", "recipes")
API = "https://commons.wikimedia.org/w/api.php"

TARGETS = {
    "vegetable-poha": "vegetable poha",
    "paneer-tikka-salad": "paneer tikka",
    "moong-dal-chilla": "moong dal cheela",
    "chana-palak": "chana masala",
    "tandoori-chicken": "tandoori chicken",
    "masala-oats": "oatmeal porridge bowl",
    "landing-hero": "Indian thali",
}

HEADERS = {"User-Agent": "NutriLifeStudentProject/1.0 (educational coursework)"}


def api(params):
    params["format"] = "json"
    params["formatversion"] = "2"
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def clean(text):
    text = re.sub(r"<[^>]+>", "", text or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch(name, query):
    data = api(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": "6",
            "gsrlimit": "8",
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|size",
            "iiurlwidth": "1400",
        }
    )
    pages = data.get("query", {}).get("pages", [])
    pages.sort(key=lambda p: p.get("index", 99))
    for page in pages:
        info = page.get("imageinfo", [{}])[0]
        if not info:
            continue
        meta = info.get("extmetadata", {})
        license_name = clean(meta.get("LicenseShortName", {}).get("value", ""))
        if "GFDL" in license_name and "CC" not in license_name:
            continue
        src = info.get("thumburl") or info.get("url")
        if not src or not src.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
            continue
        ext = os.path.splitext(src.split("?")[0])[1].lower()
        if ext == ".png":
            ext = ".jpg"
        dest = os.path.join(OUT, name + ext)
        req = urllib.request.Request(src, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as fh:
            fh.write(resp.read())
        credit = {
            "file": f"/static/img/recipes/{name}{ext}",
            "title": page.get("title", "").replace("File:", ""),
            "author": clean(meta.get("Artist", {}).get("value", "Unknown")),
            "license": license_name,
            "source": info.get("descriptionurl", ""),
        }
        print(f"{name}: {credit['title']} ({license_name})")
        return credit
    print(f"{name}: no suitable image found")
    return None


def main():
    os.makedirs(OUT, exist_ok=True)
    credits = []
    for name, query in TARGETS.items():
        try:
            credit = fetch(name, query)
            if credit:
                credits.append(credit)
        except Exception as exc:  # noqa: BLE001
            print(f"{name}: failed ({exc})")
    with open(os.path.join(ROOT, "static", "img", "credits.json"), "w", encoding="utf-8") as fh:
        json.dump(credits, fh, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
