#!/usr/bin/env python3
"""A mixed visual series for a TECHO5 Echo Show: one card every 6 minutes."""
import argparse, asyncio, html, io, json, os, random, re, threading, time, urllib.request
import xml.etree.ElementTree as ET
import urllib.parse
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import aioesphomeapi

SHOW = os.environ.get("ECHO_SHOW_IP", "")
HOST = os.environ.get("ECHO_SHOW_HOST", "")
KEY = Path(os.environ.get("ECHO_SHOW_KEY", ""))
PORT = int(os.environ.get("ECHO_SHOW_MIX_PORT", "18081"))
DIR = Path(os.environ.get("ECHO_SHOW_MIX_DIR", str(Path.home()/".cache/echo-show-news")))
GAP = int(os.environ.get("ECHO_SHOW_MIX_GAP", "300"))
SECONDS = int(os.environ.get("ECHO_SHOW_MIX_SECONDS", "60"))
SHOW8 = os.getenv("ECHO_SHOW_FORMAT") == "1280x800"
W, H = (1280, 800) if SHOW8 else (960, 480)
FONT = "/usr/share/fonts/TTF/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"
UA = {"User-Agent": "Mozilla/5.0 EchoShowMix/1.0"}
SEEN = set()

def get(url, timeout=20):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()

