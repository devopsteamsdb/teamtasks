"""
Persistent runtime settings.

Settings saved from the admin panel are written to `instance/settings.env`, next to the
database, so they live on the same volume and survive image upgrades. A project-level
`.env` is still read as the base configuration; saved settings override it.
"""
import os

from dotenv import dotenv_values, load_dotenv

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_ENV_PATH = os.path.join(PROJECT_DIR, '.env')


def get_env_file_path():
    """Path of the writable settings file (override with TEAMTASKS_SETTINGS_FILE)."""
    return os.environ.get('TEAMTASKS_SETTINGS_FILE') or os.path.join(PROJECT_DIR, 'instance', 'settings.env')


def load_settings():
    """Load .env and then the saved settings into os.environ.

    Safe to call repeatedly: it is also how the other Gunicorn workers pick up a change.
    """
    load_dotenv(BASE_ENV_PATH)
    load_dotenv(get_env_file_path(), override=True, interpolate=False)


def read_env_file():
    """Return the merged settings: .env first, then the saved settings on top."""
    merged = {}
    for path, interpolate in ((BASE_ENV_PATH, True), (get_env_file_path(), False)):
        if os.path.exists(path):
            merged.update({k: v or '' for k, v in dotenv_values(path, interpolate=interpolate).items()})
    return merged


def _quote(value):
    """Quote a value so python-dotenv reads back exactly what was saved."""
    text = str(value).replace('\r', '').replace('\n', '')
    return "'" + text.replace('\\', '\\\\').replace("'", "\\'") + "'"


def update_env_file(updates):
    """Merge `updates` into the saved settings and apply them to this process."""
    if not updates:
        return
    path = get_env_file_path()
    current = {}
    if os.path.exists(path):
        current = {k: v or '' for k, v in dotenv_values(path, interpolate=False).items()}
    current.update({k: str(v) for k, v in updates.items()})

    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f'{path}.{os.getpid()}.tmp'
    # Created owner-only, because the file holds API keys
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write('# Saved from the TeamTasks admin panel. Overrides .env\n')
        for key, val in current.items():
            f.write(f'{key}={_quote(val)}\n')
    os.replace(tmp_path, path)

    for key, val in updates.items():
        os.environ[key] = str(val)
