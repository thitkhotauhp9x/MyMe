#!/usr/bin/env python3
"""Render one webpage, discover real image assets, and build a ZIP archive."""
from __future__ import annotations
import hashlib, ipaddress, json, mimetypes, os, re, sys, zipfile
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse, urlunparse
from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

MAX_RESPONSE_BYTES=25*1024*1024
OUTPUT=Path("output")
IMAGE_EXTENSIONS={".jpg",".jpeg",".png",".gif",".webp",".bmp",".tif",".tiff",".avif",".svg",".ico"}
PLACEHOLDER_RE=re.compile(r"placeholder|spacer|blank\.(?:gif|png)|transparent|1x1|loading[-_]?(?:gif|image)",re.I)
FAVICON_RE=re.compile(r"(?:^|[/_-])favicon(?:[/_.-]|$)|apple-touch-icon",re.I)
USER_AGENT="MyMe-WebsiteImageDownloader/2.0 (+https://github.com/thitkhotauhp9x/MyMe)"

def validate_public_http_url(url:str)->str:
    p=urlparse(url)
    if p.scheme not in {"http","https"} or not p.hostname: raise ValueError("URL must use http:// or https:// and include a hostname.")
    host=p.hostname.lower().rstrip(".")
    if p.username or p.password: raise ValueError("URLs containing embedded credentials are not allowed.")
    if host=="localhost" or host.endswith((".local",".internal",".localhost",".test")): raise ValueError("Local or internal hostnames are not allowed.")
    try: ip=ipaddress.ip_address(host)
    except ValueError: ip=None
    if ip and not ip.is_global: raise ValueError("Private, loopback, and reserved IP addresses are not allowed.")
    return url

def normalize_url(url:str)->str:
    p=urlparse(url); return urlunparse((p.scheme,p.netloc,p.path or "/",p.params,p.query,""))

def parse_srcset(value:str)->list[str]:
    """Return only the highest declared srcset candidate."""
    candidates=[]
    for part in value.split(","):
        bits=part.strip().split()
        if not bits or bits[0].startswith("data:"): continue
        m=re.fullmatch(r"(\d+(?:\.\d+)?)(w|x)",bits[1] if len(bits)>1 else "1x")
        rank=float(m.group(1)) if m else 1.0
        if m and m.group(2)=="x": rank*=10000
        candidates.append((rank,bits[0]))
    return [max(candidates,key=lambda x:x[0])[1]] if candidates else []

def css_urls(value:str)->list[str]:
    return [m[1].strip().strip("\"'") for m in re.findall(r"url\(\s*(['\"]?)(.*?)\1\s*\)",value or "",re.I) if m[1].strip()]

def collect_candidates(soup:BeautifulSoup,page_url:str)->list[tuple[str,str]]:
    found=[]
    def add(value,source):
        if not value: return
        raw=str(value).strip()
        if not raw or raw.startswith(("data:","blob:","javascript:")): return
        absolute=normalize_url(urljoin(page_url,raw))
        if urlparse(absolute).scheme in {"http","https"}: found.append((absolute,source))
    for img in soup.find_all("img"):
        for attr in ("src","data-src","data-original","data-lazy-src","data-lazyload","data-url","data-echo"): add(img.get(attr),f"img:{attr}")
        for attr in ("srcset","data-srcset","data-lazy-srcset"):
            for candidate in parse_srcset(str(img.get(attr) or "")): add(candidate,f"img:{attr}")
        picture=img.find_parent("picture")
        if picture:
            for source in picture.find_all("source"):
                add(source.get("src"),"picture:source")
                for candidate in parse_srcset(str(source.get("srcset") or "")): add(candidate,"picture:srcset")
    for source in soup.find_all("source"):
        add(source.get("src"),"source:src")
        for candidate in parse_srcset(str(source.get("srcset") or "")): add(candidate,"source:srcset")
    for tag in soup.find_all(style=True):
        for value in css_urls(str(tag.get("style",""))): add(value,"css:inline-background")
    for style in soup.find_all("style"):
        for value in css_urls(style.get_text(" ",strip=True)): add(value,"css:stylesheet-background")
    for meta in soup.find_all("meta"):
        if str(meta.get("property","")).lower() in {"og:image","og:image:url","twitter:image"}: add(meta.get("content"),"meta:preview")
    unique={}
    for url,source in found: unique.setdefault(url,source)
    return list(unique.items())

def safe_filename(url:str,index:int,content_type:str)->str:
    name=re.sub(r"[^A-Za-z0-9._-]+","_",unquote(Path(urlparse(url).path).name)).strip("._")
    ext=Path(name).suffix.lower()
    if ext not in IMAGE_EXTENSIONS:
        guessed=mimetypes.guess_extension(content_type.split(";",1)[0].strip()) if content_type else None
        ext=guessed.lower() if guessed and guessed.lower() in IMAGE_EXTENSIONS else ".img"
    stem=Path(name).stem[:80] if name else "image"
    return f"{index:04d}_{stem}_{hashlib.sha256(url.encode()).hexdigest()[:10]}{ext}"