def clean(t):
    t = re.sub(r"<[^>]+>", " ", t or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()

def wrap(draw, text, font, width, maxlines=3):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= width:
            cur = test
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines[:maxlines]

def cover(im):
    iw, ih = im.size
    scale = max(W/iw, H/ih)
    im = im.resize((round(iw*scale), round(ih*scale)), Image.LANCZOS)
    x, y = (im.width-W)//2, (im.height-H)//2
    return im.crop((x, y, x+W, y+H))

def rss_item(feed, label, accent):
    root = ET.fromstring(get(feed))
    items = root.findall(".//item")
    it = items[0]
    # Newest first, skipping what was already shown: current, not a random old item.
    for cand in items:
        key = "rss:" + feed + "|" + (cand.findtext("guid") or cand.findtext("link") or cand.findtext("title") or "")
        if key not in SEEN:
            it = cand
            break
    title = clean(it.findtext("title"))
    desc = clean(it.findtext("description"))
    img = ""
    for ch in it:
        if ch.tag.endswith("enclosure") and ch.attrib.get("url"):
            img = ch.attrib["url"]
        if ch.tag.endswith("content") and ch.attrib.get("url"):
            img = ch.attrib["url"]
        if ch.tag.endswith("encoded") and not img:
            m = re.search(r'<img[^>]+src="([^"]+)"', ch.text or "")
            if m: img = html.unescape(m.group(1))
    key = "rss:" + feed + "|" + (it.findtext("guid") or it.findtext("link") or title)
    return {"label": label, "title": title, "text": desc, "image": img, "accent": accent, "key": key,
            "link": it.findtext("link") or ""}

def tagesschau(): return rss_item("https://www.tagesschau.de/xml/rss2/", "TAGESSCHAU", (180,20,30))
def sportschau(): return rss_item("https://www.sportschau.de/xml/rss2/", "SPORTSCHAU", (0,120,90))
def filmstarts(): return rss_item("https://www.filmstarts.de/rss/nachrichten.xml", "FILM & KINO", (120,60,180))
def serienjunkies(): return rss_item("https://www.serienjunkies.de/rss/news.xml", "SERIEN", (40,90,200))
def rezept(): return rss_item("https://www.gutekueche.de/feed/tagesrezept", "REZEPT DES TAGES", (200,120,20))
def zdf(): return rss_item("https://www.zdf.de/rss/zdf/nachrichten", "ZDF HEUTE", (200,80,20))
def spiegel(): return rss_item("https://www.spiegel.de/schlagzeilen/index.rss", "SPIEGEL", (200,40,40))
def zeit(): return rss_item("https://newsfeed.zeit.de/index", "DIE ZEIT", (40,60,90))
def taz(): return rss_item("https://taz.de/!p4608;rss/", "TAZ", (200,60,120))
def moviepilot(): return rss_item("https://www.moviepilot.de/rss/news", "MOVIEPILOT", (120,50,160))

def wiki_image():
    d = json.loads(get("https://api.wikimedia.org/feed/v1/wikipedia/de/featured/%s" % datetime.now().strftime("%Y/%m/%d")))
    im = d["image"]
    return {"label": "BILD DES TAGES", "title": im.get("description", {}).get("text", ""), "text": "",
            "image": im["thumbnail"]["source"], "accent": (20,90,160), "key": "wiki|" + datetime.now().strftime("%Y-%m-%d") + "|" + im.get("description", {}).get("text", "")[:120],
            "link": im.get("file_page", "") or im.get("description", {}).get("text", "")}

def wiki_thumb(title):
    try:
        q = urllib.parse.quote(title.replace(" ", "_"), safe="")
        u = ("https://de.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&pithumbsize=" + str(W) + "&titles=" + q)
        d = json.loads(get(u))
        pages = d.get("query", {}).get("pages", {})
        for page in pages.values():
            t = page.get("thumbnail", {}).get("source")
            if t: return t
    except Exception:
        pass
    return ""

def dyk():
    d = json.loads(get("https://api.wikimedia.org/feed/v1/wikipedia/de/featured/%s" % datetime.now().strftime("%Y/%m/%d")))
    facts = [x for x in (d.get("dyk") or []) if x.get("text")]
    random.shuffle(facts)
    chosen, image = [], ""
    for f in facts:
        chosen.append(clean(f.get("text", "")))
        if not image:
            m = re.search(r'title="([^"]+)"', f.get("html", ""))
            if m: image = wiki_thumb(m.group(1))
        if len(chosen) >= 3: break
    if not image:
        image = wiki_image()["image"]
    return {"label": "SCHON GEWUSST?", "title": "Drei Dinge, die du heute wissen kannst", "text": "\n".join(chosen[:3]), "image": image, "accent": (90,60,160), "key": "dyk|" + datetime.now().strftime("%Y-%m-%d") + "|" + "|".join(chosen[:3])[:200],
            "link": "https://de.wikipedia.org/wiki/Wikipedia:Hauptseite"}

def history():
    d = json.loads(get("https://api.wikimedia.org/feed/v1/wikipedia/de/featured/%s" % datetime.now().strftime("%Y/%m/%d")))
    events = d.get("onthisday") or []
    random.shuffle(events)
    e, img = events[0], ""
    for cand in events:
        pages = cand.get("pages") or []
        for page in pages:
            if page.get("thumbnail"):
                e, img = cand, page["thumbnail"]["source"]; break
        if img: break
    if not img:
        img = wiki_image()["image"]
    return {"label": "WAS GESCHAH AM ...", "title": str(e.get("year", "")), "text": clean(e.get("text", "")), "image": img, "accent": (60,110,60), "key": "history|" + datetime.now().strftime("%Y-%m-%d") + "|" + str(e.get("year", "")) + "|" + clean(e.get("text", ""))[:120],
            "link": e.get("link", "") or "https://de.wikipedia.org/wiki/Wikipedia:Hauptseite"}

SOURCES = [tagesschau, sportschau, filmstarts, serienjunkies, rezept, wiki_image, dyk, history, zdf, spiegel, zeit, taz, moviepilot]

def px(n):
    return round(n * W / 960)

def render(card):
    img = None
    if card.get("image"):
        try: img = cover(Image.open(io.BytesIO(get(card["image"]))).convert("RGB"))
        except Exception: img = None
    if img is not None:
        ov = Image.new("RGBA", (W,H), (0,0,0,0)); od = ImageDraw.Draw(ov)
        for y in range(H-px(230), H): od.rectangle([0,y,W,y+1], fill=(0,0,0,int(225*(y-(H-px(230)))/px(230))))
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"); d = ImageDraw.Draw(img)
        d.rectangle([0,0,px(300),px(44)], fill=card["accent"])
        d.text((16,8), card["label"], font=ImageFont.truetype(BOLD,px(24)), fill="white")
        y = H-px(190)
        ft = ImageFont.truetype(BOLD,px(30))
        for line in wrap(d, card["title"], ft, W-px(48), 2): d.text((px(24),y),line,font=ft,fill="white"); y+=px(38)
        if card.get("text"):
            fd = ImageFont.truetype(FONT,px(20))
            for line in wrap(d, card["text"], fd, W-px(48), 3): d.text((px(24),y),line,font=fd,fill=(215,225,240)); y+=px(25)
    else:
        img = Image.new("RGB",(W,H),(12,18,30)); d = ImageDraw.Draw(img)
        d.rectangle([0,0,14,H], fill=card["accent"])
        d.text((40,px(30)), card["label"], font=ImageFont.truetype(BOLD,px(26)), fill=card["accent"])
        y = 235 if SHOW8 else 90
        if card["label"] == "SCHON GEWUSST?":
            ft = ImageFont.truetype(BOLD,px(26)); d.text((40,y), card["title"], font=ft, fill="white"); y += px(50)
            fd = ImageFont.truetype(FONT,px(22))
            for line in card["text"].split("\n"):
                for l in wrap(d, "• "+line, fd, W-80, 2): d.text((40,y),l,font=fd,fill=(220,228,240)); y+=px(32)
        else:
            ft = ImageFont.truetype(BOLD,px(30))
            for line in wrap(d, card["title"], ft, W-80, 3): d.text((40,y),line,font=ft,fill="white"); y+=px(38)
            if card.get("text"):
                fd = ImageFont.truetype(FONT,px(21))
                for line in wrap(d, card["text"], fd, W-80, 6): d.text((40,y),line,font=fd,fill=(200,212,px(230))); y+=px(27)
    # Time badge on every card, top right: the render time, accurate to the minute.
    tb = datetime.now().strftime("%H:%M")
    tf = ImageFont.truetype(BOLD, px(24))
    tw = d.textlength(tb, font=tf)
    # Leave room for TECHO5's own close button at the top right.
    right = W - px(76)
    d.rectangle([right-tw-12, 12, right, px(48)], fill=(0, 0, 0))
    d.text((right-tw, px(17)), tb, font=tf, fill="white")
    out = DIR / "mix.png"; img.save(out); return out

def serve():
    class H(SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), lambda *a, **k: H(*a, directory=str(DIR), **k))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

