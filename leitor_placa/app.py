"""Portaria: câmera RTSP (ou imagem) -> FastALPR -> decisão -> relé do portão.

Uso:
  python3 -m leitor_placa.app --config config.json           # RTSP ao vivo
  python3 -m leitor_placa.app --config config.json --imagem foto.jpg

A URL RTSP (com senha) vem de variável de ambiente LEITOR_RTSP_URL ou
do config local — nunca comite credencial. OpenCV e FastALPR são
dependências opcionais (requirements-opcional.txt).
"""
from __future__ import annotations

import argparse
import json
import os
import time

from .adaptador_fastalpr import LeitorFastAlpr
from .alerta import Alerta
from .atuador import criar_atuador
from .decisao import MotorDecisao
from .placas import Leitura, carregar_autorizadas
from .registro import RegistroCsv, RegistroSqlite


def carregar_config(caminho: str) -> dict:
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


def montar(cfg: dict):
    autorizadas = carregar_autorizadas(cfg.get("arquivo_placas", "placas-autorizadas.txt"))
    if not autorizadas:
        raise SystemExit("Nenhuma placa válida no arquivo de autorizadas. "
                         "Confira placas-autorizadas.txt (uma por linha).")
    motor = MotorDecisao(
        autorizadas,
        confianca_minima=float(cfg.get("confianca_minima", 0.80)),
        confirmacoes=int(cfg.get("confirmacoes", 3)),
        cooldown_s=float(cfg.get("cooldown_s", 60)),
    )
    atuador = criar_atuador(cfg.get("atuador", {}))
    alerta = Alerta(cfg.get("webhook_alerta", ""))
    registro = None
    if cfg.get("registro_csv"):
        registro = RegistroCsv(cfg["registro_csv"])
    elif cfg.get("registro_sqlite"):
        registro = RegistroSqlite(cfg["registro_sqlite"])
    leitor = LeitorFastAlpr(cfg.get("detector_model", "yolo-v9-t-384-license-plate-end2end"),
                            cfg.get("ocr_model", "cct-xs-v2-global-model"))
    return motor, atuador, alerta, registro, leitor


def tratar_leituras(leituras, motor, atuador, alerta, registro, sentido="entrada") -> None:
    for leitura in leituras:
        leitura = Leitura(leitura.placa, leitura.confianca, leitura.instante, sentido)
        d = motor.processar(leitura)
        print(f"{sentido} {d.placa} [{d.unidade or '-'}] conf={leitura.confianca:.2f} -> {d.motivo}")
        if registro:
            registro.registrar(d.placa, leitura.confianca, d.abrir, d.motivo, d.unidade, sentido)
        if d.abrir:
            atuador.pulsar()
            alerta.enviar(d.placa, "portao_aberto", d.unidade, sentido)
        elif d.motivo in ("nao_cadastrada", "validade_vencida", "anti_passback"):
            alerta.enviar(d.placa, d.motivo, d.unidade, sentido)  # avisa a portaria


def rodar_rtsp(cfg, motor, atuador, alerta, registro, leitor) -> None:
    try:
        import cv2
    except ImportError as exc:
        raise SystemExit("OpenCV não instalado: pip install opencv-python-headless") from exc
    url = os.environ.get("LEITOR_RTSP_URL") or cfg.get("rtsp_url", "")
    if not url:
        raise SystemExit("Defina LEITOR_RTSP_URL (ambiente) ou rtsp_url no config.")
    intervalo = float(cfg.get("intervalo_quadros_s", 0.4))
    while True:
        cap = cv2.VideoCapture(url)
        if not cap.isOpened():
            print("Câmera inacessível, tentando de novo em 5 s...")
            time.sleep(5)
            continue
        print("Lendo a câmera (Ctrl+C para parar)...")
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                tratar_leituras(leitor.ler(frame), motor, atuador, alerta, registro, cfg.get("sentido_camera", "entrada"))
                time.sleep(intervalo)
        finally:
            cap.release()
        print("Stream caiu, reconectando em 5 s...")
        time.sleep(5)


def main() -> None:
    ap = argparse.ArgumentParser(description="Leitor de placa que abre o portão do condomínio")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--imagem", help="testa numa foto em vez do RTSP")
    args = ap.parse_args()
    cfg = carregar_config(args.config)
    motor, atuador, alerta, registro, leitor = montar(cfg)
    try:
        if args.imagem:
            tratar_leituras(leitor.ler(args.imagem), motor, atuador, alerta, registro, cfg.get("sentido_camera", "entrada"))
        else:
            rodar_rtsp(cfg, motor, atuador, alerta, registro, leitor)
    except KeyboardInterrupt:
        print("\nParado.")
    finally:
        if registro:
            registro.fechar()


if __name__ == "__main__":
    main()
