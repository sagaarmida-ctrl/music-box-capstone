from functools import wraps

import jwt

from flask import current_app, g, jsonify, request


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