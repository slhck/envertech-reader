import os


class Config:
    HOST = os.environ.get("ENVERTECH_HOST", "")
    PORT = int(os.environ.get("ENVERTECH_PORT", "14889"))
    DB_PATH = os.environ.get("DB_PATH", "/data/envertech.db")
    MAX_CACHE_HOURS = int(os.environ.get("MAX_CACHE_HOURS", "168"))
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
    LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "48889"))
    STATIC_DIR = os.environ.get("STATIC_DIR", "/app/static")


config = Config()