async def send(path):
    cli = aioesphomeapi.APIClient(SHOW, 6053, None, noise_psk=KEY.read_text().strip())
    await cli.connect(login=True)
    try:
        _, services = await cli.list_entities_services()
        svc = next(s for s in services if s.name == "notify_picture")
        await cli.execute_service(svc, {"message":"", "title":"", "picture":f"http://{HOST}:{PORT}/{path.name}?t={int(time.time())}",
            "chime":"off", "speak":"off", "sound":"off", "tag":"mix", "seconds":SECONDS})
    finally:
        await cli.disconnect()

async def main_once(source, do_send):
    card = source()
    path = render(card)
    print(card["label"], "->", path, "image", bool(card.get("image")))
    if do_send: await send(path)

async def main_loop():
    global SEEN
    serve()
    seen_path = DIR / "seen.json"
    try:
        seen = set(json.loads(seen_path.read_text()))
    except Exception:
        seen = set()
    SEEN = seen
    last = None
    while True:
        chosen = None
        for attempt in range(40):
            candidates = [s for s in SOURCES if s is not last]
            random.shuffle(candidates)
            src = candidates[0]
            try:
                card = src()
            except Exception:
                continue
            key = card.get("key") or (card["label"] + "|" + card["title"])
            if key in seen:
                continue
            chosen = (src, card, key)
            break
        if chosen is None:
            seen.clear()
            try: src = random.choice(SOURCES); card = src(); key = card.get("key") or card["title"]
            except Exception: await asyncio.sleep(60); continue
        else:
            src, card, key = chosen
        try:
            path = render(card)
            await send(path)
            seen.add(key)
            SEEN.add(key)
            if len(seen) > 20000:
                seen = set(list(seen)[-15000:])
            seen_path.write_text(json.dumps(sorted(seen)))
            print(datetime.now().isoformat(timespec="seconds"), card["label"], "seen", len(seen))
        except Exception as e:
            print("cycle failed:", e)
        last = src
        await asyncio.sleep(GAP)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", choices=[s.__name__ for s in SOURCES])
    ap.add_argument("--render-only", action="store_true")
    a = ap.parse_args()
    if a.once:
        src = next(s for s in SOURCES if s.__name__ == a.once)
        asyncio.run(main_once(src, not a.render_only))
    else:
        asyncio.run(main_loop())
