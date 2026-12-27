from datetime import datetime, timedelta, timezone

import jwt

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from .extensions import db
from .models import User, Song
from .auth import require_auth


# Main Blueprint
bp = Blueprint("main", __name__)

# Health Check
@bp.get("/health")
def health():
    return jsonify(status="ok"), 200

# Error Response Helper
def _error(code, message, status):
    return jsonify(code=code, message=message), status


# Duplicate Email Helper
def _email_exists(email):
    return db.session.scalar(
        db.select(User.id).where(User.email == email)
    ) is not None


# Registration Endpoint
@bp.post("/register")
def register():

    # 1. Parse JSON
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return _error(
            "VALIDATION_ERROR",
            "Invalid JSON body",
            400
        )

    # 2. Reject unexpected fields
    if set(data) - {"email", "password"}:
        return _error(
            "VALIDATION_ERROR",
            "Unexpected fields in request",
            400
        )

    # 3. Validate email
    if "email" not in data:
        return _error(
            "VALIDATION_ERROR",
            "email is required",
            400
        )

    email = data["email"]

    if not isinstance(email, str):
        return _error(
            "VALIDATION_ERROR",
            "email must be a string",
            400
        )

    email = email.strip().lower()

    local, separator, domain = email.partition("@")

    if (
        not email
        or len(email) > 254
        or email.count("@") != 1
        or not local
        or not domain
        or any(char.isspace() for char in email)
    ):
        return _error(
            "VALIDATION_ERROR",
            "Invalid email format",
            400
        )

    # 4. Validate password
    if "password" not in data:
        return _error(
            "VALIDATION_ERROR",
            "password is required",
            400
        )

    password = data["password"]

    if not isinstance(password, str):
        return _error(
            "VALIDATION_ERROR",
            "password must be a string",
            400
        )

    if not password.strip():
        return _error(
            "VALIDATION_ERROR",
            "Password must not be blank",
            400
        )

    if len(password) < 15:
        return _error(
            "VALIDATION_ERROR",
            "Password must be at least 15 characters",
            400
        )

    if len(password) > 128:
        return _error(
            "VALIDATION_ERROR",
            "Password must not exceed 128 characters",
            400
        )

    try:

        # 5. Check duplicate email
        if _email_exists(email):
            return _error(
                "EMAIL_ALREADY_EXISTS",
                "Email is already registered",
                409
            )

        # 6. Hash password and create user
        user = User(
            email=email,
            password_hash=generate_password_hash(password)
        )

        db.session.add(user)
        db.session.flush()
        db.session.refresh(user)

        # Convert timestamp to UTC ISO 8601
        created_at = user.created_at

        if created_at.tzinfo is None:
            created_at = created_at.replace(
                tzinfo=timezone.utc
            )

        response = {
            "id": user.id,
            "email": user.email,
            "created_at": created_at.astimezone(
                timezone.utc
            ).isoformat().replace("+00:00", "Z")
        }

        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        # Confirm duplicate after a concurrent insert
        try:
            if _email_exists(email):
                return _error(
                    "EMAIL_ALREADY_EXISTS",
                    "Email is already registered",
                    409
                )

        except SQLAlchemyError:
            db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to register user",
            500
        )

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to register user",
            500
        )

    # 7. Return public user fields only
    return jsonify(response), 201

    # Login Endpoint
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

    # Protected User Endpoint
@bp.get("/me")
@require_auth
def me():
    return jsonify(user_id=g.current_user_id), 200

    # Public Profile Helper
def _public_profile(user):

    created_at = user.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(
            tzinfo=timezone.utc
        )

    return {
        "id": user.id,
        "email": user.email,
        "created_at": created_at.astimezone(
            timezone.utc
        ).isoformat().replace("+00:00", "Z")
    }


# Read Own Profile
@bp.get("/profile")
@require_auth
def get_profile():

    try:
        user = db.session.get(
            User, g.current_user_id
        )

        if user is None:
            return _error(
                "NOT_FOUND",
                "User not found",
                404
            )

        return jsonify(_public_profile(user)), 200

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to retrieve profile",
            500
        )

        # Update Own Profile
