"""Configuração de logs: console + arquivo rotativo em logs/app.log."""
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def configurar_logs() -> logging.Logger:
    log = logging.getLogger("adubo")
    if log.handlers:  # já configurado
        return log
    log.setLevel(logging.INFO)
    formato = logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", "%Y-%m-%d %H:%M:%S")

    console = logging.StreamHandler()
    console.setFormatter(formato)
    log.addHandler(console)

    pasta = Path(os.getenv("ADUBO_LOG_DIR", BASE_DIR / "logs"))
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = RotatingFileHandler(pasta / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        arquivo.setFormatter(formato)
        log.addHandler(arquivo)
    except OSError as e:  # o sistema continua funcionando só com o console
        log.warning("Não foi possível criar o arquivo de log em %s: %s", pasta, e)
    log.propagate = False
    return log
