"""Normalização/validação de placas brasileiras + lista de autorizados.

Arquivo de autorizados (uma placa por linha, '#' comenta):
    ABC1D23 ; Bloco A apto 101
    XYZ9876 ; Bloco B apto 204 ; visitante ate 2027-01-31
A validade é opcional (visitante temporário). Placa inválida ou linha
malformada nunca entra na lista: erro de digitação não vira acesso.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

_RE_ANTIGA = re.compile(r"^[A-Z]{3}[0-9]{4}$")
_RE_MERCOSUL = re.compile(r"^[A-Z]{3}[0-9][A-Z][0-9]{2}$")
_RE_DATA = re.compile(r"(\d{4}-\d{2}-\d{2})")


def normalizar(texto: str | None) -> str:
    """'abc-1d23 ' -> 'ABC1D23'. Remove tudo que não for letra/número."""
    if not texto:
        return ""
    return re.sub(r"[^A-Za-z0-9]", "", texto).upper()


def formato(placa: str) -> str | None:
    """'antiga', 'mercosul' ou None se não for placa brasileira válida."""
    p = normalizar(placa)
    if _RE_MERCOSUL.match(p):
        return "mercosul"
    if _RE_ANTIGA.match(p):
        return "antiga"
    return None


def valida(placa: str) -> bool:
    return formato(placa) is not None


@dataclass(frozen=True)
class Autorizacao:
    unidade: str = ""                 # ex.: "Bloco A apto 101"
    validade: date | None = None      # visitante: último dia válido

    def vigente(self, hoje: date) -> bool:
        return self.validade is None or hoje <= self.validade


@dataclass(frozen=True)
class Leitura:
    placa: str
    confianca: float                  # 0.0 a 1.0
    instante: float                   # time.monotonic() ou relógio dos testes
    sentido: str = "entrada"          # "entrada" | "saida"

    @property
    def placa_norm(self) -> str:
        return normalizar(self.placa)


def carregar_autorizadas(caminho: str) -> dict[str, Autorizacao]:
    autorizadas: dict[str, Autorizacao] = {}
    with open(caminho, encoding="utf-8") as fh:
        for linha in fh:
            texto = linha.split("#", 1)[0].strip()
            if not texto:
                continue
            partes = [p.strip() for p in texto.split(";")]
            placa = normalizar(partes[0])
            if not valida(placa):
                continue
            unidade = partes[1] if len(partes) > 1 else ""
            validade = None
            if len(partes) > 2:
                m = _RE_DATA.search(partes[2])
                if m:
                    validade = date.fromisoformat(m.group(1))
            autorizadas[placa] = Autorizacao(unidade=unidade, validade=validade)
    return autorizadas
