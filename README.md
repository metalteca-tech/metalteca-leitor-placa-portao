# Leitor de placa que abre o portão do condomínio

Projeto aberto do **@metalteca** para condomínios e prédios: a câmera da
guarita lê a placa do carro, o programa confere se ela está cadastrada
(morador por bloco/apartamento, visitante com validade), confirma a
leitura **3 vezes seguidas** com confiança mínima de **0,80** e só então
pulsa o relé do portão. Placa não cadastrada gera **alerta pra portaria**
e tudo fica registrado (entrada/saída, unidade, data e hora).

> Começa em **modo simulado**: nenhum hardware é acionado até você
> configurar explicitamente o relé. Teste na bancada antes de ligar
> no portão de verdade.

## Como funciona

```
câmera IP na guarita ──RTSP──▶ mini PC (FastALPR lê a placa)
                                  │  confere lista + validade
                                  │  3 leituras iguais, conf. ≥ 0,80
                                  │  anti-passback + cooldown 60 s
                                  ▼
                        ESP32 + relé ──pulso 0,8 s──▶ botoeira do motor
                                  │
                        registro CSV/SQLite + alerta pra portaria
```

- **Cadastro por unidade:** arquivo texto simples, uma placa por linha:
  `ABC1D23 ; Bloco A apto 101`. Visitante ganha validade e expira sozinho:
  `VIS2T34 ; Visitante apto 204 ; visitante ate 2026-12-31`.
- **Anti-passback simples:** quem já entrou não abre a entrada de novo
  sem registrar a saída. Dificulta dois carros com a mesma placa.
- **Entrada e saída:** uma câmera por sentido (`sentido_camera` no
  config) ou duas instâncias do programa, uma pra cada câmera.
- **Leitura da placa:** [FastALPR](https://github.com/ankandrew/fast-alpr)
  (código aberto, licença MIT — verificado no repositório oficial em
  2026-12-20): detector YOLO + OCR em ONNX, pacote pip `fast-alpr`,
  API `ALPR(detector_model=..., ocr_model=...).predict(frame)`.
  É dependência **opcional**: a lógica de decisão e os testes rodam
  sem ela, sem câmera e sem baixar modelo.

## Lista de materiais

1. Câmera IP externa RTSP/PoE — IP66, 1080p ou mais, lente conforme a
   distância (tabela abaixo); não compre câmera fechada de aplicativo
2. Mini PC Intel N100 — 8 GB de RAM ou mais, fica na guarita rodando o programa
3. Switch PoE 4 portas 802.3af — alimenta a câmera pelo cabo de rede
4. ESP32 + módulo relé 1 canal — pulsa a botoeira do motor do portão
5. Fonte 5 V/12 V + nobreak — portaria não pode parar quando cai a energia
6. Cabo de rede Cat5e/Cat6 + caixa hermética — câmera, ESP32 e emendas protegidos

## Instalação

Pré-requisito: Python 3.10+ no mini PC da guarita.

```bash
# 1) Teste a lógica sem câmera e sem instalar nada:
python3 -m unittest discover -s tests -v
python3 -m leitor_placa.simulador

# 2) Para ler placa de verdade, instale UM runtime ONNX + OpenCV:
pip install -r requirements-opcional.txt   # CPU: fast-alpr[onnx]
#    NVIDIA: fast-alpr[onnx-gpu] | Intel: fast-alpr[onnx-openvino]

# 3) Configure:
cp config.exemplo.json config.json
cp placas-autorizadas.exemplo.txt placas-autorizadas.txt
#    edite placas-autorizadas.txt com os moradores (placa ; bloco/apto)
export LEITOR_RTSP_URL="rtsp://usuario:SENHA@192.168.0.64:554/stream1"

# 4) Teste numa foto antes do ao vivo (modo simulado, não abre nada):
python3 -m leitor_placa.app --config config.json --imagem foto-do-carro.jpg

# 5) Ao vivo:
python3 -m leitor_placa.app --config config.json
```

Para acionar o portão de verdade: grave `esp32/rele_portao.ino` no
ESP32 (troque Wi-Fi e token), ligue o relé **em paralelo com a
botoeira** do motor e mude no `config.json`:
`"atuador": {"modo": "http", "url_esp32": "http://IP-DO-ESP32/abrir", "token_esp32": "..."}`.
Alternativa: relé direto num GPIO de Raspberry Pi (`"modo": "gpio"`).

Alerta pra portaria: preencha `webhook_alerta` com a URL do seu
Home Assistant/ntfy/etc. — placa não cadastrada, visitante vencido e
anti-passback disparam o aviso. Registro: `registro_csv` ou
`registro_sqlite` no config.

## Calibração da câmera (guarita)

Alvo: a placa ocupando **60 px ou mais** de largura na imagem,
câmera a **2,2–3,0 m** de altura, ângulo lateral de no máximo **30°**
em relação ao carro, apontando pra onde o carro **para** antes do portão.

| Distância câmera → carro | Lente | Altura |
|---|---|---|
| até 4 m | 2,8 mm | 2,2–2,6 m |
| 4–7 m | 4 mm | 2,4–3,0 m |
| 7–10 m | 6 mm | 2,6–3,0 m |

Checklist: placa limpa e sem capa escura; à noite, iluminação branca
na guarita ou refletor IR (farol direto na lente cega a leitura);
teste com os carros dos moradores em horários diferentes antes de
liberar; ajuste `confianca_minima`/`confirmacoes` pelo registro —
se morador legítimo está sendo barrado, o problema costuma ser
ângulo/luz, não o número.

## Limites honestos

- **Placa clonada abre.** Isto é conveniência pra morador, não
  controle de acesso de alta segurança. Mantenha porteiro, controle
  remoto e a botoeira manual como reserva — e o síndico ciente.
- Placa suja, amassada, com capa, ângulo ruim, noite sem luz e chuva
  fazem a leitura errar ou não acontecer. As 3 confirmações reduzem
  abertura errada, mas não fazem milagre.
- Anti-passback é simples e em memória: se o programa reiniciar,
  ele esquece quem está dentro. Não substitui sistema profissional.
- **LGPD:** placa + unidade + horário é dado pessoal de morador.
  Guarde só o registro necessário, restrinja quem acessa o arquivo,
  defina prazo de descarte com o síndico e avise os moradores
  (câmera só externa, na guarita, com placa de aviso).
- Nunca exponha câmera, ESP32 ou mini PC direto na internet.
  Acesso remoto só por VPN/Tailscale, senha padrão trocada.

## Estrutura

```
leitor_placa/
  placas.py              normalização/validação BR + cadastro por unidade
  decisao.py             confiança, 3 confirmações, cooldown, anti-passback
  atuador.py             relé: simulado (padrão) | HTTP/ESP32 | GPIO
  registro.py            eventos em CSV ou SQLite
  alerta.py              webhook pra portaria
  adaptador_fastalpr.py  FastALPR opcional (import tardio)
  simulador.py           roteiro de portaria sem câmera
  app.py                 RTSP/imagem -> decisão -> relé
esp32/rele_portao.ino    firmware do relé na guarita
tests/                   testes da lógica (sem câmera/modelo)
```

## Licença

MIT — use, adapte e instale no seu condomínio. O FastALPR é de
terceiros, também MIT, no repositório oficial dele.
