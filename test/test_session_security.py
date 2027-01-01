import os
import pickle
import tempfile
import unittest
from unittest.mock import patch

from instaloader import Instaloader, instaloader as instaloader_module


class _ExploitPayload:
    triggered = False

    def __reduce__(self):
        return (_ExploitPayload._mark_triggered, ())

    @staticmethod
    def _mark_triggered():
        _ExploitPayload.triggered = True
        return {}


class TestSessionFileLoadingSecurity(unittest.TestCase):

    def setUp(self):
        _ExploitPayload.triggered = False

    def test_load_session_does_not_fallback_to_legacy_temp_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            default_path = os.path.join(tmpdir, "config", "session-victim")
            legacy_dir = os.path.join(tmpdir, "shared_tmp", ".instaloader-victim")
            os.makedirs(legacy_dir, exist_ok=True)
            legacy_path = os.path.join(legacy_dir, "session-victim")
            with open(legacy_path, "wb") as f:
                pickle.dump(_ExploitPayload(), f)

            loader = Instaloader()
            with patch.object(instaloader_module, "get_default_session_filename", return_value=default_path), \
                 patch.object(instaloader_module, "get_legacy_session_filename", return_value=legacy_path):
                with self.assertRaises(FileNotFoundError):
                    loader.load_session_from_file("victim")

            self.assertFalse(_ExploitPayload.triggered)

    def test_load_session_reads_default_session_file_when_present(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            default_path = os.path.join(tmpdir, "session-alice")
            with open(default_path, "wb") as f:
                pickle.dump({"sessionid": "abc123", "csrftoken": "tok123"}, f)

            loader = Instaloader()
            with patch.object(instaloader_module, "get_default_session_filename", return_value=default_path):
                loader.load_session_from_file("alice")

            self.assertEqual(loader.context.username, "alice")

    def test_load_session_reads_explicit_filename_when_provided(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_path = os.path.join(tmpdir, "custom-session")
            with open(custom_path, "wb") as f:
                pickle.dump({"sessionid": "xyz789", "csrftoken": "tok789"}, f)

            loader = Instaloader()
            loader.load_session_from_file("bob", filename=custom_path)

            self.assertEqual(loader.context.username, "bob")


if __name__ == "__main__":
    unittest.main()
