# Music Box Capstone — Authentication Security Audit

Auditor: Armida Sanchez Garcia
Date: 2026-12-27
Branch: unit-2-auth
Environment: macOS, Flask, SQLite
Base URL: http://127.0.0.1:5005

Tests were performed against my own local application, including
auth changes that were present in the working tree.

## Password Security

Test-only account: audit403.user@example.com

- Registration: 201 Created — PASS
- Password storage: salted scrypt hash — PASS
- Stored equals raw password: False — PASS
- Minimum password length (15 characters): enforced — PASS
- Correct password: 200 OK with JWT — PASS
- Incorrect password: 401 Unauthorized — PASS

Database query:

```python
from music_box.models import User
user = User.query.filter_by(email="audit403.user@example.com").first()
print("Stored password_hash:", user.password_hash)
print("Stored equals raw password:", user.password_hash == "LocalAuditTest2026!")
```

Observed output:

```text
Stored password_hash: scrypt:32768:8:1$[REDACTED]
Stored equals raw password: False
```

Valid access tokens and password hash contents are redacted.

## Attack A — Non-existent Email

Command:

```bash
curl -i -X POST http://127.0.0.1:5005/login \
  -H "Content-Type: application/json" \
  -d '{"email":"ghost.user.999@example.com","password":"SomeWrongPassword!123"}'
```

Actual response:

```text
HTTP/1.1 401 UNAUTHORIZED
Server: Werkzeug/3.1.9 Python/3.14.3
Date: Sun, 27 Dec 2026 17:38:19 GMT
Content-Type: application/json
Content-Length: 69
Connection: close

{"code":"INVALID_CREDENTIALS","message":"Invalid email or password"}
```

Result: PASS. The API rejects unknown accounts and uses the
same generic error as incorrect passwords.

## Attack B — Invalid JWT

Command:

```bash
curl -i http://127.0.0.1:5005/me \
  -H "Authorization: Bearer totally.fake.token.123"
```

Actual response:

```text
HTTP/1.1 401 UNAUTHORIZED
Server: Werkzeug/3.1.9 Python/3.14.3
Date: Sun, 27 Dec 2026 17:40:10 GMT
Content-Type: application/json
Content-Length: 68
Connection: close

{"code":"UNAUTHORIZED","message":"Missing or invalid access token"}
```

Result: PASS. Invalid tokens cannot access protected resources.

## Additional Access Control Tests

- GET /me without token: 401 Unauthorized — PASS
- GET /admin/health with valid regular-user token:
  403 Forbidden — PASS

Both responses follow the consistent JSON error structure
containing code and message.

## Conclusion

All eight security checks passed. Authentication and
authorization behaved as expected for the tested scenarios.

Next hardening priority: login rate limiting and automated
security regression tests.

