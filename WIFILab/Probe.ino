#include <WiFi.h>
#include <HTTPClient.h>
#include "settings.h"

unsigned long sentAt, retryAt;
uint32_t seq = 0;
int lastPost = -1;

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(SSID, PASS);
  retryAt = millis();
  sentAt = millis() - 2000UL;
}
void loop() {
  delay(20);
  unsigned long now = millis();
  if (WiFi.status() != WL_CONNECTED) {
    lastPost = -1;
    if (now - retryAt >= 10000UL) {
      retryAt = now;
      Serial.println("WiFi disconnected, retrying");
      WiFi.reconnect();
    }
    return;
  }
  if (now - sentAt < 2000UL) return;
  sentAt = now;
  int rssi = WiFi.RSSI();
  Serial.print("ESP32 IP: ");
  Serial.println(WiFi.localIP());

  Serial.print("Gateway: ");
  Serial.println(WiFi.gatewayIP());

  Serial.print("Subnet: ");
  Serial.println(WiFi.subnetMask());

  Serial.print("SSID: ");
  Serial.println(WiFi.SSID());

  Serial.print("Target URL: ");
  Serial.println(URL);
  char body[128];
  snprintf(body,sizeof(body),"{\"seq\":%lu,\"rssi\":%d,\"prev_ms\":%d}",
           (unsigned long)++seq,rssi,lastPost);
  WiFiClient client;
  HTTPClient http;
  if (!http.begin(client, URL)) {
    Serial.println("Check URL");
    lastPost = -1;
    return;
  }
  http.setConnectTimeout(700);
  http.setTimeout(900);
  http.addHeader("Content-Type","application/json");
  http.addHeader("X-Key",KEY);
  unsigned long start = millis();
  int code = http.POST(String(body));
  int elapsed = millis()-start;
  lastPost = code == 200 ? elapsed : -1;
  Serial.printf("seq=%lu RSSI=%d dBm HTTP=%d time=%d ms\n",
                (unsigned long)seq,rssi,code,elapsed);
  http.end();
}
