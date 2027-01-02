import os
import tempfile
import unittest
from datetime import datetime, timezone

from instaloader.lateststamps import LatestStamps


class TestLatestStampsRenameProfile(unittest.TestCase):
    def test_rename_profile_preserves_reels_timestamp(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            stamps = LatestStamps(os.path.join(tmpdir, "latest-stamps.ini"))
            timestamp = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
            stamps.set_last_reels_timestamp("oldname", timestamp)
            stamps.set_last_post_timestamp("oldname", timestamp)

            stamps.rename_profile("oldname", "newname")

            self.assertEqual(
                stamps.get_last_reels_timestamp("newname"), timestamp
            )
            self.assertEqual(
                stamps.get_last_post_timestamp("newname"), timestamp
            )


if __name__ == "__main__":
    unittest.main()
