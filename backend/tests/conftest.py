import os
import sys
import tempfile
from pathlib import Path

# Testler geçici veri tabanı ve sahte dil modeliyle çalışır.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["LLM_BASE_URL"] = ""
os.environ["DUYGU_MODEL_YOLU"] = str(Path(_tmp, "yok"))
os.environ["SIFRELEME_ANAHTARI"] = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
