"""All settings in one place."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES_DIR = ROOT / "my_files"      # only ever read, never changed

OLLAMA_URL = "http://127.0.0.1:11434"
CHAT_MODEL = "qwen3:8b"
EMBED_MODEL = "bge-m3"
# nomic-embed-text needs these prefixes. bge-m3 does not.
NOMIC = EMBED_MODEL.startswith("nomic-embed-text")
DOC_PREFIX = "search_document: " if NOMIC else ""
QUERY_PREFIX = "search_query: " if NOMIC else ""

NUM_CTX = 8192
TEMPERATURE = 0.1

CHUNK_WORDS = 300
OVERLAP_WORDS = 50
TOP_K = 5

# If the best match is below this, say "I don't know" without asking the model.
# Set from tests/run_test.py: the lowest real question scored 0.35, and
# unrelated questions scored 0.30 to 0.40. So this stops only the clearest cases,
# and the model must refuse the rest.
MIN_CLOSENESS = 0.32

DONT_KNOW = "I don't know. Your files do not cover this."

# Where the index and the log are kept
DB_FILE = ROOT / "data" / "index.db"
LOG_FILE = ROOT / "data" / "log.jsonl"

CANDIDATES = 20        # how many pieces each search suggests
RRF_K = 60             # standard value for joining two result lists
ANSWER_TOKENS = 1000   # space kept free for the answer
INDEX_VERSION = "1"    # change this to force a full rebuild

# The web page. 127.0.0.1 means: only this computer can open it.
HOST = "127.0.0.1"
PORT = 8765
