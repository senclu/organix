import subprocess
import sys
from pathlib import Path


def main():
    project_dir = Path(__file__).resolve().parents[1]
    command = [
        sys.executable, "-m", "reflex", "run",
        "--env", "prod",
        "--single-port",
        "--frontend-port", "3000",
        "--backend-host", "127.0.0.1",
        "--log-level", "error", 
# временно, для вывода ошибок
        "--log-level", "debug"           
        ]
    print("Organix запущен: http://127.0.0.1:3000", flush=True)

    try:
        return subprocess.run(command, cwd=project_dir).returncode
    except KeyboardInterrupt:
        return 130
#   потом раскомментить, основной процесс запуска
#    try:
#        return subprocess.run(
#           command, cwd=project_dir, stdout=subprocess.DEVNULL
#        ).returncode
#    except KeyboardInterrupt:
#        return 130

if __name__ == "__main__":
    sys.exit(main())