"""Offline tests for profile identity when loading metadata."""

import unittest
from unittest.mock import Mock

from instaloader import BadResponseException, InstaloaderContext, Profile, ProfileNotExistsException


class ProfileMetadataTest(unittest.TestCase):
    def setUp(self):
        self.context = InstaloaderContext(sleep=False, quiet=True)
        self.addCleanup(self.context.close)
        self.context.username = "viewer"
        self.context.doc_id_graphql_query = Mock()
        self.context.get_page_data = Mock()
        self.profile = Profile(self.context, {"username": "example", "id": "123"})

    def test_invalid_metadata_leaves_profile_intact(self):
        for user in ({"username": "example", "pk": 456}, {"username": "example"}, {"pk": 123},
                     {"username": None, "pk": 123}, {"username": " ", "pk": 123}):
            with self.subTest(user=user):
                profile = Profile(self.context, {"username": "example", "id": "123"})
                self.context.doc_id_graphql_query.return_value = {"data": {"user": dict(user, full_name="Other")}}
                with self.assertRaises(BadResponseException):
                    _ = profile.full_name
                self.assertEqual(profile.userid, 123)
                self.assertEqual(profile.username, "example")

    def test_profile_with_only_pk_can_load_metadata(self):
        profile = Profile(self.context, {"username": "example", "pk": 123})
        self.context.doc_id_graphql_query.return_value = {"data": {"user": {"username": "example", "id": "123"}}}
        self.assertEqual(profile.userid, 123)
        self.context.doc_id_graphql_query.assert_called_once()

    def test_invalid_id_does_not_trigger_a_query(self):
        for user_id in (None, "invalid", 0):
            with self.subTest(user_id=user_id):
                profile = Profile(self.context, {"username": "example", "id": user_id})
                with self.assertRaises(BadResponseException):
                    _ = profile.full_name
        self.context.doc_id_graphql_query.assert_not_called()

    def test_retry_allows_renamed_account(self):
        self.context.doc_id_graphql_query.side_effect = [
            {"data": {"user": {"id": "456", "username": "example", "full_name": "Other"}}},
            {"data": {"user": {"pk": 123, "username": "renamed", "full_name": "Example"}}},
        ]
        with self.assertRaises(BadResponseException):
            _ = self.profile.full_name
        self.assertEqual(self.profile.full_name, "Example")
        self.assertEqual(self.profile.username, "renamed")
        self.assertEqual(self.profile.userid, 123)
        self.assertEqual(self.context.doc_id_graphql_query.call_args.args[1]["id"], "123")

    def test_logged_out_refresh_checks_user_id_not_page_id(self):
        self.context.username = None
        user = {"id": "page-id", "pk": "456", "username": "example", "full_name": "Other"}
        self.context.get_page_data.return_value = [{"xig_user_by_username": user}]
        with self.assertRaises(BadResponseException):
            _ = self.profile.full_name
        self.assertIsNone(self.profile._page_user)
        self.assertEqual(self.profile.userid, 123)
        user.update(pk=123, full_name="Example")
        self.assertEqual(self.profile.full_name, "Example")
        self.assertEqual(self.profile._page_user["id"], "page-id")

    def test_from_id_does_not_cache_wrong_user(self):
        self.context.doc_id_graphql_query.side_effect = [
            {"data": {"user": {"username": "other", "pk": 456}}},
            {"data": {"user": {"username": "example", "id": "123"}}},
        ]
        with self.assertRaises(BadResponseException):
            Profile.from_id(self.context, 123)
        self.assertNotIn(123, self.context.profile_id_cache)
        profile = Profile.from_id(self.context, 123)
        self.assertEqual(profile.userid, 123)
        self.assertIs(Profile.from_id(self.context, 123), profile)

    def test_missing_user_still_raises_profile_not_exists(self):
        self.context.doc_id_graphql_query.return_value = {"data": {"user": None}}
        with self.assertRaises(ProfileNotExistsException):
            _ = self.profile.full_name
        with self.assertRaises(ProfileNotExistsException):
            Profile.from_id(self.context, 123)
