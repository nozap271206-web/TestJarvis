import json
from pathlib import Path
from cryptography.fernet import Fernet

_DIR = Path.home() / ".jarvis"
_KEY_FILE = _DIR / ".key"
_CFG_FILE = _DIR / "config.enc"


def _fernet() -> Fernet:
    _DIR.mkdir(exist_ok=True)
    if not _KEY_FILE.exists():
        _KEY_FILE.write_bytes(Fernet.generate_key())
    return Fernet(_KEY_FILE.read_bytes())


def _load() -> dict:
    if not _CFG_FILE.exists():
        return {}
    try:
        return json.loads(_fernet().decrypt(_CFG_FILE.read_bytes()).decode())
    except Exception:
        return {}


def _save(data: dict):
    _CFG_FILE.write_bytes(_fernet().encrypt(json.dumps(data).encode()))


def get(key: str) -> str | None:
    return _load().get(key)


def set_key(key: str, value: str):
    data = _load()
    data[key] = value
    _save(data)


def delete(key: str):
    data = _load()
    data.pop(key, None)
    _save(data)


def list_keys() -> list:
    return list(_load().keys())
