"""Decisão abrir/não abrir na portaria do condomínio.

Regras (anti-leitura-errada e anti-abuso):
- placa válida (antiga/Mercosul), cadastrada e dentro da validade
  (visitante temporário expira sozinho);
- confiança do OCR >= confianca_minima;
- MESMA placa lida `confirmacoes` vezes seguidas no mesmo sentido
  (leitura diferente/inválida zera a sequência);
- cooldown após abrir (carro parado não pulsa o relé de novo);
- anti-passback simples: quem já entrou não abre a ENTRADA de novo
  sem antes registrar a saída (dificulta emprestar/clonar a placa
  pra dois carros). A saída sempre pode abrir pra quem está dentro.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .placas import Autorizacao, Leitura, valida


@dataclass
class Decisao:
    abrir: bool
    motivo: str  # aberta | aguardando_confirmacao | nao_cadastrada |
    #              validade_vencida | confianca_baixa | placa_invalida |
    #              cooldown | anti_passback
    placa: str
    unidade: str = ""
    sequencia: int = 0


@dataclass
class MotorDecisao:
    autorizadas: dict[str, Autorizacao]
    confianca_minima: float = 0.80
    confirmacoes: int = 3
    cooldown_s: float = 60.0
    anti_passback: bool = True
    hoje: date | None = None  # injetável nos testes; None = data real
    _chave_seq: tuple[str, str] = field(default=("", ""), init=False)
    _seq: int = field(default=0, init=False)
    _ultima_abertura: float = field(default=float("-inf"), init=False)
    _dentro: set[str] = field(default_factory=set, init=False)

    def _hoje(self) -> date:
        return self.hoje or date.today()

    def processar(self, leitura: Leitura) -> Decisao:
        placa, sentido = leitura.placa_norm, leitura.sentido
        aut = self.autorizadas.get(placa)
        unidade = aut.unidade if aut else ""

        if not valida(placa):
            self._zerar()
            return Decisao(False, "placa_invalida", placa)
        if leitura.confianca < self.confianca_minima:
            self._zerar()
            return Decisao(False, "confianca_baixa", placa, unidade)
        if aut is None:
            self._zerar()
            return Decisao(False, "nao_cadastrada", placa)
        if not aut.vigente(self._hoje()):
            self._zerar()
            return Decisao(False, "validade_vencida", placa, unidade)
        if (self.anti_passback and sentido == "entrada"
                and placa in self._dentro):
            self._zerar()
            return Decisao(False, "anti_passback", placa, unidade)
        if leitura.instante - self._ultima_abertura < self.cooldown_s:
            return Decisao(False, "cooldown", placa, unidade, self._seq)

        chave = (placa, sentido)
        if chave == self._chave_seq:
            self._seq += 1
        else:
            self._chave_seq, self._seq = chave, 1

        if self._seq >= self.confirmacoes:
            self._ultima_abertura = leitura.instante
            if sentido == "entrada":
                self._dentro.add(placa)
            else:
                self._dentro.discard(placa)
            seq = self._seq
            self._zerar()
            return Decisao(True, "aberta", placa, unidade, seq)
        return Decisao(False, "aguardando_confirmacao", placa, unidade, self._seq)

    def _zerar(self) -> None:
        self._chave_seq, self._seq = ("", ""), 0
