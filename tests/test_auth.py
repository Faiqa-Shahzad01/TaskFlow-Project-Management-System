import unittest

from backend.auth import create_token, decode_token, hash_password, password_needs_rehash, verify_password


class AuthTests(unittest.TestCase):
    def test_password_hash_round_trip(self):
        stored = hash_password("correct horse battery")
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        self.assertTrue(verify_password("correct horse battery", stored))
        self.assertFalse(verify_password("wrong password", stored))
        self.assertFalse(password_needs_rehash(stored))

    def test_legacy_password_hash_is_still_supported(self):
        import hashlib
        salt = "legacy-salt"
        password = "legacy password"
        stored = f"{salt}:{hashlib.sha256(f'{salt}{password}'.encode()).hexdigest()}"
        self.assertTrue(verify_password(password, stored))
        self.assertTrue(password_needs_rehash(stored))

    def test_token_signature_is_verified(self):
        token = create_token(7, "person@example.com")
        payload = decode_token(token)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], "7")
        tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
        self.assertIsNone(decode_token(tampered))
        self.assertIsNone(decode_token("not.a.token"))


if __name__ == "__main__":
    unittest.main()
