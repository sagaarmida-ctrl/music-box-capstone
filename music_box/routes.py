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
from .api_common import bp, _error
from .auth import require_auth

# Health Check
@bp.get("/health")
def health():
    return jsonify(status="ok"), 200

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

    # 1. Read pagination parameters
    try:
        page = int(request.args.get("page", "1"))
        per_page = int(request.args.get("per_page", "20"))

    except ValueError:
        return _error(
            "VALIDATION_ERROR",
            "page and per_page must be integers",
            400
        )

    # 2. Validate pagination
    if page < 1 or per_page < 1 or per_page > 50:
        return _error(
            "VALIDATION_ERROR",
            "page must be at least 1 and per_page must be between 1 and 50",
            400
        )

    # 3. Calculate offset
    offset = (page - 1) * per_page

    try:

        # 4. Count only the authenticated user's songs
        total = db.session.scalar(
            db.select(db.func.count(Song.id))
            .where(Song.user_id == g.current_user_id)
        )

        # 5. Calculate total pages
        pages = (total + per_page - 1) // per_page

        # 6. Retrieve the requested page
        if offset >= total:
            songs = []
        else:
            songs = db.session.scalars(
                db.select(Song)
                .where(Song.user_id == g.current_user_id)
                .order_by(Song.id)
                .offset(offset)
                .limit(per_page)
            ).all()

        # 7. Convert songs to JSON-compatible objects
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

        # 8. Return songs and pagination metadata
        return jsonify(
            songs=response,
            page=page,
            per_page=per_page,
            total=total,
            pages=pages
        ), 200

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to retrieve songs",
            500
        )

# Read Song by ID Endpoint
@bp.get("/songs/<int:song_id>")
@require_auth
def get_song(song_id):

    try:

        # 1. Find song by ID and owner
        song = db.session.scalar(
            db.select(Song).where(
                Song.id == song_id,
                Song.user_id == g.current_user_id
            )
        )
        # 2. Handle missing song
        if song is None:
            return _error(
                "NOT_FOUND",
                "Song not found",
                404
            )

        # 3. Return song as JSON
        return jsonify(
            id=song.id,
            user_id=song.user_id,
            title=song.title,
            artist=song.artist,
            lyrics=song.lyrics,
            genre=song.genre,
            language=song.language,
            release_status=song.release_status
        ), 200

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to retrieve song",
            500
        )

    # Update Song Endpoint
@bp.patch("/songs/<int:song_id>")
@require_auth
def update_song(song_id):

    try:

        # 1. Find the song
        song = db.session.scalar(db.select(Song).where(Song.id == song_id, Song.user_id == g.current_user_id))

        if song is None:
            return _error(
                "NOT_FOUND",
                "Song not found",
                404
            )

        # 2. Parse JSON
        data = request.get_json(silent=True)

        if not isinstance(data, dict) or not data:
            return _error(
                "VALIDATION_ERROR",
                "Invalid or empty JSON body",
                400
            )

        # 3. Editable fields
        allowed_fields = {
            "title",
            "artist",
            "lyrics",
            "genre",
            "language",
            "release_status"
        }

        if set(data) - allowed_fields:
            return _error(
                "VALIDATION_ERROR",
                "Unexpected fields in request",
                400
            )

        # 4. Validate updates
        updates = {}

        for field, value in data.items():

            if field in ("title", "artist"):

                max_length = 200 if field == "title" else 150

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

                value = value.strip()

            elif field == "release_status":

                if value not in ("draft", "completed", "released"):
                    return _error(
                        "VALIDATION_ERROR",
                        "Invalid release_status",
                        400
                    )

            elif value is not None:

                if not isinstance(value, str):
                    return _error(
                        "VALIDATION_ERROR",
                        f"{field} must be a string",
                        400
                    )

                if field in ("genre", "language") and len(value) > 100:
                    return _error(
                        "VALIDATION_ERROR",
                        f"{field} is too long",
                        400
                    )

            updates[field] = value

        # 5. Apply validated changes
        for field, value in updates.items():
            setattr(song, field, value)

        # 6. Save changes
        db.session.commit()

        # 7. Return updated Song
        return jsonify(
            id=song.id,
            user_id=song.user_id,
            title=song.title,
            artist=song.artist,
            lyrics=song.lyrics,
            genre=song.genre,
            language=song.language,
            release_status=song.release_status
        ), 200

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to update song",
            500
        )

    # Delete Song Endpoint
@bp.delete("/songs/<int:song_id>")
@require_auth
def delete_song(song_id):

    try:

        # 1. Find the song
        song = db.session.scalar(db.select(Song).where(Song.id == song_id, Song.user_id == g.current_user_id))

        if song is None:
            return _error(
                "NOT_FOUND",
                "Song not found",
                404
            )

        # 2. Delete the song
        db.session.delete(song)
        db.session.commit()

        # 3. Return no content
        return "", 204

    except SQLAlchemyError:
        db.session.rollback()

        return _error(
            "INTERNAL_ERROR",
            "Unable to delete song",
            500
        )
