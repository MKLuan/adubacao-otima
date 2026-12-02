"""Isola banco e logs dos testes (nada é gravado em data/ ou logs/ do projeto)."""
import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="adubo_testes_"))
os.environ["ADUBO_DB"] = str(_tmp / "import.db")
os.environ["ADUBO_LOG_DIR"] = str(_tmp / "logs")
