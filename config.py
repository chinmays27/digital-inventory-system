import os
from dotenv import load_dotenv

# Load variables from the .env file into os.environ
load_dotenv()


class Config:
    """Central configuration class for the Flask application."""

    APP_NAME = "Digital Inventory & Sales System"
    CURRENCY_SYMBOL = "₹"

    # Secret key used by Flask to sign login sessions and flash messages
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-fallback-secret-key")

    # MySQL 8 connection settings
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", 3306))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "inventory_sales_db")

<<<<<<< HEAD
    @classmethod
    def get_db_config(cls):
        """Return a dictionary of MySQL connection parameters."""
        return {
            "host": cls.DB_HOST,
            "port": cls.DB_PORT,
            "user": cls.DB_USER,
            "password": cls.DB_PASSWORD,
            "database": cls.DB_NAME,
            "autocommit": False,
        }
=======
@classmethod
def get_db_config(cls):
    cfg = {
        "host": cls.DB_HOST,
        "port": cls.DB_PORT,
        "user": cls.DB_USER,
        "password": cls.DB_PASSWORD,
        "database": cls.DB_NAME,
        "autocommit": False,
    }
    ssl_ca = os.getenv("DB_SSL_CA")
    if ssl_ca:
        cfg["ssl_ca"] = ssl_ca
        cfg["ssl_verify_cert"] = True
    return cfg
>>>>>>> edd3755afb640ef3ce4adcf19c0a450c3f35abd8
