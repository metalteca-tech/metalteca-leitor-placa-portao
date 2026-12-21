"""Simulador da portaria: sem câmera, sem modelo, sem hardware.

Uso:  python3 -m leitor_placa.simulador
"""
from __future__ import annotations

from datetime import date

from .atuador import AtuadorSimulado
from .decisao import MotorDecisao
from .placas import Autorizacao, Leitura

# Placas fictícias: morador, morador e visitante com validade vencida
AUTORIZADAS = {
    "ABC1D23": Autorizacao("Bloco A apto 101"),
    "XYZ9876": Autorizacao("Bloco B apto 204"),
    "VIS1T23": Autorizacao("Visitante apto 101", validade=date(2026, 12, 19)),
}

# (placa, confiança, instante s, sentido)
ROTEIRO = [
    ("abc-1d23", 0.93, 0.0, "entrada"),    # morador chegando: 1
    ("ABC1D23", 0.91, 0.4, "entrada"),     # 2
    ("ABC1D2", 0.95, 0.8, "entrada"),      # leitura cortada: zera
    ("ABC1D23", 0.94, 1.2, "entrada"),     # recomeça: 1
    ("ABC1D23", 0.92, 1.6, "entrada"),     # 2
    ("ABC1D23", 0.90, 2.0, "entrada"),     # 3 -> ABRE (entrada)
    ("ABC1D23", 0.92, 3.0, "entrada"),     # já entrou: anti-passback (não reabre)
    ("ABC1D23", 0.93, 100.0, "entrada"),   # já está dentro: anti-passback
    ("QQQ1Q11", 0.97, 110.0, "entrada"),   # não cadastrada -> alerta portaria
    ("VIS1T23", 0.95, 120.0, "entrada"),   # visitante com validade vencida
    ("XYZ9876", 0.62, 130.0, "entrada"),   # confiança baixa: não conta
    ("XYZ9876", 0.88, 131.0, "entrada"),   # 1
    ("XYZ9876", 0.89, 131.4, "entrada"),   # 2
    ("XYZ9876", 0.90, 131.8, "entrada"),   # 3 -> ABRE (entrada)
    ("ABC1D23", 0.92, 200.0, "saida"),     # morador saindo: 1
    ("ABC1D23", 0.92, 200.4, "saida"),     # 2
    ("ABC1D23", 0.93, 200.8, "saida"),     # 3 -> ABRE (saída)
]


def main() -> None:
    motor = MotorDecisao(AUTORIZADAS, confianca_minima=0.80, confirmacoes=3,
                         cooldown_s=60.0, hoje=date(2026, 12, 20))
    atuador = AtuadorSimulado()
    for placa, conf, t, sentido in ROTEIRO:
        d = motor.processar(Leitura(placa, conf, t, sentido))
        marca = ">>> ABRIR" if d.abrir else "    "
        extra = f" [{d.unidade}]" if d.unidade else ""
        print(f"t={t:6.1f}s {sentido:7s} {placa:9s} conf={conf:.2f} {marca} "
              f"{d.motivo}{extra} (sequência {d.sequencia})", flush=True)
        if d.abrir:
            atuador.pulsar()
    print(f"\nAberturas simuladas: {atuador.pulsos} (esperado: 3)")


if __name__ == "__main__":
    main()
