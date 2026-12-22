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

The application uses Flask-SQLAlchemy for database management and Flask-Migrate for database migrations. Both extensions are initialized inside the application factory.

### Current database state

The development configuration reads DATABASE_URL from the environment. If it is missing, the application falls back to sqlite:///dev.db, which places the SQLite database inside Flask's instance directory.

No database models or migrations have been created yet. Therefore, there are no migration scripts to apply at this stage.

### Running the current application skeleton

After completing the setup and environment configuration, start the development server:

```bash
python -m flask --app "music_box:create_app('development')" run --port 5005
```

The server runs locally at http://127.0.0.1:5005.

The application currently has no API endpoints registered, so visiting the root URL returns 404. This is expected at the skeleton stage.

### Future migration workflow

Once database models are implemented, configure the application factory:

```bash
export FLASK_APP="music_box:create_app('development')"
```

Initialize the migrations directory once:

```bash
python -m flask db init
```

Generate a migration when database models change:

```bash
python -m flask db migrate -m "Describe database changes"
```

Review and apply the generated migration:

```bash
python -m flask db upgrade
```

These migration commands are future development steps and are not required to run the current skeleton.

Once migrations are created and committed, new developers will only need to apply the existing migrations using flask db upgrade.
