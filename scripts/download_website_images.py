#!/usr/bin/env python3
"""Download images referenced by a single webpage and package them into a ZIP."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import mimetypes
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

MAX_RESPONSE_BYTES = 25 * 1024 * 1024
REQUEST_TIMEOUT = (10, 30)
USER_AGENT = "MyMe-WebsiteImageDownloader/1.0 (+https://github.com/thitkhotauhp9x/MyMe)"
OUTPUT = Path("output")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".avif", ".svg", ".ico"}
BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".test")
session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})


def validate_public_http_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL must use http:// or https:// and include a hostname.")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith(BLOCKED_SUFFIXES):
        raise ValueError("Local or internal hostnames are not allowed.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and not address.is_global:
        raise ValueError("Private, loopback, and reserved IP addresses are not allowed.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed.")
    return url


def host_allowed(image_url: str, page_host: str, include_subdomains: bool) -> bool:
    parsed = urlparse(image_url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or not host:
        return False
    if host == page_host:
        return True
    return include_subdomains and host.endswith("." + page_host)


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.params, parsed.query, ""))


def parse_srcset(value: str) -> list[str]:
    found: list[str] = []
    for candidate in value.split(","):
        bits = candidate.strip().split()
        if bits and not bits[0].lower().startswith("data:"):
            found.append(bits[0])
    return found


def css_urls(value: str) -> list[str]:
    """Extract URL payloads from CSS url(...) expressions."""
    pattern = r"""url\(\s*(?:['"])?(.*?)(?:['"])?\s*\)"""
    found = re.findall(pattern, value or "", re.I)
    urls: list[str] = []
    for item in found:
        cleaned = item.strip().strip(chr(34) + chr(39))
        if cleaned:
            urls.append(cleaned)
    return urls

def collect_candidates(soup: BeautifulSoup, page_url: str) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []
    for img in soup.find_all("img"):
        for attribute in ("src", "data-src", "data-original", "data-lazy-src", "data-url"):
            value = img.get(attribute)
            if value:
                candidates.append((value, "img"))
        for attribute in ("srcset", "data-srcset"):
            value = img.get(attribute)
            if value:
                candidates.extend((item, "srcset") for item in parse_srcset(value))

    for source in soup.find_all("source"):
        for attribute in ("src", "srcset"):
            value = source.get(attribute)
            if value:
                items = parse_srcset(value) if attribute == "srcset" else [value]
                candidates.extend((item, "source") for item in items)

    for tag in soup.find_all(style=True):
        candidates.extend((item, "css-background") for item in css_urls(tag.get("style", "")))
    for style in soup.find_all("style"):
        candidates.extend((item, "css-background") for item in css_urls(style.get_text(" ", strip=True)))

    for link in soup.find_all("link", href=True):
        rel = {str(x).lower() for x in (link.get("rel") or [])}
        if "image_src" in rel or ("icon" in rel and str(link.get("type", "")).startswith("image/")):
            candidates.append((link["href"], "link-image"))

    result: list[tuple[str, str]] = []
    seen: set[str] = set()
    for raw, source in candidates:
        raw = str(raw).strip()
        if not raw or raw.startswith(("data:", "blob:", "javascript:")):
            continue
        absolute = normalize_url(urljoin(page_url, raw))
        if absolute not in seen:
            seen.add(absolute)
            result.append((absolute, source))
    return result


def safe_filename(url: str, index: int, content_type: str) -> str:
    parsed = urlparse(url)
    name = unquote(Path(parsed.path).name)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    extension = Path(name).suffix.lower()
    if extension not in IMAGE_EXTENSIONS:
        guessed = mimetypes.guess_extension(content_type.split(";", 1)[0].strip()) if content_type else None
        extension = guessed if guessed and guessed.lower() in IMAGE_EXTENSIONS else ".img"
    stem = Path(name).stem[:80] if name else "image"
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]
    return f"{index:04d}_{stem}_{digest}{extension}"


def main() -> int:
    raw_url = os.environ.get("INPUT_URL", "").strip()
    include_subdomains = os.environ.get("INCLUDE_SUBDOMAINS", "false").lower() == "true"
    try:
        max_images = int(os.environ.get("MAX_IMAGES", "300"))
    except ValueError as exc:
        raise SystemExit("MAX_IMAGES must be an integer.") from exc
    if not 1 <= max_images <= 1000:
        raise SystemExit("MAX_IMAGES must be between 1 and 1000.")

    page_url = validate_public_http_url(raw_url)
    image_responses: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(user_agent=USER_AGENT, viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        page.on("response", lambda response: image_responses.append(response.url)
                if response.request.resource_type == "image" and response.status < 400 else None)
        try:
            navigation = page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
            if navigation is None:
                raise SystemExit("Navigation did not return a document.")
            final_url = validate_public_http_url(page.url)
            try:
                page.wait_for_load_state("networkidle", timeout=20000)
            except PlaywrightTimeoutError:
                print("Network did not become idle; continuing after bounded wait.", flush=True)
            previous_height = 0
            stable_rounds = 0
            for _ in range(40):
                height = page.evaluate("document.documentElement.scrollHeight")
                stable_rounds = stable_rounds + 1 if height == previous_height else 0
                previous_height = height
                page.evaluate("window.scrollBy(0, Math.max(window.innerHeight * 0.8, 500))")
                page.wait_for_timeout(1000)
                if stable_rounds >= 3:
                    break
            page.evaluate("window.scrollTo(0, 0)")
            page.evaluate("""async () => {
                const imgs = Array.from(document.images);
                await Promise.race([
                    Promise.all(imgs.map(img => img.complete ? Promise.resolve() :
                        new Promise(resolve => {
                            img.addEventListener('load', resolve, {once:true});
                            img.addEventListener('error', resolve, {once:true});
                        }))),
                    new Promise(resolve => setTimeout(resolve, 15000))
                ]);
            }""")
            page.wait_for_timeout(5000)
            html = page.content()
            title = page.title()
        finally:
            context.close()
            browser.close()

    page_host = (urlparse(final_url).hostname or "").lower().rstrip(".")
    soup = BeautifulSoup(html, "html.parser")
    candidates = collect_candidates(soup, final_url)
    candidates.extend((normalize_url(url), "network-image") for url in image_responses)
    candidates = [(url, source) for url, source in candidates if host_allowed(url, page_host, include_subdomains)]
    if not candidates:
        raise SystemExit("No eligible image URLs found. JavaScript-rendered images may not be present in the HTML.")

    OUTPUT.mkdir(exist_ok=True)
    images_dir = OUTPUT / "images"
    images_dir.mkdir(exist_ok=True)
    records: list[dict[str, object]] = []
    seen_hashes: set[str] = set()

    for index, (image_url, source) in enumerate(candidates[:max_images], 1):
        record: dict[str, object] = {"url": image_url, "discovered_from": source}
        try:
            validate_public_http_url(image_url)
            with session.get(image_url, timeout=REQUEST_TIMEOUT, stream=True, allow_redirects=True) as image_response:
                image_response.raise_for_status()
                validate_public_http_url(image_response.url)
                if not host_allowed(image_response.url, page_host, include_subdomains):
                    raise ValueError("Redirected outside the allowed page domain.")
                mime = image_response.headers.get("Content-Type", "").split(";", 1)[0].lower()
                if not mime.startswith("image/"):
                    raise ValueError(f"Not an image response ({mime or 'unknown content type'}).")
                length = image_response.headers.get("Content-Length")
                if length and int(length) > MAX_RESPONSE_BYTES:
                    raise ValueError("Image exceeds the 25 MiB per-file limit.")
                chunks: list[bytes] = []
                total = 0
                for chunk in image_response.iter_content(64 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        raise ValueError("Image exceeded the 25 MiB per-file limit.")
                    chunks.append(chunk)
                data = b"".join(chunks)
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen_hashes:
                record.update(status="duplicate", sha256=digest)
            else:
                seen_hashes.add(digest)
                filename = safe_filename(image_url, index, mime)
                (images_dir / filename).write_bytes(data)
                record.update(status="downloaded", filename=filename, size_bytes=len(data), content_type=mime, sha256=digest)
        except Exception as exc:
            record.update(status="failed", error=str(exc))
        records.append(record)
        print(f"[{index}/{min(len(candidates), max_images)}] {record['status']}: {image_url}", flush=True)
        time.sleep(0.05)

    downloaded = sum(item["status"] == "downloaded" for item in records)
    manifest = {
        "page_url": final_url,
        "page_title": title or (soup.title.get_text(" ", strip=True) if soup.title else ""),
        "rendering": {"browser": "Chromium", "max_scroll_passes": 40, "final_wait_seconds": 5},
        "discovered_images": len(candidates),
        "processed_images": len(records),
        "downloaded": downloaded,
        "duplicates": sum(item["status"] == "duplicate" for item in records),
        "failed": sum(item["status"] == "failed" for item in records),
        "max_images": max_images,
        "same_domain_only": not include_subdomains,
        "records": records,
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    archive = OUTPUT / "website-images.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file in sorted(images_dir.iterdir()):
            if file.is_file():
                zf.write(file, arcname=f"images/{file.name}")
        zf.write(OUTPUT / "manifest.json", arcname="manifest.json")
    with zipfile.ZipFile(archive) as zf:
        bad = zf.testzip()
        if bad:
            raise SystemExit(f"ZIP validation failed: {bad}")

    print(f"Done: {downloaded} unique images; ZIP size {archive.stat().st_size} bytes.")
    if downloaded == 0:
        raise SystemExit("No images were successfully downloaded; inspect manifest.json.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except requests.RequestException as error:
        print(f"Network error: {error}", file=sys.stderr)
        raise SystemExit(1)
