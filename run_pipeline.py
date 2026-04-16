import subprocess
import sys
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def run_script(script_name: str) -> int:
    script_path = os.path.join(SCRIPT_DIR, script_name)
    print(f"\n{'=' * 60}")
    print(f"Running: {script_name}")
    print(f"{'=' * 60}\n")

    result = subprocess.run([sys.executable, script_path], cwd=SCRIPT_DIR)

    return result.returncode


def run_sql_queries():
    from star_schema import get_sample_queries, get_db_connection

    print("\n" + "=" * 60)
    print("Running SQL Queries for Dashboard Analytics")
    print("=" * 60)
    conn = get_db_connection()
    queries = get_sample_queries()
    for name, query in queries.items():
        print(f"\n--- {name} ---")
        try:
            result = pd.read_sql(query, conn)
            print(result.head(10).to_string())
        except Exception as e:
            print(f"Error: {e}")
    conn.close()


def start_dash_app():
    import subprocess

    dash_script = os.path.join(SCRIPT_DIR, "app.py")
    print("\n" + "=" * 60)
    print("Starting Dash Dashboard at http://localhost:8050")
    print("=" * 60)
    print("\nOpen http://localhost:8050 in your browser to view the dashboards.")
    print("Press Ctrl+C to stop the server.\n")
    subprocess.run([sys.executable, dash_script], cwd=SCRIPT_DIR)


def main():
    global pd
    import pandas as pd

    scripts = [
        "extract_claim_data.py",
        "clean_claim_data.py",
        "generate_synthetic_claims.py",
        "star_schema.py",
    ]

    for script in scripts:
        return_code = run_script(script)
        if return_code != 0:
            print(f"\nError: {script} failed with exit code {return_code}")
            sys.exit(return_code)

    run_sql_queries()
    start_dash_app()

    print(f"\n{'=' * 60}")
    print("Pipeline completed successfully!")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
