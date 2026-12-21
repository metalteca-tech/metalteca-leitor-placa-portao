"""Leitor de placa que abre o portão do condomínio (@metalteca)."""
from .decisao import Decisao, MotorDecisao
from .placas import Autorizacao, Leitura, carregar_autorizadas, formato, normalizar, valida

__all__ = ["Autorizacao", "Decisao", "MotorDecisao", "Leitura", "carregar_autorizadas",
           "formato", "normalizar", "valida"]
