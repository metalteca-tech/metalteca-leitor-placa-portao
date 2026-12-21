"""Registro de eventos em CSV e/ou SQLite (só o necessário: LGPD)."""
from __future__ import annotations

import csv
import os
import sqlite3
from datetime import datetime, timezone


def _agora_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class RegistroCsv:
    def __init__(self, caminho: str):
        self.caminho = caminho
        novo = not os.path.exists(caminho)
        self._fh = open(caminho, "a", newline="", encoding="utf-8")
        self._w = csv.writer(self._fh)
        if novo:
            self._w.writerow(["data_hora", "placa", "unidade", "sentido", "confianca", "decisao", "motivo"])
            self._fh.flush()

    def registrar(self, placa, confianca, abrir, motivo, unidade="", sentido="entrada") -> None:
        self._w.writerow([_agora_iso(), placa, unidade, sentido, f"{confianca:.3f}",
                          "ABRIR" if abrir else "nao", motivo])
        self._fh.flush()

    def fechar(self) -> None:
        self._fh.close()


class RegistroSqlite:
    def __init__(self, caminho: str):
        self._db = sqlite3.connect(caminho)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS eventos ("
            "id INTEGER PRIMARY KEY, data_hora TEXT, placa TEXT,"
            " confianca REAL, abrir INTEGER, motivo TEXT)")
        self._db.commit()

    def registrar(self, placa, confianca, abrir, motivo, unidade="", sentido="entrada") -> None:
        self._db.execute(
            "INSERT INTO eventos (data_hora, placa, unidade, sentido, confianca, abrir, motivo)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (_agora_iso(), placa, unidade, sentido, confianca, int(abrir), motivo))
        self._db.commit()

    def fechar(self) -> None:
        self._db.close()