def host_allowed(url,page_host,include_subdomains,extra_hosts):
    p=urlparse(url); host=(p.hostname or "").lower().rstrip(".")
    return p.scheme in {"http","https"} and bool(host) and (host==page_host or (include_subdomains and host.endswith("."+page_host)) or host in extra_hosts)

def main()->int:
    page_url=validate_public_http_url(os.environ.get("INPUT_URL","").strip())
    max_images=int(os.environ.get("MAX_IMAGES","300")); min_dimension=int(os.environ.get("MIN_IMAGE_DIMENSION","64"))
    if not 1<=max_images<=1000: raise SystemExit("MAX_IMAGES must be between 1 and 1000.")
    if not 1<=min_dimension<=2000: raise SystemExit("MIN_IMAGE_DIMENSION must be between 1 and 2000.")
    include_subdomains=os.environ.get("INCLUDE_SUBDOMAINS","false").lower()=="true"
    extra_hosts={h.strip().lower().rstrip(".") for h in os.environ.get("ALLOWED_IMAGE_HOSTS","").split(",") if h.strip()}
    network_images=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        context=browser.new_context(user_agent=USER_AGENT,viewport={"width":1440,"height":1000})
        page=context.new_page()
        page.on("response",lambda r:network_images.append(r.url) if r.request.resource_type=="image" and r.status<400 else None)
        try:
            response=page.goto(page_url,wait_until="domcontentloaded",timeout=60000)
            if response is None: raise SystemExit("Navigation did not return a document.")
            final_url=validate_public_http_url(page.url)
            try: page.wait_for_load_state("networkidle",timeout=20000)
            except PlaywrightTimeoutError: print("Network remained active; continuing with bounded lazy-load capture.",flush=True)
            # Capture image references repeatedly while traversing the whole document.
            # Stable document height alone is not enough: lazy-loaded images may appear
            # without changing the page height.
            dom_images=[]
            capture_js = r"""() => {
              const out=[], add=(url,source)=>{if(url)out.push({url,source});};
              const attrs=['src','data-src','data-original','data-lazy-src','data-lazyload','data-url','data-echo','data-image','data-full','data-large_image','data-original-src'];
              const sets=['srcset','data-srcset','data-lazy-srcset'];
              for(const img of document.querySelectorAll('img')){
                add(img.currentSrc,'dom:currentSrc');
                for(const key of attrs)add(img.getAttribute(key),'dom:'+key);
                for(const key of sets)for(const part of (img.getAttribute(key)||'').split(','))add(part.trim().split(/\s+/)[0],'dom:'+key);
              }
              for(const el of document.querySelectorAll('source')){
                add(el.getAttribute('src'),'dom:source-src');
                for(const key of sets)for(const part of (el.getAttribute(key)||'').split(','))add(part.trim().split(/\s+/)[0],'dom:source-'+key);
              }
              for(const el of document.querySelectorAll('*')){
                const bg=getComputedStyle(el).backgroundImage;
                if(bg&&bg!=='none')for(const m of bg.matchAll(/url\(["']?(.*?)["']?\)/g))add(m[1],'dom:computed-background');
              }
              return out;
            }"""
            previous_height=-1
            previous_image_count=-1
            stable=0
            max_passes=180
            for pass_no in range(max_passes):
                page.evaluate("""() => {
                  for (const img of document.images) {
                    img.loading='eager';
                    img.setAttribute('fetchpriority','high');
                  }
                }""")
                dom_images.extend(page.evaluate(capture_js))
                height,image_count=page.evaluate("""() => [
                  document.documentElement.scrollHeight,
                  document.querySelectorAll('img, picture source').length
                ]""")
                at_bottom=page.evaluate("() => window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 5")
                if height==previous_height and image_count==previous_image_count and at_bottom:
                    stable+=1
                else:
                    stable=0
                previous_height,previous_image_count=height,image_count
                page.evaluate("window.scrollBy(0,Math.max(window.innerHeight*0.8,500))")
                page.wait_for_timeout(900)
                if pass_no % 8 == 7:
                    try: page.wait_for_load_state("networkidle",timeout=2500)
                    except PlaywrightTimeoutError: pass
                if stable>=12:
                    break
            # Revisit the page boundaries to trigger deferred intersection observers.
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(1200)
            for _ in range(3):
                page.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)")
                page.wait_for_timeout(1200)
                dom_images.extend(page.evaluate(capture_js))
            html,title,status=page.content(),page.title(),response.status
        finally:
            context.close(); browser.close()
    page_host=(urlparse(final_url).hostname or "").lower().rstrip(".")
    candidates=collect_candidates(BeautifulSoup(html,"html.parser"),final_url)
    candidates.extend((normalize_url(str(x["url"])),str(x["source"])) for x in dom_images if x.get("url"))
    candidates.extend((normalize_url(u),"network:response") for u in network_images)
    candidate_hosts={}
    for url,_source in candidates:
        host=(urlparse(url).hostname or "").lower().rstrip(".")
        if host: candidate_hosts[host]=candidate_hosts.get(host,0)+1
    external_hosts={host for host in candidate_hosts if host!=page_host and not (include_subdomains and host.endswith("."+page_host))}
    unique={}
    for url,source in candidates:
        if host_allowed(url,page_host,include_subdomains,extra_hosts): unique.setdefault(url,source)
    print(f"Candidate URLs: {len(set(url for url,_ in candidates))}; allowed URLs: {len(unique)}",flush=True)
    print("External image hosts detected (add exact hostnames to allowed_image_hosts if trusted): "+", ".join(f"{h} ({candidate_hosts[h]})" for h in sorted(external_hosts)),flush=True)
    OUTPUT.mkdir(exist_ok=True); image_dir=OUTPUT/"images"; image_dir.mkdir(exist_ok=True)
    records=[]; hashes=set(); downloaded=0
    with sync_playwright() as pw:
        request=pw.request.new_context(user_agent=USER_AGENT,extra_http_headers={"Referer":final_url})
        try:
            for index,(url,source) in enumerate(list(unique.items())[:max_images],1):
                record={"url":url,"discovered_from":source}
                try:
                    validate_public_http_url(url)
                    if PLACEHOLDER_RE.search(urlparse(url).path): raise ValueError("Placeholder/spacer asset skipped.")
                    if FAVICON_RE.search(urlparse(url).path): raise ValueError("Favicon skipped; not page content.")
                    result=request.get(url,timeout=30000,max_redirects=5)
                    if not result.ok: raise ValueError(f"HTTP {result.status}")
                    validate_public_http_url(result.url)
                    if not host_allowed(result.url,page_host,include_subdomains,extra_hosts): raise ValueError("Redirected outside the allowed host list.")
                    mime=result.headers.get("content-type","").split(";",1)[0].lower()
                    if not mime.startswith("image/"): raise ValueError(f"Not an image response ({mime or 'unknown content type'}).")
                    data=result.body()
                    if not data: raise ValueError("Empty image response.")
                    if len(data)>MAX_RESPONSE_BYTES: raise ValueError("Image exceeds the 25 MiB per-file limit.")
                    digest=hashlib.sha256(data).hexdigest()
                    if digest in hashes: record.update(status="duplicate",sha256=digest)
                    else:
                        width=height=None
                        try:
                            from PIL import Image
                            import io
                            with Image.open(io.BytesIO(data)) as image: width,height=image.size
                        except Exception: pass
                        if width is not None and height is not None and (width<min_dimension or height<min_dimension): raise ValueError(f"Image too small ({width}x{height}; minimum {min_dimension}px).")
                        hashes.add(digest); filename=safe_filename(url,index,mime); (image_dir/filename).write_bytes(data); downloaded+=1
                        record.update(status="downloaded",filename=filename,size_bytes=len(data),content_type=mime,sha256=digest,width=width,height=height)
                except Exception as exc:
                    record.update(status="skipped" if "skipped" in str(exc) or "too small" in str(exc) else "failed",error=str(exc))
                records.append(record); print(f"[{index}/{min(len(unique),max_images)}] {record['status']}: {url}",flush=True)
        finally: request.dispose()
    manifest={"version":2,"page_url":final_url,"page_title":title,"http_status":status,
      "rendering":{"browser":"Chromium","max_scroll_passes":60,"lazy_load_wait_seconds":2.5},
      "discovered_images":len(unique),"processed_images":len(records),"downloaded":downloaded,
      "duplicates":sum(x["status"]=="duplicate" for x in records),"skipped":sum(x["status"]=="skipped" for x in records),
      "failed":sum(x["status"]=="failed" for x in records),"max_images":max_images,"minimum_dimension_px":min_dimension,
      "allowed_extra_hosts":sorted(extra_hosts),"candidate_host_counts":dict(sorted(candidate_hosts.items())),
      "external_hosts_detected":sorted(external_hosts),"external_candidate_count":sum(candidate_hosts[h] for h in external_hosts),"records":records}
    (OUTPUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    archive=OUTPUT/"website-images.zip"
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zf:
        for file in sorted(image_dir.iterdir()):
            if file.is_file(): zf.write(file,arcname=f"images/{file.name}")
        zf.write(OUTPUT/"manifest.json",arcname="manifest.json")
    with zipfile.ZipFile(archive) as zf:
        bad=zf.testzip()
        if bad: raise SystemExit(f"ZIP validation failed: {bad}")
    print(f"Summary: discovered={len(unique)}, downloaded={downloaded}, skipped={manifest['skipped']}, failed={manifest['failed']}")
    if downloaded==0: raise SystemExit("No qualifying content image downloaded; inspect manifest.json and browser diagnostics.")
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except (ValueError,TypeError) as error:
        print(f"Input error: {error}",file=sys.stderr); raise SystemExit(2)
