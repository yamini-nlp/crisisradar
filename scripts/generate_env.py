import argparse
import base64
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "backend" / ".env.example"
TARGET = ROOT / "backend" / ".env"

RANDOM_SECRETS = (
    "SECRET_KEY",
    "ADMIN_PASSWORD",
    "POSTGRES_PASSWORD",
    "RABBITMQ_PASSWORD",
    "GRAFANA_ADMIN_PASSWORD",
    "AIRFLOW_DB_PASSWORD",
    "AIRFLOW_SECRET_KEY",
    "AIRFLOW_ADMIN_PASSWORD",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate backend/.env with random secrets")
    parser.add_argument("--admin-username", required=True)
    parser.add_argument("--airflow-admin-username", required=True)
    parser.add_argument("--airflow-admin-email", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if TARGET.exists():
        print(f"{TARGET} already exists; refusing to overwrite", file=sys.stderr)
        return 1

    values = {key: secrets.token_hex(24) for key in RANDOM_SECRETS}
    values["API_KEYS"] = secrets.token_urlsafe(48)
    values["AIRFLOW_FERNET_KEY"] = base64.urlsafe_b64encode(os.urandom(32)).decode()
    values["ADMIN_USERNAME"] = args.admin_username
    values["AIRFLOW_ADMIN_USERNAME"] = args.airflow_admin_username
    values["AIRFLOW_ADMIN_EMAIL"] = args.airflow_admin_email

    lines = []
    parsed: dict[str, str] = {}
    for raw in EXAMPLE.read_text(encoding="utf-8").splitlines():
        if "=" in raw and not raw.startswith("#"):
            key, _, current = raw.partition("=")
            parsed[key] = values.get(key, current)
            lines.append(f"{key}={parsed[key]}")
        else:
            lines.append(raw)

    pg_user, pg_db = parsed["POSTGRES_USER"], parsed["POSTGRES_DB"]
    rmq_user, rmq_vhost = parsed["RABBITMQ_USER"], parsed["RABBITMQ_VHOST"]
    derived = {
        "DATABASE_URL": f"postgresql://{pg_user}:{parsed['POSTGRES_PASSWORD']}@localhost:5432/{pg_db}",
        "CELERY_BROKER_URL": f"amqp://{rmq_user}:{parsed['RABBITMQ_PASSWORD']}@localhost:5672/{rmq_vhost}",
    }
    lines = [
        f"{line.partition('=')[0]}={derived[line.partition('=')[0]]}"
        if line.partition("=")[0] in derived
        else line
        for line in lines
    ]

    descriptor = os.open(TARGET, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")

    print(f"Wrote {TARGET}")
    print(f"Admin username: {args.admin_username}")
    print("Admin password, API key and other secrets are stored in that file only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
