import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beauty_filter import feather, process_frame


class BeautyFilterTests(unittest.TestCase):
    def test_feather_returns_float_mask_in_unit_range(self):
        mask = np.zeros((32, 32), dtype=np.uint8)
        mask[8:24, 8:24] = 255
        result = feather(mask)
        self.assertEqual(result.shape, mask.shape)
        self.assertTrue(np.issubdtype(result.dtype, np.floating))
        self.assertGreaterEqual(float(result.min()), 0.0)
        self.assertLessEqual(float(result.max()), 1.0)

    def test_no_face_leaves_frame_unchanged(self):
        frame = np.full((120, 160, 3), 127, dtype=np.uint8)
        original = frame.copy()
        cascade = cv2.CascadeClassifier()
        result = process_frame(frame, None, cascade, 1.0)
        np.testing.assert_array_equal(result, original)

    def test_zero_strength_leaves_frame_unchanged(self):
        frame = np.full((120, 160, 3), 127, dtype=np.uint8)
        original = frame.copy()
        cascade = cv2.CascadeClassifier()
        result = process_frame(frame, (20, 10, 100, 100), cascade, 0.0)
        np.testing.assert_array_equal(result, original)


if __name__ == "__main__":
    unittest.main()
