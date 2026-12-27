from .extensions import db

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    email = db.Column(
        db.String(254),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="user",
        server_default="user"
    )

    songs = db.relationship("Song", back_populates="user")

class Song(db.Model):
    __tablename__ = "songs"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    title = db.Column(
        db.String(200),
        nullable=False
    )

    artist = db.Column(
        db.String(150),
        nullable=False
    )

    lyrics = db.Column(
        db.Text,
        nullable=True
    )

    genre = db.Column(
        db.String(100),
        nullable=True
    )

    language = db.Column(
        db.String(100),
        nullable=True
    )

    release_status = db.Column(
        db.String(20),
        nullable=False,
        default="draft",
        server_default="draft"
    )

    user = db.relationship("User", back_populates="songs")
