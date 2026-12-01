"""
Central path resolution for the project.

Every script uses these helpers instead of hard-coded relative paths, so the
project runs the same whether launched from the repo root, from src/, on your
Windows machine, or on Colab.

Base-directory resolution order (first match wins):
  1. Environment variable AIRPORT_PROJECT_DIR, if set.
  2. BASE_DIR_DEFAULT below (your Windows thesis directory), if it exists.
  3. The repository root (the folder containing this src/ directory).

Set your own base dir without editing code:
    Windows (PowerShell):  $env:AIRPORT_PROJECT_DIR = "D:\\path\\to\\Airport Project"
    macOS/Linux:           export AIRPORT_PROJECT_DIR="/path/to/Airport Project"
"""

import os

# Your Windows thesis directory. Used automatically when it exists on disk.
BASE_DIR_DEFAULT = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)

# Repository root = parent of this src/ folder (fallback / portable default).
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def base_dir() -> str:
    """Resolve the project base directory (see module docstring for order)."""
    env = os.environ.get("AIRPORT_PROJECT_DIR")
    if env and os.path.isdir(env):
        return env                                  # 1) explicit override
    if os.path.isdir(BASE_DIR_DEFAULT):
        return BASE_DIR_DEFAULT                     # 2) Windows thesis dir
    return _REPO_ROOT                               # 3) portable fallback


def _ensure(path: str) -> str:
    """Create a directory if missing, then return it."""
    os.makedirs(path, exist_ok=True)
    return path


def output_dir() -> str:
    """Directory for generated artefacts (CSV, XLSX, DOCX, SCN)."""
    return _ensure(os.path.join(base_dir(), "output"))


def docs_dir() -> str:
    """Directory for documentation/extracts."""
    return _ensure(os.path.join(base_dir(), "docs"))


def out(filename: str) -> str:
    """Full path to a file inside the output directory."""
    return os.path.join(output_dir(), filename)


if __name__ == "__main__":
    print("Base dir   :", base_dir())
    print("Output dir :", output_dir())
    print("Docs dir   :", docs_dir())
