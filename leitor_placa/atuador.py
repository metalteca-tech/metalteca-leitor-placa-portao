"""Acionamento do portão atrás de uma interface.

SEGURANÇA: o padrão é o modo simulado. Hardware real só é acionado se
a configuração pedir explicitamente (modo "http" ou "gpio" no config).
O relé trabalha em pulso (fecha o contato por ~0,8 s, igual apertar o
botão do controle), ligado em paralelo com a botoeira do motor.
"""
from __future__ import annotations

import urllib.request
from typing import Protocol


class Atuador(Protocol):
    def pulsar(self) -> None: ...


class AtuadorSimulado:
    """Não aciona nada: só registra. É o padrão."""

    def __init__(self) -> None:
        self.pulsos = 0

    def pulsar(self) -> None:
        self.pulsos += 1
        print(f"[simulado] relé pulsaria agora (pulso nº {self.pulsos})")


class AtuadorHttpEsp32:
    """POST http://<esp32>/abrir — o ESP32 pulsa o relé (ver esp32/)."""

    def __init__(self, url: str, token: str = "", timeout_s: float = 3.0):
        self.url, self.token, self.timeout_s = url, token, timeout_s

    def pulsar(self) -> None:
        req = urllib.request.Request(self.url, data=b"{}", method="POST")
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("X-Token", self.token)
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            if resp.status >= 300:
                raise RuntimeError(f"ESP32 respondeu HTTP {resp.status}")


class AtuadorGpio:
    """Relé ligado direto num GPIO (Raspberry Pi). Import opcional."""

    def __init__(self, pino: int = 17, pulso_s: float = 0.8, ativo_baixo: bool = True):
        try:
            from gpiozero import OutputDevice  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "gpiozero não instalado: pip install gpiozero (só no Raspberry Pi)"
            ) from exc
        self._dev = OutputDevice(pino, active_high=not ativo_baixo, initial_value=False)
        self.pulso_s = pulso_s

    def pulsar(self) -> None:
        import time

        self._dev.on()
        time.sleep(self.pulso_s)
        self._dev.off()


def criar_atuador(cfg: dict) -> Atuador:
    modo = str(cfg.get("modo", "simulado")).lower()
    if modo == "simulado":
        return AtuadorSimulado()
    if modo == "http":
        url = cfg.get("url_esp32", "")
        if not url:
            raise ValueError("modo http exige url_esp32 no config")
        return AtuadorHttpEsp32(url, token=cfg.get("token_esp32", ""))
    if modo == "gpio":
        return AtuadorGpio(pino=int(cfg.get("pino_gpio", 17)),
                           pulso_s=float(cfg.get("pulso_s", 0.8)))
    raise ValueError(f"modo de atuador desconhecido: {modo!r} (simulado|http|gpio)")
