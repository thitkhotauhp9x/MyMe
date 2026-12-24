# Website Image Downloader v2

Run the **Download Website Images** workflow to render one webpage with Chromium, discover its image assets, and package qualifying images into a ZIP artifact.

## Run it

1. Open [Actions → Download Website Images](https://github.com/thitkhotauhp9x/MyMe/actions/workflows/download-website-images.yml).
2. Select **Run workflow** and enter the full page URL.
3. Set the maximum image count (default 300; maximum 1000).
4. Set the minimum width and height (default 64 px) to filter icons and tiny assets.
5. Enable subdomains only when appropriate. For the supplied gallery, `i.postimg.cc` is pre-filled in allowed_image_hosts because its images are hosted on Postimages. For other CDNs, add each exact hostname (comma-separated).
6. Optionally enable **Export PDF and fixed-layout EPUB** (`export_epub`) to create a PDF from the downloaded images, then convert that PDF into an EPUB 3 book. The option is off by default.
7. Download the website-images artifact from the completed run.

The artifact contains `website-images.zip` and `manifest.json`. When `export_epub` is enabled, it also contains `website-images.pdf` and `website-images.epub`.

The PDF places each downloaded image on its own page in natural filename order, preserving its aspect ratio without cropping. The EPUB is fixed-layout (EPUB 3 pre-paginated): each PDF page becomes one full-page image, so the visual layout is preserved but text is not selectable or reflowable. The PDF is retained as an intermediate and as a separate artifact.

## v2 improvements

- Renders JavaScript with Chromium and scrolls the page to trigger common lazy-loading implementations.
- Collects currentSrc, src, lazy-load data-* attributes, srcset, picture sources, computed CSS backgrounds, network image responses, and Open Graph preview images.
- Selects the highest declared srcset resolution instead of downloading every size.
- Skips common placeholder/spacer assets, favicons, and images below the configured minimum dimensions.
- Uses Playwright's request context for downloads and sends the page Referer.
- Allows exact CDN hostnames through an explicit allowlist; `i.postimg.cc` is pre-approved in this workflow for the supplied gallery, while other sites remain same-host by default.
- Fails the workflow when no qualifying content image was downloaded, even if a ZIP could otherwise be created.
- Optional `export_epub` converts the downloaded image set to a multipage PDF and then to a fixed-layout EPUB 3 package. It verifies the page counts and EPUB archive structure; SVG images are rasterized during PDF creation.

## Scope and safety

- Processes only the supplied page; it does not crawl linked pages.
- Does not bypass authentication, paywalls, bot checks, or access controls.
- Private, loopback, reserved, and local hostnames/IPs are rejected; redirects are checked against the allowed hosts.
- Maximum 1000 candidates, 25 MiB per image, 25-minute job timeout, and 7-day artifact retention.
- Use only for images you are authorized to download. Respect copyright, site terms, and access policies.

## Troubleshooting

If the page displays images from a separate CDN, add that exact hostname to allowed_image_hosts. If the site requires a login, this workflow will not bypass it. If the browser sees only a consent page, bot challenge, or empty gallery, inspect the run log and manifest.json; the downloader intentionally does not claim success when no qualifying images are available.
