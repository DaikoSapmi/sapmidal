#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Henter RSS/nyheter fra samiske redaksjoner, sortert kronologisk, og bygger
ferdig HTML (index.html) og JSON (nyheter.json)."""
import re, html, json, os, sys, time, hashlib
import urllib.request
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("OUTPUT_DIR", HERE)
os.makedirs(OUT_DIR, exist_ok=True)
OUT = os.path.join(OUT_DIR, "index.html")
OUT_JSON = os.path.join(OUT_DIR, "nyheter.json")
OUT_KIOSK = os.path.join(OUT_DIR, "kiosk.html")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0",
      "Accept": "application/rss+xml, application/xml, text/html, */*"}

def get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def parse_rss(data):
    ns = {"media": "http://search.yahoo.com/mrss/", "content": "http://purl.org/rss/1.0/modules/content/",
          "dc": "http://purl.org/dc/elements/1.1/", "atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(data)
    items = []
    for it in root.iter("item"):
        def tag(t):
            e = it.find(t, ns)
            return e.text.strip() if e is not None and e.text else ""
        title = tag("title")
        link = tag("link")
        desc = re.sub(r"<[^>]+>", "", tag("description"))
        pub = tag("pubDate")
        img = ""
        mc = it.find("media:content", ns)
        if mc is not None:
            img = mc.get("url", "")
        if not img:
            enc = it.find("enclosure")
            if enc is not None and (enc.get("type", "").startswith("image")):
                img = enc.get("url", "")
        if not img:
            ce = tag("content:encoded")
            m = re.search(r'<img[^>]+src="(https?://[^"]+)"', ce)
            if m:
                img = m.group(1)
        try:
            dt = parsedate_to_datetime(pub)
        except Exception:
            dt = None
        items.append({"title": title, "link": link, "desc": desc[:700], "img": img, "dt": dt})
    return items

def fetch_avvir():
    items = parse_rss(get("https://www.avvir.no/feed/"))
    for i in items:
        i["source"] = "Ávvir"
        i["link"] = i["link"].replace("#plus", "")
        i["url_home"] = "https://www.avvir.no"
    return items

def fetch_sagat():
    items = parse_rss(get("https://sagat.no/rss"))
    items = items[:20]  # maks 20 saker fra Ságat
    for i in items:
        i["source"] = "Ságat"
        i["url_home"] = "https://www.sagat.no"
    return items

def fetch_nordsalten():
    items = parse_rss(get("https://nordsalten.no/rss"))
    items = items[:20]  # maks 20 saker fra NordSalten Avis
    #Samle inn faktiske publiseringstider (HH:MM) fra forsiden, per artikkel-lenke.
    tider = {}
    try:
        front = get("https://nordsalten.no/", timeout=20).decode("utf-8", "ignore")
        for href, clock in re.findall(r'href="(/[a-z0-9\-]+)"><span class="subtitle news-feed-time[^"]*">(\d{2}:\d{2})</span>', front):
            tider.setdefault(href, clock)
    except Exception:
        pass
    for i in items:
        i["source"] = "NordSalten"
        i["url_home"] = "https://nordsalten.no"
        # Verken pubDate eller ?date=-parameteren i RSS-en er pålitelig: begge er
        # batch-tidsstempler fra utgivelsen. Det faktiske publiseringstidspunktet
        # (HH:MM) står på forsiden per artikkel-lenke, derfor skrapes den her.
        i["link"] = i["link"].split("?")[0]  # ?date= er kun en cache-buster
        clock = tider.get("/" + re.sub(r"^https?://nordsalten\.no/", "", i["link"]))
        ref = i["dt"]
        if clock and ref is not None:
            h, m = map(int, clock.split(":"))
            try:
                i["dt"] = ref.replace(hour=h, minute=m, second=0, microsecond=0)
            except ValueError:
                pass
    return items

def fetch_yle():
    items = parse_rss(get("https://yle.fi/rss/sapmi"))
    for i in items:
        i["source"] = "Yle Sápmi"
        i["url_home"] = "https://yle.fi/sapmi"
        i["link"] = re.sub(r"\?origin=rss$", "", i["link"])
    # Yle-RSS har ingen bilder: hent og:image fraartsikkelkensider (maks 12)
    n = 0
    for i in items:
        if n >= 12:
            break
        try:
            page = get(i["link"], timeout=12).decode("utf-8", "ignore")
            m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page) or \
                re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', page)
            if m:
                i["img"] = m.group(1)
                n += 1
        except Exception:
            pass
        time.sleep(0.3)
    return items

def fetch_nrk():
    """NRK Sápmi har ingen RSS - skrap forsiden (bulletiner med dato, tittel, lenke og bilde)."""
    page = get("https://www.nrk.no/sapmi/nyheter").decode("utf-8", "ignore")
    items = []
    for block in re.split(r"(?=<article )", page)[1:]:
        t = re.search(r'datetime="([^"]+)"', block)
        h = re.search(r'<h2[^>]*>(.*?)</h2>', block, re.S)
        a = re.search(r'href="(https://www\.nrk\.no/[^"]*1\.18\d+)"', block)
        img = re.search(r'(https://gfx\.nrk\.no/[^"\s\\]+)', block)
        p = re.search(r'<p>([^<]{40,400})</p>', block)
        if not (t and h and a):
            continue
        try:
            dt = datetime.fromisoformat(t.group(1))
        except Exception:
            continue
        title = re.sub(r"<[^>]+>", "", h.group(1)).strip()
        items.append({"title": title, "link": a.group(1),
                      "desc": re.sub(r"\s+", " ", p.group(1)).strip()[:700] if p else "",
                      "img": img.group(1) if img else "", "dt": dt,
                      "source": "NRK Sápmi", "url_home": "https://www.nrk.no/sapmi/"})
    return items

def parse_atom(data):
    """Parser et Atom-feed (SR API-et leverer Atom, ikke RSS)."""
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(data)
    items = []
    for e in root.findall("a:entry", ns):
        def tag(t):
            el = e.find(t, ns)
            return el.text.strip() if el is not None and el.text else ""
        title = tag("a:title")
        link_el = e.find("a:link", ns)
        link = link_el.get("href", "") if link_el is not None else ""
        desc = re.sub(r"<[^>]+>", "", tag("a:summary"))
        desc = re.sub(r"\s+", " ", desc).strip()
        content = tag("a:content")
        img = ""
        m = re.search(r'<img[^>]+src="(https?://[^"]+)"', content)
        if m:
            img = m.group(1)
        pub = tag("a:published") or tag("a:updated")
        try:
            dt = datetime.fromisoformat(pub)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            dt = None
        items.append({"title": title, "link": link, "desc": desc[:700], "img": img, "dt": dt})
    return items

def fetch_sr():
    """SR Sameradion (program 2327) via SR sitt åpne API-feed (Atom)."""
    items = parse_atom(get("https://api.sr.se/api/rss/program/2327"))
    for i in items:
        i["source"] = "SR"
        i["url_home"] = "https://www.sverigesradio.se/sameradion"
    return items

SOURCES = [("Ávvir", fetch_avvir), ("Ságat", fetch_sagat), ("NordSalten", fetch_nordsalten),
           ("Yle Sápmi", fetch_yle), ("NRK Sápmi", fetch_nrk), ("SR", fetch_sr)]

def esc(s):
    return html.escape(s or "", quote=True)

IMG_DIR = "img"

def mirror_images(items):
    """Hent bildene lokalt (OUT_DIR/img/) slik at kiosk- og indeksvisningen ikke
    avhenger av eksterne CDN-er som kan rate-begrense eller blokkere hytlinkinger,
    og ikke mistes når TV-nettleseren har kjørt i et par timer. Ved feil beholdes
    original-URLen som fallback."""
    img_dir = os.path.join(OUT_DIR, IMG_DIR)
    os.makedirs(img_dir, exist_ok=True)
    for i in items:
        url = i.get("img") or ""
        if not url.startswith("http"):
            continue
        suffix = os.path.splitext(urlsplit(url).path)[1].lower()
        ext = re.sub(r"[^.a-z0-9]", "", suffix)[:6] or ".jpg"
        if not ext.startswith("."):
            ext = "." + ext
        name = hashlib.sha1(url.encode()).hexdigest()[:20] + ext
        local = os.path.join(img_dir, name)
        rel = f"{IMG_DIR}/{name}"
        if not (os.path.exists(local) and os.path.getsize(local) > 100):
            try:
                data = get(url, timeout=10)
                if not data or len(data) > 5_000_000:
                    continue
                with open(local, "wb") as f:
                    f.write(data)
            except Exception:
                continue
        i["img_local"] = rel
    # Rydd opp i gamle speilbilder som ikke lengers er i bruk.
    keep = {i.get("img_local") for i in items}
    keep.discard(None)
    for fn in os.listdir(img_dir):
        if f"{IMG_DIR}/{fn}" not in keep:
            try:
                os.remove(os.path.join(img_dir, fn))
            except OSError:
                pass

def card(i):
    dt = i["dt"]
    local = dt.astimezone()
    tstr = local.strftime("%d.%m.%Y kl. %H:%M")
    iso = dt.isoformat()
    src = i.get("img_local") or i.get("img") or ""
    img = f'<img class="card-img" src="{esc(src)}" alt="" loading="lazy" onerror="this.closest(\'.card\').classList.add(\'no-img\');this.remove()">' if src else ""
    return f'''<a class="card" href="{esc(i["link"])}" target="_blank" rel="noopener">
  {img}
  <div class="card-body">
    <div class="meta"><span class="badge badge-{esc(i["source"].split()[0].lower())}">{esc(i["source"])}</span><time datetime="{iso}">{tstr}</time></div>
    <h2>{esc(i["title"])}</h2>
    <p>{esc(i.get("desc",""))}</p>
  </div>
</a>'''

def kiosk_page(items, now):
    """Fullskjerm-kioskvisning: de 25 siste nyhetene, én om gangen, 30 sek/stykke."""
    data = json.dumps([{"t": i["title"], "l": i["link"], "d": i.get("desc", ""),
                        "i": i.get("img_local") or i.get("img", ""),
                        "f": i.get("img", "") if i.get("img_local") else "",
                        "s": i["source"], "p": i["published"]} for i in items],
                      ensure_ascii=False)
    return f'''<!doctype html>
<html lang="se">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="3600">
<title>Sápmi dál – kiosk</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  :root {{ --bg:#0e1116; --text:#f2f5fa; --muted:#aab4c2; --accent:#c31e2a; }}
  * {{ box-sizing:border-box; }}
  html, body {{ height:100%; }}
  html, body, * {{ cursor:none !important; }}
  body {{ margin:0; font-family:'IBM Plex Sans',-apple-system,'Segoe UI',Roboto,Arial,sans-serif; background:var(--bg); color:var(--text); overflow:hidden; }}
  .topbar {{ position:fixed; top:0; left:0; right:0; display:flex; justify-content:space-between; align-items:center; padding:18px 32px; font-size:clamp(1rem,2vw,1.6rem); color:var(--muted); z-index:5; }}
  .topbar b {{ color:var(--text); font-weight:700; }}
  .topbar b span {{ color:var(--accent); }}
  .slide {{ position:absolute; inset:0; display:flex; opacity:0; transition:opacity .6s ease; pointer-events:none; }}
  .slide.active {{ opacity:1; }}
  .slide.with-img {{ flex-direction:row; }}
  .slide-img {{ width:42%; object-fit:cover; flex-shrink:0; }}
  .slide-text {{ flex:1; display:flex; flex-direction:column; justify-content:flex-start; padding:80px 6vw 90px; gap:2.2vh; overflow:hidden; }}
  /* Safe centering: auto-marginal sentrerer når teksten er kort, men kollapser til 0 når den er for høy,
     slik at overskriften aldri skjæres bort over toppen av skjermen (16:9-problemet). */
  .slide-text > :first-child {{ margin-top:auto; }}
  .slide-text > :last-child {{ margin-bottom:auto; }}
  .badge {{ align-self:flex-start; padding:6px 20px; border-radius:99px; font-weight:700; font-size:clamp(1rem,2vw,1.7rem); color:#fff; }}
  .badge-ávvir {{ background:#1f7a4d; }} .badge-ságat {{ background:#b3541e; }} .badge-nordsalten {{ background:#0f7d8c; }} .badge-yle {{ background:#2568b3; }} .badge-nrk {{ background:#c31e2a; }} .badge-sr {{ background:#6d3fb3; }}
  .kiosk-headline {{ font-family:'IBM Plex Sans',sans-serif; font-weight:700; font-size:3.7vw; line-height:1.12; letter-spacing:-.015em; color:#FFFFFF; margin:0 0 .55em; }}
  .kiosk-ingress {{ font-family:'IBM Plex Sans',sans-serif; font-weight:500; font-size:2.2vw; line-height:1.42; letter-spacing:.012em; color:rgba(255,255,255,.90); max-width:42ch; overflow-wrap:break-word; }}
  .kiosk-meta {{ font-family:'IBM Plex Sans',sans-serif; font-weight:500; font-size:1.3vw; color:rgba(255,255,255,.65); }}
  .bottom {{ position:fixed; bottom:0; left:0; right:0; padding:14px 32px 18px; z-index:5; }}
  .counter {{ text-align:right; color:var(--muted); font-size:clamp(.9rem,1.6vw,1.3rem); margin-bottom:8px; }}
  .progress {{ height:8px; background:#232a35; border-radius:99px; overflow:hidden; }}
  .progress > div {{ height:100%; width:0; background:var(--accent); border-radius:99px; }}
  .progress > div.run {{ width:100%; transition:width 30s linear; }}
  @media (max-aspect-ratio:1/1) {{ .slide.with-img {{ flex-direction:column; }} .slide-img {{ width:100%; height:38vh; }} .slide-text {{ padding:24px 6vw 110px; }} }}
  @media (max-width:820px) {{ .kiosk-headline {{ font-size:clamp(1.7rem,6vw,2.6rem); }} .kiosk-ingress {{ font-size:clamp(1.15rem,3.6vw,1.5rem); }} .kiosk-meta {{ font-size:clamp(.95rem,2.8vw,1.15rem); }} }}
</style>
</head>
<body>
<div class="topbar"><b>Sápmi <span>dál</span></b><span id="clock"></span></div>
<div id="slides"></div>
<div class="bottom"><div class="counter" id="counter"></div><div class="progress"><div id="bar"></div></div></div>
<script>
const SAKER = {data};
const SEK = 30;
const slidesEl = document.getElementById('slides');
let idx = 0, timer = null;
SAKER.forEach((s, n) => {{
  const el = document.createElement('article');
  el.className = 'slide' + (s.i ? ' with-img' : '');
  const badgeKey = s.s.split()[0].toLowerCase();
  const dt = new Date(s.p);
  // Bildefall: lastes først når lysbildet vises (og ett forut), ellers fjernes de igjen,
  // slik at TV-nettleseren ikke mister bilder når den har kjørt i et par timer.
  // data-fallback peker på original-URLen hvis den lokale speilingen mangler.
  el.innerHTML =
    (s.i ? `<img class="slide-img" data-src="${{s.i.replace(/"/g, '&quot;')}}" ${{s.f ? `data-fallback="${{s.f.replace(/"/g, '&quot;')}}"` : ''}} alt="" onerror="if(this.dataset.fallback&&this.getAttribute('src')!==this.dataset.fallback){{this.src=this.dataset.fallback}}else{{this.removeAttribute('src')}}">` : '') +
    `<div class="slide-text"><span class="badge badge-${{badgeKey}}">${{s.s}}</span>` +
    `<h1 class="kiosk-headline">${{s.t.replace(/</g, '&lt;')}}</h1><p class="kiosk-ingress">${{(s.d || '').replace(/</g, '&lt;')}}</p>` +
    `<div class="kiosk-meta">${{dt.toLocaleString('nb-NO', {{dateStyle:'short', timeStyle:'short'}})}}</div></div>`;
  slidesEl.appendChild(el);
}});
const slides = slidesEl.children;
function fit(el) {{
  const txt = el.querySelector('.slide-text');
  const ing = txt && txt.querySelector('.kiosk-ingress');
  const head = txt && txt.querySelector('.kiosk-headline');
  if (!txt || !ing) return;
  ing.style.fontSize = '';
  if (head) head.style.fontSize = '';
  let size = parseFloat(getComputedStyle(ing).fontSize);
  let hsize = head ? parseFloat(getComputedStyle(head).fontSize) : 0;
  // Mål på selve tekstkolonnen (overflow:hidden), ikke .slide, ellers oppdages ikke overflyt.
  let guard = 0;
  while (guard++ < 200 && txt.scrollHeight > txt.clientHeight + 2) {{
    // Krymp ingress først; når den er liten nok, krymp overskriften.
    if (size > 14) {{
      size *= 0.95;
      ing.style.fontSize = size + 'px';
    }} else if (hsize > 14 && head) {{
      hsize *= 0.95;
      head.style.fontSize = hsize + 'px';
    }} else break;
  }}
}}
function fitAll() {{ for (const el of slides) fit(el); }}
window.addEventListener('resize', fitAll);
window.addEventListener('load', () => setTimeout(fitAll, 200));
// Webfontene endrer tekstens høyde etter last – kjør tilpasningen på nytt når fontene er klare.
if (document.fonts && document.fonts.ready) {{ document.fonts.ready.then(() => setTimeout(fitAll, 100)); }}
function show(n) {{
  idx = (n + SAKER.length) % SAKER.length;
  for (let k = 0; k < slides.length; k++) {{
    slides[k].classList.toggle('active', k === idx);
    const im = slides[k].querySelector('img.slide-img');
    if (!im) continue;
    const near = (k === idx) || (k === (idx + 1) % SAKER.length);
    if (near && !im.getAttribute('src')) im.src = im.dataset.src;
    if (!near && im.getAttribute('src')) im.removeAttribute('src');
  }}
  document.getElementById('counter').textContent = (idx + 1) + ' / ' + SAKER.length;
  const bar = document.getElementById('bar');
  bar.classList.remove('run'); void bar.offsetWidth;
  bar.classList.add('run');
  clearTimeout(timer);
  timer = setTimeout(() => show(idx + 1), SEK * 1000);
}}
function tick() {{ document.getElementById('clock').textContent = new Date().toLocaleTimeString('nb-NO', {{hour:'2-digit', minute:'2-digit'}}); }}
tick(); setInterval(tick, 10000);
document.addEventListener('click', () => show(idx + 1));
document.addEventListener('keydown', e => {{
  if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'Enter') show(idx + 1);
  if (e.key === 'ArrowLeft') show(idx - 1);
}});
if (!SAKER.length) {{
  // Tom bygging (midlertidig nettverks-/RSS-feil): last inn på nytt om 5 minutter i stedet for å bli stående tom.
  document.body.innerHTML = '<p style="padding:40px;font-size:2rem">Ingen nyheter ennå – prøver igjen om 5 minutter …</p>';
  setTimeout(() => location.reload(), 5 * 60 * 1000);
}} else show(0);
</script>
</body>
</html>'''

def build():
    all_items, status = [], []
    for name, fn in SOURCES:
        try:
            items = fn()
            if items is None:
                status.append((name, 0, "blokkert (403)"))
                continue
            all_items.extend(items)
            status.append((name, len(items), ""))
        except Exception as e:
            status.append((name, 0, str(e)[:80]))
    all_items = [i for i in all_items if i.get("dt")]
    all_items.sort(key=lambda i: i["dt"], reverse=True)
    mirror_images(all_items)

    now = datetime.now().astimezone().strftime("%d.%m.%Y %H:%M")
    counts = " · ".join(f"<b>{esc(n)}</b>: {c}" + (f" <span class='warn'>({esc(s)})</span>" if s else "") for n, c, s in status)
    cards = "\n".join(card(i) for i in all_items)
    page = f'''<!doctype html>
<html lang="se">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="900">
<title>Sápmi dál – samske nyheter</title>
<style>
  :root {{ --bg:#0e1116; --card:#161b23; --text:#e6e9ef; --muted:#9aa4b2; --accent:#c31e2a; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,'Segoe UI',Roboto,Arial,sans-serif; background:var(--bg); color:var(--text); }}
  header {{ padding:28px 20px 18px; text-align:center; background:linear-gradient(180deg,#141922,#0e1116); border-bottom:1px solid #232a35; }}
  header h1 {{ margin:0; font-size:1.9rem; letter-spacing:.5px; }}
  header h1 span {{ color:var(--accent); }}
  header p {{ margin:6px 0 0; color:var(--muted); font-size:.9rem; }}
  .counts {{ margin-top:10px; font-size:.8rem; color:var(--muted); }}
  .warn {{ color:#e0a13c; }}
  main {{ max-width:900px; margin:0 auto; padding:18px 14px 60px; display:grid; gap:16px; }}
  .card {{ display:flex; background:var(--card); border:1px solid #232a35; border-radius:14px; overflow:hidden; text-decoration:none; color:inherit; transition:transform .12s, border-color .12s; }}
  .card:hover {{ transform:translateY(-2px); border-color:#3a4453; }}
  .card.no-img {{ display:block; }}
  .card-img {{ width:220px; min-height:150px; object-fit:cover; object-position:center; flex-shrink:0; }}
  .card-body {{ padding:14px 18px; }}
  .meta {{ display:flex; gap:10px; align-items:center; font-size:.78rem; color:var(--muted); margin-bottom:6px; }}
  .badge {{ padding:2px 9px; border-radius:99px; font-weight:600; font-size:.72rem; color:#fff; }}
  .badge-ávvir {{ background:#1f7a4d; }}
  .badge-ságat {{ background:#b3541e; }}
  .badge-yle {{ background:#2568b3; }}
  .badge-nordsalten {{ background:#0f7d8c; }}
  .badge-nrk {{ background:#c31e2a; }}
  .badge-sr {{ background:#6d3fb3; }}
  h2 {{ margin:0 0 6px; font-size:1.08rem; line-height:1.35; }}
  .card p {{ margin:0; color:var(--muted); font-size:.88rem; line-height:1.45; }}
  footer {{ text-align:center; color:var(--muted); font-size:.78rem; padding:0 0 30px; }}
  @media (max-width:640px) {{ .card {{ flex-direction:column; }} .card-img {{ width:100%; height:auto; max-height:70vw; object-fit:cover; object-position:center; min-height:0; }} }}
</style>
</head>
<body>
<header>
  <h1>Sápmi <span>dál</span></h1>
  <p>Samske nyheter fra Ávvir, Ságat, NordSalten Avis, NRK Sápmi, Yle Sápmi og SR – samlet kronologisk</p>
  <div class="counts">{counts} · oppdatert {now} · <a href="kiosk.html" style="color:#e0a13c">kiosk-visning</a></div>
</header>
<main>
{cards}
</main>
<footer>Lenkene fører til originalartiklene. Bygd lokalt fra åpne RSS-strømmer.<br>Sist oppdatert: {now}</footer>
</body>
</html>'''
    # Feilsikkerhet: skriv aldri over eksisterende utgave med en tom bygging
    # (midlertidig RSS-/nettvikfeil). Behold da den forrige, gyldige filen.
    if not all_items and (os.path.exists(OUT) or os.path.exists(OUT_KIOSK)):
        print("  Advarsel: 0 saker hentet – beholder forrige utgave av index.html/kiosk.html/nyheter.json")
        for n, c, s in status:
            print(f"  {n}: {c}" + (f"  ({s})" if s else ""))
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    json_items = [{"title": i["title"], "link": i["link"], "desc": i.get("desc", ""),
                   "img": i.get("img", ""), "img_local": i.get("img_local", ""), "source": i["source"],
                   "published": i["dt"].astimezone().isoformat()} for i in all_items]
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"oppdatert": now, "kilder": [{"navn": n, "antall": c, "feil": s} for n, c, s in status],
                   "saker": json_items}, f, ensure_ascii=False, indent=1)
    with open(OUT_KIOSK, "w", encoding="utf-8") as f:
        f.write(kiosk_page(json_items[:25], now))
    print(f"Bygget {len(all_items)} saker -> {OUT}, {OUT_JSON} og {OUT_KIOSK}")
    for n, c, s in status:
        print(f"  {n}: {c}" + (f"  ({s})" if s else ""))

if __name__ == "__main__":
    build()