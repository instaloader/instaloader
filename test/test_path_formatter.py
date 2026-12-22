import unittest
from unittest.mock import patch

from instaloader.instaloader import _PostPathFormatter


class TestWindowsPathFormatting(unittest.TestCase):
    def test_reserved_device_names_with_multiple_extensions(self):
        for original, expected in (
            ('aux.redkop.extra', 'aux_.redkop.extra'),
            ('COM1.foo.bar', 'COM1_.foo.bar'),
            ('lpt9.foo.bar', 'lpt9_.foo.bar'),
            ('NUL.foo.bar', 'NUL_.foo.bar'),
        ):
            with self.subTest(original=original):
                self.assertEqual(_PostPathFormatter.sanitize_path(original, True), expected)

    def test_existing_sanitization_and_ordinary_names(self):
        for original, expected in (
            ('AUX', 'AUX_'),
            ('aux.redkop', 'aux_.redkop'),
            ('COM10.foo.bar', 'COM10.foo.bar'),
            ('normal.foo.bar', 'normal.foo.bar'),
            ('CON.foo.', 'CON_.foo\u2024'),
        ):
            with self.subTest(original=original):
                self.assertEqual(_PostPathFormatter.sanitize_path(original, True), expected)

    def test_directory_pattern_formats_reserved_target(self):
        formatter = _PostPathFormatter(None, True)
        self.assertEqual(formatter.format('{target}', target='aux.redkop.extra'), 'aux_.redkop.extra')

    @patch('instaloader.instaloader.platform.system', return_value='Linux')
    def test_unforced_linux_path_is_unchanged(self, _system):
        self.assertEqual(_PostPathFormatter.sanitize_path('aux.redkop.extra'), 'aux.redkop.extra')
