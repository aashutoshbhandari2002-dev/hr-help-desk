import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
MODELS = Path(os.getenv("MODEL_DIR", Path.home() / ".cache" / "nepal-hr"))
E5_DIR = MODELS / "e5"
TOPIC_MODEL = ROOT / "models" / "topic_model.json"

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///helpdesk.db")

# leave LLM_URL empty to run without an LLM
LLM_URL = os.getenv("LLM_URL", "")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "90"))

# HR page login. Leave empty only when testing on your own computer.
HR_PASSWORD = os.getenv("HR_PASSWORD", "")
