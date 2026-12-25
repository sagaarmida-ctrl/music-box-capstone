# Music Box Capstone

Music Box Capstone is a backend API in development designed to help independent music creators securely organize and manage their original song catalogs.

## Setup

Python 3.14 is recommended. This project was developed and tested so far using Python 3.14.3.

Clone the repository and enter the project directory:

```bash
git clone https://github.com/sagaarmida-ctrl/music-box-capstone.git
cd music-box-capstone
```

Create and activate an isolated virtual environment on macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the required dependencies using the pinned versions:

```bash
python -m pip install -r requirements.txt
```

## Environment variables

The application loads environment variables from a .env file located in the project root.

Create your local configuration file from the provided template:

```bash
cp .env.example .env
```

Update the following variables:

- `DATABASE_URL`: Specifies the database connection URL. For local development, use `sqlite:///dev.db`. If the variable is missing, development falls back to this SQLite URL.
- `JWT_SECRET`: A strong, randomly generated secret intended for signing and verifying JWT authentication tokens when authentication is implemented.

Generate a random secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Replace the JWT_SECRET placeholder in .env with the generated value.

Never commit or share the real .env file. It is excluded from Git. The .env.example file contains safe placeholders only.

## Database and migrations

The application uses Flask-SQLAlchemy, Flask-Migrate,
and SQLite.

### Current database state

The development database is located at `instance/dev.db`
when using the default SQLite configuration.

The User model is defined in `music_box/models.py`.

| Field | Type | Constraints |
|---|---|---|
| id | Integer | Primary key |
| email | String(254) | Unique, not null |
| password_hash | String(255) | Not null |
| created_at | DateTime | Not null, automatic timestamp |

Initial migration: `470f6489d3ad`.

### Apply existing migrations

```bash
python -m flask --app "music_box:create_app('development')" db upgrade
```

### Generate future migrations

After changing a database model:

```bash
python -m flask --app "music_box:create_app('development')" db migrate -m "Describe database changes"
```

Review the generated migration before applying it.

### Verify the SQLite schema

```bash
sqlite3 -readonly instance/dev.db ".schema users"
```

### Run the development server

```bash
python -m flask --app "music_box:create_app('development')" run --port 5005
```

Health check endpoint:

```text
GET http://127.0.0.1:5005/health
```

Registration, login, and JWT authentication are planned
for subsequent lessons.