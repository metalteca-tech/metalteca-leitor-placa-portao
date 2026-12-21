"""Alerta pra portaria: webhook genérico (Home Assistant, ntfy, etc.).

Sem URL configurada, não faz nada. Falha de rede no alerta nunca
impede a abertura nem derruba o programa.
"""
from __future__ import annotations

import json
import urllib.request


class Alerta:
    def __init__(self, webhook_url: str = "", timeout_s: float = 3.0):
        self.webhook_url = webhook_url
        self.timeout_s = timeout_s

    def enviar(self, placa: str, motivo: str, unidade: str = "", sentido: str = "entrada") -> bool:
        if not self.webhook_url:
            return False
        corpo = json.dumps({"placa": placa, "motivo": motivo, "unidade": unidade, "sentido": sentido,
                            "origem": "leitor-placa-portao"}).encode()
        req = urllib.request.Request(self.webhook_url, data=corpo, method="POST")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s):
                return True
        except Exception as exc:  # alerta é acessório, nunca trava o portão
            print(f"[alerta] falhou ({exc}); seguindo sem alerta")
            return False
