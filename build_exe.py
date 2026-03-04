import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
ENTRYPOINT = PROJECT_ROOT / "app_3.0.py"
SCANNER_FILE = PROJECT_ROOT / "scanner_tibia3.0.py"


def main():
    if not ENTRYPOINT.exists():
        raise FileNotFoundError(f"Arquivo de entrada não encontrado: {ENTRYPOINT}")
    if not SCANNER_FILE.exists():
        raise FileNotFoundError(f"Arquivo do scanner não encontrado: {SCANNER_FILE}")

    separator = ";" if sys.platform.startswith("win") else ":"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "ScannerRubinot",
        "--collect-all",
        "customtkinter",
        "--add-data",
        f"{SCANNER_FILE}{separator}.",
        str(ENTRYPOINT),
    ]

    print("Executando:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=PROJECT_ROOT)
    print("Build concluído. Verifique a pasta dist/ScannerRubinot(.exe).")


if __name__ == "__main__":
    main()
