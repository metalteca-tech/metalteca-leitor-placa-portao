"""Adaptador do FastALPR (dependência OPCIONAL, import tardio).

Verificado em 2026-12-20 no repositório oficial
https://github.com/ankandrew/fast-alpr (licença MIT):
- pacote pip: `fast-alpr`, e é obrigatório um extra de runtime ONNX:
  CPU `fast-alpr[onnx]`, NVIDIA `fast-alpr[onnx-gpu]`,
  Intel/OpenVINO `fast-alpr[onnx-openvino]`, DirectML `fast-alpr[onnx-directml]`;
- uso: `from fast_alpr import ALPR`,
  `ALPR(detector_model="yolo-v9-t-384-license-plate-end2end",
        ocr_model="cct-xs-v2-global-model")`,
  `resultados = alpr.predict(frame_ou_caminho)`;
- cada resultado tem `.detection.bounding_box` e `.ocr` (pode ser None)
  com `.ocr.text` e `.ocr.confidence` (float ou lista por caractere —
  aqui usamos a média quando for lista).

Sem o pacote instalado, importar este módulo não quebra nada; só
`LeitorFastAlpr()` levanta erro explicando o que instalar.
"""
from __future__ import annotations

import statistics
import time

from .placas import Leitura


def _confianca_media(conf) -> float:
    if conf is None:
        return 0.0
    if isinstance(conf, (list, tuple)):
        valores = [float(c) for c in conf if c is not None]
        return statistics.mean(valores) if valores else 0.0
    return float(conf)


class LeitorFastAlpr:
    def __init__(self, detector_model: str = "yolo-v9-t-384-license-plate-end2end",
                 ocr_model: str = "cct-xs-v2-global-model"):
        try:
            from fast_alpr import ALPR
        except ImportError as exc:
            raise RuntimeError(
                "FastALPR não instalado. Instale UM runtime ONNX, ex.: "
                "pip install 'fast-alpr[onnx]'  (CPU) ou "
                "'fast-alpr[onnx-gpu]' (NVIDIA). Veja o README."
            ) from exc
        self._alpr = ALPR(detector_model=detector_model, ocr_model=ocr_model)

    def ler(self, frame_ou_caminho) -> list[Leitura]:
        """frame: caminho de imagem ou array numpy (BGR do OpenCV)."""
        agora = time.monotonic()
        leituras: list[Leitura] = []
        for resultado in self._alpr.predict(frame_ou_caminho):
            ocr = getattr(resultado, "ocr", None)
            if ocr is None or not getattr(ocr, "text", None):
                continue
            leituras.append(Leitura(placa=ocr.text,
                                    confianca=_confianca_media(ocr.confidence),
                                    instante=agora))
        return leituras
