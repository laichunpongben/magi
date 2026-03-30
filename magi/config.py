import os

from dotenv import load_dotenv

load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()
EMBED_PROVIDER = os.getenv("EMBED_PROVIDER", "nomic").lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
POSTGRES_CONNECTION = os.environ.get("POSTGRES_CONNECTION")
if POSTGRES_CONNECTION is None:
    raise RuntimeError("POSTGRES_CONNECTION environment variable is required but not set.")

DATA_FOLDER = 'data'