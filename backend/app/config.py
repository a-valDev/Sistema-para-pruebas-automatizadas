from pathlib import Path
import tempfile
import uuid

# Private session directory, discarded on normal shutdown.
SESSION = None

ROOT = Path(__file__).resolve().parents[2]
DATA = None
PROJECTS = None
DB = "file:qa-workbench-" + uuid.uuid4().hex + "?mode=memory&cache=shared"

def start_session():
    global SESSION, DATA, PROJECTS
    SESSION = tempfile.TemporaryDirectory(prefix="qa-workbench-")
    DATA = Path(SESSION.name)
    PROJECTS = DATA / "projects"
    PROJECTS.mkdir()

def close_session():
    global SESSION
    if SESSION is not None:
        SESSION.cleanup()
        SESSION = None
FRONTEND = ROOT / "frontend"
MIGRATIONS = ROOT / "database" / "migrations"
MAX_UPLOAD = 150 * 1024 * 1024
MAX_EXTRACT = 350 * 1024 * 1024
MAX_FILES = 15000
MAX_FILE = 20 * 1024 * 1024
MAX_SCAN = 12000
MAX_TEXT = 1024 * 1024
IGNORE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".next",
               "dist", "build", "coverage", "target", "bin", "obj", ".cache", ".gradle",
               ".idea", ".vs", ".turbo", ".vercel", ".pytest_cache", ".mypy_cache", "__MACOSX"}
