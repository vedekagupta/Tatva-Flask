# Tatva — Sanskrit Heritage

Tatva is a Flask application for exploring Sanskrit and Indian heritage through knowledge pages, maps, timelines, research content and interactive games.

## Run locally

Install dependencies:

    python -m venv .venv
    # Windows:
    .venv\Scripts\activate
    # macOS/Linux:
    # source .venv/bin/activate
    pip install -r requirements.txt

Generate a persistent Flask signing secret:

    python -c "import secrets; print(secrets.token_hex(32))"

Set the generated value as `TATVA_SECRET_KEY`.

Windows PowerShell (local HTTP only):

    $env:TATVA_SECRET_KEY = "<generated-secret>"
    $env:TATVA_COOKIE_SECURE = "false"
    python app.py

macOS/Linux (local HTTP only):

    export TATVA_SECRET_KEY="<generated-secret>"
    export TATVA_COOKIE_SECURE="false"
    python app.py

Open `http://127.0.0.1:9000/register` to create an account, then sign in at `/login`. The game is available at `/game` after authentication.

For deployment behind HTTPS, set `TATVA_COOKIE_SECURE=true`. Always set a stable, random `TATVA_SECRET_KEY` in the deployment environment. Do not commit production secrets to the repository.

## Authentication design

- Registration and login are handled by Flask routes (`/register` and `/login`).
- User records are stored in `instance/tatva_auth.sqlite3` by default. Override the path with `TATVA_AUTH_DATABASE` if needed.
- Passwords are hashed with Werkzeug's `generate_password_hash`; plaintext passwords are never stored by this implementation.
- Successful login issues a random, opaque `tatva_session` cookie. The cookie is `HttpOnly`, uses `SameSite=Lax`, and is `Secure` when `TATVA_COOKIE_SECURE=true`.
- The database stores only the SHA-256 digest of the session token, not the raw token. Sessions expire after 12 hours and are invalidated on logout.
- A separate signed Flask cookie named `tatva_csrf` carries a CSRF token. State-changing requests must submit it in a `csrf_token` form field or `X-CSRFToken` header.
- `/game`, `/api/me`, and `/api/me/badges` require a valid login. Public heritage pages and read-only content APIs remain public.
- Badges are stored per user in SQLite and can be read or added through `/api/me/badges`.

The application generates a temporary secret if `TATVA_SECRET_KEY` is absent; that invalidates signed CSRF state on restart. Configure a stable secret for any shared or deployed environment.

## Existing local accounts

The previous game prototype stored account details in each browser's `localStorage`, including plaintext passwords. Those records are not trusted and are not imported. Existing users must create a new account. The new implementation does not read or transmit old localStorage password values.

## Authentication API

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET, POST | `/register` | Public | Create an account |
| GET, POST | `/login` | Public | Sign in |
| POST | `/logout` | Authenticated + CSRF | Revoke the current session |
| GET | `/api/me` | Authenticated | Return the current user |
| GET | `/api/me/badges` | Authenticated | List the current user's badges |
| POST | `/api/me/badges` | Authenticated + CSRF | Add a badge to the current user |

Badge POST body example: `{"badge":"Silver Medal"}`. Include the `X-CSRFToken` header. The token is available in the `csrf_token` hidden field on auth forms and the `csrf-token` meta tag on the game page.

## Tests

Run authentication tests with:

    python -m unittest discover -s tests -v
