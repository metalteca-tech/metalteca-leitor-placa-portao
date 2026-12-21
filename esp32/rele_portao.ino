// ESP32 na guarita: recebe POST /abrir e pulsa o relé em paralelo
// com a botoeira do motor do portão (igual apertar o botão).
// Troque SSID/senha/token antes de gravar. Rede local apenas:
// NÃO exponha este ESP32 direto na internet.
#include <WiFi.h>
#include <WebServer.h>

const char* SSID = "WIFI-DO-CONDOMINIO";
const char* SENHA = "TROQUE-A-SENHA";
const char* TOKEN = "TROQUE-ESTE-TOKEN";  // igual ao token_esp32 do config
const int PINO_RELE = 26;
const int PULSO_MS = 800;

WebServer server(80);

void setup() {
  pinMode(PINO_RELE, OUTPUT);
  digitalWrite(PINO_RELE, LOW);
  WiFi.begin(SSID, SENHA);
  while (WiFi.status() != WL_CONNECTED) delay(300);
  server.on("/abrir", HTTP_POST, []() {
    if (server.header("X-Token") != TOKEN) {
      server.send(401, "text/plain", "token invalido");
      return;
    }
    digitalWrite(PINO_RELE, HIGH);
    delay(PULSO_MS);
    digitalWrite(PINO_RELE, LOW);
    server.send(200, "text/plain", "ok");
  });
  server.begin();
}

void loop() { server.handleClient(); }
