import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import download_website_images as downloader


class WebsiteImageDownloaderTests(unittest.TestCase):
    def test_srcset_prefers_largest_width(self):
        self.assertEqual(downloader.parse_srcset("small.jpg 320w, medium.jpg 800w, large.jpg 1600w"), ["large.jpg"])

    def test_srcset_prefers_density_descriptor(self):
        self.assertEqual(downloader.parse_srcset("one.jpg 1x, two.jpg 2x"), ["two.jpg"])

    def test_collects_lazy_attributes_and_social_image(self):
        from bs4 import BeautifulSoup
        html = """<img data-src="/photo.jpg" data-srcset="/small.jpg 300w, /large.jpg 1200w">
                  <meta property="og:image" content="/preview.jpg">"""
        result = downloader.collect_candidates(BeautifulSoup(html, "html.parser"), "https://example.com/page")
        urls = {url for url, _ in result}
        self.assertIn("https://example.com/photo.jpg", urls)
        self.assertIn("https://example.com/large.jpg", urls)
        self.assertIn("https://example.com/preview.jpg", urls)
        self.assertNotIn("https://example.com/small.jpg", urls)

    def test_excludes_favicon_and_placeholder_paths(self):
        self.assertRegex("/wp-content/lazy_placeholder.gif", downloader.PLACEHOLDER_RE)
        self.assertRegex("/favicon-32x32.png", downloader.FAVICON_RE)
        self.assertNotRegex("/uploads/gallery/photo-01.jpg", downloader.PLACEHOLDER_RE)

    def test_host_allowlist_is_explicit(self):
        self.assertFalse(downloader.host_allowed("https://cdn.example.net/a.jpg", "example.com", False, set()))
        self.assertTrue(downloader.host_allowed("https://cdn.example.net/a.jpg", "example.com", False, {"cdn.example.net"}))
        self.assertTrue(downloader.host_allowed("https://img.example.com/a.jpg", "example.com", True, set()))


if __name__ == "__main__":
    unittest.main()
