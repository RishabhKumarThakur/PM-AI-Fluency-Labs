import shutil
from pathlib import Path

def main() -> None:
    root = Path(__file__).resolve().parents[1]
    for folder_name in ("artifacts", "state"):
        target = root / folder_name
        target.mkdir(exist_ok=True)
        for item in sorted(target.rglob("*"), reverse=True):
            if item.is_file():
                item.unlink()
    print("[RESET OK] Cleared files inside artifacts/ and state/ for a fresh lab run.")

if __name__ == "__main__":
    main()
