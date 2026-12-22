
import os
import sys
import subprocess
from pathlib import Path
project = Path(
    os.environ.get(
        "BIKE_PROJECT_DIR",
        str(Path(__file__).resolve().parents[1])))

requirements = project / "requirements.txt"
def run_command(command, input_text=None):
    subprocess.run(command,input=input_text,text=True,check=True)

def main():
    if os.geteuid() != 0:
        raise RuntimeError("Run this setup inside a standard Google Colab runtime.")

    if not requirements.exists():
        raise FileNotFoundError(requirements)

    print("Installing PostgreSQL...", flush=True)
    run_command(["apt-get", "-qq", "update"])
    run_command([
        "apt-get", "-y", "-qq", "install",
        "postgresql", "postgresql-contrib"])

    print("Installing Python libraries...", flush=True)
    run_command([
        sys.executable, "-m", "pip", "install",
        "-q", "-r", str(requirements)])

    print("Starting PostgreSQL...", flush=True)

    run_command(["service", "postgresql", "start"])
    run_command(["pg_isready"])
    role_sql = """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT FROM pg_roles WHERE rolname = 'root'
        ) THEN
            CREATE ROLE root LOGIN CREATEDB;
        END IF;
    END
    $$;
    """

    run_command([
            "sudo", "-u", "postgres",
            "psql", "-v", "ON_ERROR_STOP=1"],
        input_text=role_sql)

    result = subprocess.run([
            "sudo", "-u", "postgres", "psql", "-tAc",
            "SELECT 1 FROM pg_database "
            "WHERE datname = 'bike_weather'"],
        capture_output=True,
        text=True,
        check=True)

    if result.stdout.strip() != "1":
        run_command([
            "sudo", "-u", "postgres",
            "createdb", "-O", "root", "bike_weather"])

    from sqlalchemy import create_engine, text
    engine = create_engine(
        "postgresql+psycopg2:///bike_weather")

    try:
        with engine.connect() as connection:
            database = connection.execute(
                text("SELECT current_database()")).scalar_one()

        print("Connected to:", database)
        print("Colab setup completed successfully")

    finally:
        engine.dispose()

if __name__ == "__main__":
    main()
