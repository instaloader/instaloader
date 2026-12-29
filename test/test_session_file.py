import os
import pickle
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import instaloader.instaloader as instaloader_mod
from instaloader import Instaloader
from instaloader.__main__ import _main
from instaloader.instaloader import get_default_session_filename, get_legacy_session_filename


def _write_session_file(path: Path, cookies: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as sessionfile:
        pickle.dump(cookies, sessionfile)


class TestLoadSessionFromFile(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.tmp_path = Path(self._tmpdir.name)
        self.config_root = self.tmp_path / "config"
        self.shared_tmp = self.tmp_path / "shared_tmp"
        self.shared_tmp.mkdir(parents=True, exist_ok=True)

        env_patcher = patch.dict(
            os.environ,
            {
                "XDG_CONFIG_HOME": str(self.config_root),
                "LOCALAPPDATA": str(self.config_root),
            },
        )
        env_patcher.start()
        self.addCleanup(env_patcher.stop)

        tempdir_patcher = patch.object(
            instaloader_mod.tempfile,
            "gettempdir",
            return_value=str(self.shared_tmp),
        )
        tempdir_patcher.start()
        self.addCleanup(tempdir_patcher.stop)

        getuser_patcher = patch.object(
            instaloader_mod.getpass,
            "getuser",
            return_value="testuser",
        )
        getuser_patcher.start()
        self.addCleanup(getuser_patcher.stop)

    def _create_legacy_sentinel(self, username: str) -> Path:
        legacy_file = self.shared_tmp / ".instaloader-testuser" / f"session-{username.lower()}"
        _write_session_file(
            legacy_file,
            {"csrftoken": "legacy-sentinel-csrf", "sessionid": "legacy-sentinel-sid"},
        )
        self.assertTrue(os.path.exists(get_legacy_session_filename(username)))
        return legacy_file

    def test_load_session_from_file_does_not_fallback_to_legacy_temp_file(self) -> None:
        """When default session file is absent, do not open or unpickle the legacy temp-dir path."""
        username = "alice"
        expected_default_path = get_default_session_filename(username)
        self.assertFalse(Path(expected_default_path).exists())

        self._create_legacy_sentinel(username)

        with Instaloader(quiet=True) as loader:
            with (
                patch("builtins.open", wraps=open) as open_spy,
                patch.object(
                    loader.context,
                    "load_session_from_file",
                    wraps=loader.context.load_session_from_file,
                ) as context_load_spy,
                patch("instaloader.instaloadercontext.pickle.load", wraps=pickle.load) as pickle_load_spy,
            ):
                with self.assertRaises(FileNotFoundError) as exc_info:
                    loader.load_session_from_file(username)

            self.assertEqual(exc_info.exception.filename, expected_default_path)
            open_spy.assert_called_once_with(expected_default_path, "rb")
            context_load_spy.assert_not_called()
            pickle_load_spy.assert_not_called()
            self.assertFalse(loader.context.is_logged_in)
            self.assertIsNone(loader.context.username)

    def test_load_session_from_file_loads_default_session_file(self) -> None:
        """When filename is None and the default config session file exists, load it cleanly."""
        username = "alice"
        default_file = Path(get_default_session_filename(username))
        _write_session_file(
            default_file,
            {"csrftoken": "default-csrf", "sessionid": "default-sid"},
        )
        self._create_legacy_sentinel(username)

        with Instaloader(quiet=True) as loader:
            loader.load_session_from_file(username)
            self.assertTrue(loader.context.is_logged_in)
            self.assertEqual(loader.context.username, username)
            self.assertEqual(
                loader.save_session(),
                {"csrftoken": "default-csrf", "sessionid": "default-sid"},
            )

    def test_load_session_from_file_loads_explicit_filename(self) -> None:
        """Explicit filename continues to load cleanly regardless of default or legacy paths."""
        username = "alice"
        explicit_file = self.tmp_path / "custom" / "session-explicit"
        _write_session_file(
            explicit_file,
            {"csrftoken": "explicit-csrf", "sessionid": "explicit-sid"},
        )
        self._create_legacy_sentinel(username)

        with Instaloader(quiet=True) as loader:
            loader.load_session_from_file(username, filename=str(explicit_file))
            self.assertTrue(loader.context.is_logged_in)
            self.assertEqual(loader.context.username, username)
            self.assertEqual(
                loader.save_session(),
                {"csrftoken": "explicit-csrf", "sessionid": "explicit-sid"},
            )

    def test_load_session_from_file_explicit_missing_raises_file_not_found(self) -> None:
        """Missing explicit filename raises FileNotFoundError and never touches legacy temp path."""
        username = "alice"
        missing_explicit = self.tmp_path / "custom" / "does-not-exist"
        self._create_legacy_sentinel(username)

        with Instaloader(quiet=True) as loader:
            with (
                patch.object(
                    loader.context,
                    "load_session_from_file",
                    wraps=loader.context.load_session_from_file,
                ) as context_load_spy,
                patch("instaloader.instaloadercontext.pickle.load", wraps=pickle.load) as pickle_load_spy,
            ):
                with self.assertRaises(FileNotFoundError) as exc_info:
                    loader.load_session_from_file(username, filename=str(missing_explicit))

            self.assertEqual(exc_info.exception.filename, str(missing_explicit))
            context_load_spy.assert_not_called()
            pickle_load_spy.assert_not_called()
            self.assertFalse(loader.context.is_logged_in)

    def test_main_login_without_sessionfile_ignores_legacy_temp_file(self) -> None:
        """CLI _main with --login catches FileNotFoundError and never unpickles legacy temp file."""
        username = "alice"
        expected_default_path = get_default_session_filename(username)
        self.assertFalse(Path(expected_default_path).exists())
        self._create_legacy_sentinel(username)

        with Instaloader(quiet=True) as loader:
            with (
                patch("builtins.open", wraps=open) as open_spy,
                patch.object(
                    loader.context,
                    "load_session_from_file",
                    wraps=loader.context.load_session_from_file,
                ) as context_load_spy,
                patch("instaloader.instaloadercontext.pickle.load", wraps=pickle.load) as pickle_load_spy,
                patch.object(loader.context, "log", wraps=loader.context.log) as log_spy,
                patch.object(loader, "interactive_login") as interactive_login_mock,
                patch.object(loader, "test_login", return_value=None) as test_login_mock,
            ):
                _main(loader, [], username=username, sessionfile=None)

            open_spy.assert_called_once_with(expected_default_path, "rb")
            context_load_spy.assert_not_called()
            pickle_load_spy.assert_not_called()
            interactive_login_mock.assert_called_once_with(username)
            test_login_mock.assert_not_called()
            log_spy.assert_any_call("Session file does not exist yet - Logging in.")
            self.assertFalse(loader.context.is_logged_in)

    def test_get_legacy_session_filename_remains_exported(self) -> None:
        """Backward-compatibility helper remains exported without affecting default loading."""
        with (
            patch.object(instaloader_mod.tempfile, "gettempdir", return_value="/mock-temp"),
            patch.object(instaloader_mod.getpass, "getuser", return_value="Alice"),
        ):
            self.assertEqual(
                get_legacy_session_filename("Bob"),
                "/mock-temp/.instaloader-alice/session-bob",
            )


if __name__ == "__main__":
    unittest.main()
