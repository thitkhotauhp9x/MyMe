# Website Image Downloader

Run the **Download Website Images** workflow to collect images referenced by one webpage and package them as a ZIP artifact.

## Run it

1. Open [Actions → Download Website Images](https://github.com/thitkhotauhp9x/MyMe/actions/workflows/download-website-images.yml).
2. Select **Run workflow**.
3. Enter the full page URL, including `https://`.
4. Optionally change the maximum image count (default 300; maximum 1000).
5. Enable subdomains only when images are hosted on subdomains of the page's domain.
6. Open the completed run and download the **website-images** artifact.

The ZIP contains an `images/` directory and `manifest.json`. The manifest records URLs, discovered source attributes, duplicate hashes, failures and counts.

## Scope and limitations

- Processes the supplied page only; it does not crawl linked pages.
- Parses HTML image tags, `srcset`, common lazy-load attributes, CSS `url(...)`, and image/icon links.
- Does not execute JavaScript. Images injected only after scripts run may not be discovered.
- Downloads same-host image URLs by default. Optional subdomain support is limited to subdomains of the page host.
- Skips data/blob URLs, non-image responses, duplicate contents, and files larger than 25 MiB.
- Requires public HTTP(S) access; does not bypass login, paywalls, bot checks, or access controls.
- Use only for images you are authorized to download. Respect copyright, site terms, and access policies.

## Resource limits

- Up to 1000 discovered image URLs per run.
- Up to 25 MiB per image.
- GitHub Actions job timeout: 20 minutes.
- Artifact retention: 7 days.
