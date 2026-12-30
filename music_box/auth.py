from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt

from flask import current_app, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash

from .api_common import bp, _error
from .extensions import db
from .models import User

def _unauthorized():
    return jsonify(
        code="UNAUTHORIZED",
        message="Missing or invalid access token"
    ), 401


def require_auth(view):

    @wraps(view)
    def wrapped(*args, **kwargs):

        # 1. Read Authorization header
        authorization = request.headers.get(
            "Authorization", ""
        )

        if not authorization.startswith("Bearer "):
            return _unauthorized()

        # 2. Extract token
        token = authorization[len("Bearer "):].strip()

        if not token:
            return _unauthorized()

        try:

            # 3. Verify JWT signature and expiration
            payload = jwt.decode(
                token,
                current_app.config["JWT_SECRET"],
                algorithms=["HS256"],
                options={"require": ["sub", "exp"]}
            )

            # 4. Extract user identity
            subject = payload["sub"]

            if not isinstance(subject, str):
                return _unauthorized()

            user_id = int(subject)

            if user_id <= 0:
                return _unauthorized()

        except jwt.ExpiredSignatureError:
            return jsonify(
                code="UNAUTHORIZED",
                message="Access token has expired"
            ), 401

        except (jwt.InvalidTokenError, ValueError,
                TypeError, KeyError):
            return _unauthorized()

        # 5. Store identity for this request
        g.current_user_id = user_id

        # 6. Allow protected route to execute
        return view(*args, **kwargs)

    return wrapped


@bp.post("/login")
def login():

    # 1. Parse JSON
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return _error(
            "VALIDATION_ERROR",
            "Invalid JSON body",
            400
        )

    # 2. Validate credentials
    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not email.strip():
        return _error(
            "VALIDATION_ERROR",
            "Email is required and must be a non-empty string",
            400
        )

    if not isinstance(password, str) or not password.strip():
        return _error(
            "VALIDATION_ERROR",
            "Password is required and must be a non-empty string",
            400
        )

    # 3. Normalize email
    email = email.strip().lower()

    try:

        # 4. Find user
        user = db.session.scalar(
            db.select(User).where(User.email == email)
        )

        # 5. Verify credentials
        if user is None or not check_password_hash(
            user.password_hash, password
        ):
            return _error(
                "INVALID_CREDENTIALS",
                "Invalid email or password",
                401
            )

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to log in",
            500
        )

        # 6. Read JWT configuration
    secret = current_app.config["JWT_SECRET"]

    lifetime_minutes = current_app.config[
        "JWT_LIFETIME_MINUTES"
    ]

    # 7. Calculate UTC timestamps
    now = datetime.now(timezone.utc)

    exp = now + timedelta(minutes=lifetime_minutes)

    # 8. Build JWT payload
    payload = {
        "sub": str(user.id),
        "role": "user",
        "iat": now,
        "exp": exp
    }

    # 9. Encode and sign the JWT
    token = jwt.encode(
        payload,
        secret,
        algorithm="HS256"
    )

    # 10. Return access token
    return jsonify(access_token=token), 200
