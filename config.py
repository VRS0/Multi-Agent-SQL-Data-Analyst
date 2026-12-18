from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).parent
DB_PATH = ROOT / "data" / "shop.db"
RESULTS_DIR = ROOT / "eval" / "results"
CACHE_DIR = ROOT / "llm_cache"

DEFAULT_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

MAX_SQL_ATTEMPTS = 3
MAX_NARRATE_ATTEMPTS = 2
MAX_ROWS = 500

