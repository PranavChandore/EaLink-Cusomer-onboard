"""
app/config.py
=============
All environment configurations — DEV, QAS, PROD.
Each environment has its own:
  - API URLs + OAuth credentials
  - SAP HANA database credentials
"""

from pydantic_settings import BaseSettings
from typing import Dict
import os


class AppSettings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://earthlink:earthlink_pass@localhost:5432/earthlink_platform"
    REDIS_URL: str = "redis://localhost:6380/0"
    JWT_SECRET: str = "earthlink-super-secret-jwt-key-2024"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "earthlink123"
    GEMINI_API_KEY: str = ""
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    ENV: str = "development"  # development | production
    REQUIRE_POSTGRES: bool = False  # If true, never fall back to SQLite

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = AppSettings()


# ─── Per-Environment Full Configuration ──────────────────────────────────────
#
# Each environment carries its own:
#   - OAuth (token URL + client credentials)
#   - API endpoint URLs
#   - SAP HANA connection credentials
#
# QAS HANA : 10.4.14.4  : 30515  S4QREAD  / P@ssw0rd
# DEV HANA : 10.4.4.125 : 30041  S4DREAD  / P@ssw0rd#1

class EnvConfig:
    def __init__(
        self,
        name: str,
        oauth_url: str,
        onboard_url: str,
        topup_url: str,
        plan_url: str,
        client_id: str,
        client_secret: str,
        # ── SAP HANA ──
        hana_address: str,
        hana_port: int,
        hana_user: str,
        hana_password: str,
        hana_schema: str = "SAPHANADB",
        # ── OAuth misc ──
        grant_type: str = "client_credentials",
        client_name: str = "erlink",
        enabled: bool = True,
    ):
        self.name = name
        self.oauth_url = oauth_url
        self.onboard_url = onboard_url
        self.topup_url = topup_url
        self.plan_url = plan_url
        self.client_id = client_id
        self.client_secret = client_secret
        self.grant_type = grant_type
        self.client_name = client_name
        self.enabled = enabled
        # HANA
        self.hana_address = hana_address
        self.hana_port = hana_port
        self.hana_user = hana_user
        self.hana_password = hana_password
        self.hana_schema = hana_schema

    def to_dict(self):
        return {
            "name": self.name,
            "oauth_url": self.oauth_url,
            "onboard_url": self.onboard_url,
            "topup_url": self.topup_url,
            "plan_url": self.plan_url,
            "client_id": self.client_id,
            "enabled": self.enabled,
            "hana": {
                "address": self.hana_address,
                "port": self.hana_port,
                "user": self.hana_user,
                "schema": self.hana_schema,
            },
        }


ENVIRONMENTS: Dict[str, EnvConfig] = {

    # ── DEV ────────────────────────────────────────────────────────────────────
    "DEV": EnvConfig(
        name="DEV",
        # OAuth
        oauth_url="https://elcmdapp.earthlink.iq:9090/authserver/token",
        client_id="SnnBSEr2VZo2PlcB693lYsOwrRVKE0ZRRPAh",
        client_secret="MngqPR5DUZw1eICPbf-mc707Paowbg-n0_v0xzTca2OHekrDhA",
        # API endpoints
        onboard_url="https://api-dev-brim.elcld.net/v1/end-user/onboarding",
        topup_url="https://api-dev-brim.elcld.net/v1/wallet/topup",
        plan_url="https://api-dev-brim.elcld.net/v1/product/planOperation",
        # SAP HANA — DEV
        hana_address="10.4.4.125",
        hana_port=30041,
        hana_user="S4DREAD",
        hana_password="P@ssw0rd#1",
        hana_schema="SAPHANADB",
    ),

    # ── QAS ────────────────────────────────────────────────────────────────────
    "QAS": EnvConfig(
        name="QAS",
        # OAuth
        oauth_url="https://elcmqaap1.earthlink.iq:9090/authserver/token",
        client_id="5NkvpyZANWVMRogMsk0makDbbnjv9FL4Gl-d",
        client_secret="Ver67bb3qZXCH_AMFds6WZuhKLwqi5jAXKe7K7ZqKtag1Q7LWA",
        # API endpoints
        onboard_url="https://elcmqaap1.earthlink.iq:8003/v1/end-user/onboarding",
        topup_url="https://api-qas-brim.elcld.net/v1/wallet/topup",
        plan_url="https://elcmqaap1.earthlink.iq:8011/v1/product/planOperation",
        # SAP HANA — QAS
        hana_address="10.4.14.4",
        hana_port=30515,
        hana_user="S4QREAD",
        hana_password="P@ssw0rd",
        hana_schema="SAPHANADB",
    ),

    # ── PROD ───────────────────────────────────────────────────────────────────
    "PROD": EnvConfig(
        name="PROD",
        #OAuth
        oauth_url="https://elcmpexapprrr.earthlink.iq:9091/authserver/token",
        client_id="RxGapuXpvIO-9qCZQ1ySg5C-1Eh4S8mkeW9L",
        client_secret="MntUaSvRe2_2PiFNdtOnS7oJ7hmpqrJ0vz0-2L94BdKLerezsA",
        #API endpoints  (TBD — update when PROD URLs confirmed)
        onboard_url="https://elcmpexapp.earthlink.iq:8003/v1/end-user/onboarding",
        topup_url="https://api-prod-brim.elcld.net/v1/wallet/topup",
        plan_url="https://elcmpexapp.earthlink.iq:8011/v1/product/planOperation",
        # SAP HANA — PROD (TBD)
        hana_address="10.4.14.4",      # placeholder — update when confirmed
        hana_port=30515,
        hana_user="S4QREAD",
        hana_password="P@ssw0rd",
        hana_schema="SAPHANADB",
        enabled=False,  # 🔒 Safety lock — PROD disabled by default
    ),
}


def get_env_config(env_name: str) -> EnvConfig:
    cfg = ENVIRONMENTS.get(env_name.upper())
    if not cfg:
        raise ValueError(f"Unknown environment: {env_name}. Valid: {list(ENVIRONMENTS.keys())}")
    return cfg
