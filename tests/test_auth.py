import os
import re
import sqlite3
import tempfile
import unittest

from app import app


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "auth.sqlite3")
        app.config.update(
            TESTING=True,
            AUTH_DATABASE=self.database_path,
            AUTH_COOKIE_SECURE=False,
            SECRET_KEY="test-only-secret",
        )
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def csrf_token(self, path="/login"):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        match = re.search(
            r'name="csrf_token" value="([^"]+)"',
            response.get_data(as_text=True),
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def register_user(self):
        token = self.csrf_token("/register")
        return self.client.post(
            "/register",
            data={
                "csrf_token": token,
                "username": "tatva_user",
                "email": "tatva@example.com",
                "password": "a-strong-test-password",
            },
        )

    def login_user(self):
        response = self.register_user()
        self.assertEqual(response.status_code, 302)
        token = self.csrf_token("/login")
        return self.client.post(
            "/login",
            data={
                "csrf_token": token,
                "username": "tatva_user",
                "password": "a-strong-test-password",
            },
        )

    def test_registration_stores_password_hash_not_plaintext(self):
        response = self.register_user()
        self.assertEqual(response.status_code, 302)
        with sqlite3.connect(self.database_path) as db:
            row = db.execute(
                "SELECT password_hash FROM users WHERE username = ?",
                ("tatva_user",),
            ).fetchone()
        self.assertIsNotNone(row)
        self.assertNotEqual(row[0], "a-strong-test-password")
        self.assertTrue(row[0].startswith("scrypt:"))

    def test_game_requires_authentication(self):
        response = self.client.get("/game")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_login_protects_game_and_logout_revokes_session(self):
        response = self.login_user()
        self.assertEqual(response.status_code, 302)
        self.assertIn("/game", response.headers["Location"])
        game = self.client.get("/game")
        self.assertEqual(game.status_code, 200)
        self.assertIn('name="csrf-token"', game.get_data(as_text=True))
        me = self.client.get("/api/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["username"], "tatva_user")
        csrf = re.search(
            r'<meta name="csrf-token" content="([^"]+)"',
            game.get_data(as_text=True),
        ).group(1)
        logout = self.client.post("/logout", headers={"X-CSRFToken": csrf})
        self.assertEqual(logout.status_code, 302)
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.assertEqual(self.client.get("/game").status_code, 302)

    def test_state_changing_request_requires_csrf(self):
        response = self.client.post(
            "/login",
            data={"username": "nobody", "password": "not-a-password"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "CSRF validation failed")

    def test_badges_are_persisted_per_authenticated_user(self):
        self.assertEqual(self.login_user().status_code, 302)
        game = self.client.get("/game")
        csrf = re.search(
            r'<meta name="csrf-token" content="([^"]+)"',
            game.get_data(as_text=True),
        ).group(1)
        created = self.client.post(
            "/api/me/badges",
            json={"badge": "Silver Medal"},
            headers={"X-CSRFToken": csrf},
        )
        self.assertEqual(created.status_code, 201)
        listed = self.client.get("/api/me/badges")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.get_json()["badges"][0]["name"], "Silver Medal")

    def test_badge_api_requires_authentication(self):
        self.assertEqual(self.client.get("/api/me/badges").status_code, 401)


if __name__ == "__main__":
    unittest.main()