@bp.patch("/profile")
@require_auth
def update_profile():

    # 1. Parse JSON
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return _error(
            "VALIDATION_ERROR",
            "Invalid JSON body",
            400
        )

    # 2. Allowlist
    allowed_fields = {"email"}

    updates = {
        key: value
        for key, value in data.items()
        if key in allowed_fields
    }

    if not updates:
        return _error(
            "VALIDATION_ERROR",
            "No editable fields provided",
            400
        )

    # 3. Validate and normalize email
    email = updates["email"]

    if not isinstance(email, str):
        return _error(
            "VALIDATION_ERROR",
            "email must be a string",
            400
        )

    email = email.strip().lower()

    local, separator, domain = email.partition("@")

    if (
        not email
        or len(email) > 254
        or email.count("@") != 1
        or not local
        or not domain
        or any(char.isspace() for char in email)
    ):
        return _error(
            "VALIDATION_ERROR",
            "Invalid email format",
            400
        )

    try:

        # 4. Find authenticated user
        user = db.session.get(
            User, g.current_user_id
        )

        if user is None:
            return _error(
                "NOT_FOUND",
                "User not found",
                404
            )

        # 5. Check duplicate email
        if email != user.email and _email_exists(email):
            return _error(
                "EMAIL_ALREADY_EXISTS",
                "Email is already registered",
                409
            )

        # 6. Update only the allowed field
        user.email = email

        # 7. Save changes
        response = _public_profile(user)
        db.session.commit()

        # 8. Return updated public profile
        return jsonify(response), 200

    except IntegrityError:
        db.session.rollback()

        try:
            if _email_exists(email):
                return _error(
                    "EMAIL_ALREADY_EXISTS",
                    "Email is already registered",
                    409
                )

        except SQLAlchemyError:
            db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to update profile",
            500
        )


    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to update profile",
            500
        )


# Admin Only Endpoint
@bp.get("/admin/health")
@require_auth
def admin_health():

    try:

        # 1. Load authenticated user
        user = db.session.get(
            User, g.current_user_id
        )

        if user is None:
            return _error(
                "UNAUTHORIZED",
                "Missing or invalid access token",
                401
            )

        # 2. Check admin permission
        if user.role != "admin":
            return _error(
                "FORBIDDEN",
                "Admin access required",
                403
            )

        # 3. Allow admin access
        return jsonify(status="ok"), 200

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to verify admin access",
            500
        )

# Create Song Endpoint
@bp.post("/songs")
@require_auth
def create_song():

    # 1. Parse JSON
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return _error(
            "VALIDATION_ERROR",
            "Invalid JSON body",
            400
        )

    # 2. Validate required fields
    for field, max_length in (
        ("title", 200),
        ("artist", 150)
    ):
        value = data.get(field)

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value.strip()) > max_length
        ):
            return _error(
                "VALIDATION_ERROR",
                f"Invalid {field}",
                400
            )

    # Validate optional fields
    for field, max_length in (
        ("lyrics", None),
        ("genre", 100),
        ("language", 100)
    ):
        value = data.get(field)

        if value is not None:
            if not isinstance(value, str):
                return _error(
                    "VALIDATION_ERROR",
                    f"{field} must be a string",
                    400
                )

            if max_length is not None and len(value) > max_length:
                return _error(
                    "VALIDATION_ERROR",
                    f"{field} is too long",
                    400
                )

    release_status = data.get("release_status", "draft")

    if release_status not in (
        "draft",
        "completed",
        "released"
    ):
        return _error(
            "VALIDATION_ERROR",
            "Invalid release_status",
            400
        )

    try:

        # 3. Identify authenticated owner
        user = db.session.get(
            User, g.current_user_id
        )

        if user is None:
            return _error(
                "NOT_FOUND",
                "User not found",
                404
            )

        # 4. Create and save song
        song = Song(
            user_id=user.id,
            title=data["title"].strip(),
            artist=data["artist"].strip(),
            lyrics=data.get("lyrics"),
            genre=data.get("genre"),
            language=data.get("language"),
            release_status=release_status
        )

        db.session.add(song)
        db.session.commit()

        # 5. Return created song
        return jsonify(
            id=song.id,
            user_id=song.user_id,
            title=song.title,
            artist=song.artist,
            lyrics=song.lyrics,
            genre=song.genre,
            language=song.language,
            release_status=song.release_status
        ), 201

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to create song",
            500
        )
   # List Own Songs Endpoint
@bp.get("/songs")
@require_auth
def list_songs():

    try:

        # 1. Query only the authenticated user's songs
        songs = db.session.scalars(
            db.select(Song)
            .where(Song.user_id == g.current_user_id)
            .order_by(Song.id)
        ).all()

        # 2. Convert songs to JSON-compatible objects
        response = [
            {
                "id": song.id,
                "user_id": song.user_id,
                "title": song.title,
                "artist": song.artist,
                "lyrics": song.lyrics,
                "genre": song.genre,
                "language": song.language,
                "release_status": song.release_status
            }
            for song in songs
        ]

        # 3. Return the list
        return jsonify(response), 200

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to retrieve songs",
            500
        )
