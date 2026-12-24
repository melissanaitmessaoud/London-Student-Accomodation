"""Download freely licensed photos from Wikimedia Commons for the React site.

    python scripts/fetch_images.py                       fetch every missing photo
    python scripts/fetch_images.py type-studio --pick 2  replace one with the 3rd match

Only public-domain, CC0, CC BY and CC BY-SA files are accepted. Authors and
licences are written to static/app/photos/credits.html. Standard library only.
"""
import argparse
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
AGENT = {"User-Agent": "LondonStudentLiving/1.0 (university coursework project)"}
FOLDER = Path(__file__).resolve().parent.parent / "static" / "app" / "photos"
LICENCE = re.compile(r"^(cc0|public domain|cc by(-sa)? \d)", re.I)

# name -> searches tried in order
PHOTOS = {
    "hero": ["Palace of Westminster Westminster Bridge Thames", "Big Ben Westminster Bridge"],
    "guide-travel": ["London red bus street", "London Underground roundel station"],
    "guide-renting": ["London Victorian terrace front doors", "London mews houses"],
    "guide-health": ["London park spring walk", "Regent's Park London"],
    "guide-first-week": ["London South Bank people", "London street market"],
    "area-camden": ["Camden Lock London", "Camden High Street"],
    "area-greenwich": ["Greenwich Park view London", "Greenwich London street"],
    "area-islington": ["Islington terraced houses", "Upper Street Islington"],
    "area-southwark": ["Southwark Bankside London", "Borough Market London"],
    "area-tower-hamlets": ["Columbia Road London", "Spitalfields London street"],
    "type-en_suite": ["student accommodation bedroom interior", "bedroom desk interior"],
    "type-studio": ["studio apartment interior", "small apartment interior"],
    "type-single_room": ["student room interior desk bed", "single bedroom interior"],
    "type-shared_flat": ["shared apartment kitchen interior", "apartment living room interior"],
    "shared-space": ["student common room interior", "coworking lounge interior"],
}


def get(url):
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers=AGENT)
            with urllib.request.urlopen(request, timeout=30) as reply:
                return reply.read()
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:  # 429 = Commons asks us to slow down
                raise
            time.sleep(5 * (attempt + 1))


def plain(value):
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def search(text):
    """Landscape JPEGs with an accepted licence, in search order."""
    query = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"filetype:bitmap {text}", "gsrlimit": 40, "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600,
    })
    pages = json.loads(get(f"{API}?{query}")).get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})
        licence = plain(meta.get("LicenseShortName", {}).get("value"))
        if (info.get("mime") == "image/jpeg" and info.get("width", 0) >= 1200
                and info["width"] > info.get("height", 0) and LICENCE.match(licence)):
            yield {
                "title": page["title"].removeprefix("File:"),
                "url": info.get("thumburl") or info["url"],
                "page": info.get("descriptionurl", ""),
                "author": plain(meta.get("Artist", {}).get("value")) or "Unknown",
                "licence": licence,
                "licence_url": meta.get("LicenseUrl", {}).get("value", ""),
            }


def write_credits(credits):
    rows = []
    for name, c in sorted(credits.items()):
        e = {key: html.escape(value) for key, value in c.items()}
        licence = f'<a href="{e["licence_url"]}">{e["licence"]}</a>' if e["licence_url"] else e["licence"]
        rows.append(f'<li><a href="{e["page"]}">{e["title"]}</a> by {e["author"]}, {licence} ({name})</li>')
    (FOLDER / "credits.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Photo credits</title>'
        '<body style="font-family:sans-serif;max-width:720px;margin:40px auto;padding:0 16px">'
        "<h1>Photo credits</h1><p>Photos from Wikimedia Commons, resized. They illustrate the "
        f'demo and do not show real residences.</p><ul>{"".join(rows)}</ul>', encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="photos to replace (default: all missing)")
    parser.add_argument("--pick", type=int, default=0, help="skip this many matches")
    args = parser.parse_args()
    unknown = set(args.names) - set(PHOTOS)
    if unknown:
        parser.error(f"unknown photo {', '.join(unknown)}. Choose from: {', '.join(PHOTOS)}")

    FOLDER.mkdir(parents=True, exist_ok=True)
    store = FOLDER / "credits.json"
    credits = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    used = {c["title"] for name, c in credits.items() if name not in args.names}

    for name in args.names or PHOTOS:
        target = FOLDER / f"{name}.jpg"
        if target.exists() and not args.names:
            print(f"  keep  {name}")
            continue
        try:
            found = []
            for text in PHOTOS[name]:
                found += [p for p in search(text) if p["title"] not in used]
                if len(found) > args.pick:
                    break
            if len(found) <= args.pick:
                print(f"  none  {name}: add your own {name}.jpg to {FOLDER}")
                continue
            photo = found[args.pick]
            target.write_bytes(get(photo.pop("url")))
        except (OSError, ValueError) as error:
            print(f"  FAIL  {name}: {error}")
            continue
        credits[name] = photo
        used.add(photo["title"])
        store.write_text(json.dumps(credits, indent=2), encoding="utf-8")
        print(f"  got   {name}: {photo['title']}")

    write_credits(credits)


if __name__ == "__main__":
    main()
