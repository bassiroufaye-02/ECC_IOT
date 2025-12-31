/*
 * Projet 17 : Application de la cryptographie dans l'IoT (capteurs + ECC)
 * ESP32 avec capteur DHT11
 * Envoie température et humidité au serveur via HTTP POST
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>
#include <ArduinoJson.h>

// Configuration WiFi
const char* ssid = "Bassirou_faye";           // Remplacez par votre SSID WiFi
const char* password = "basse.Faye@2002"; // Remplacez par votre mot de passe WiFi

// Configuration serveur

const char* server_url = "http://172.20.10.3:8000"; // IP de votre ordinateur
const char* device_id = "esp32_01";                   // ID de votre appareil

// Configuration DHT11
#define DHTPIN 4        // Pin connecté au DHT11 (GPIO 4)
#define DHTTYPE DHT11   // Type de capteur
DHT dht(DHTPIN, DHTTYPE);

// Variables
unsigned long lastReading = 0;
const unsigned long interval = 5000; // Lecture toutes les 5 secondes

// Forward declaration to ensure the function is visible before use
void sendSensorData(float temp, float hum);

void setup() {
  Serial.begin(9600);
  delay(1000);
  
  Serial.println("\n=== ESP32 DHT11 IoT Sensor ===");
  
  // Initialisation DHT11
  dht.begin();
  Serial.println("Capteur DHT11 initialisé");
  
  // Connexion WiFi
  WiFi.begin(ssid, password);
  Serial.print("Connexion au WiFi");
  
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(500);
    Serial.print(".");
    attempts++;
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi connecté!");
    Serial.print("Adresse IP: ");
    Serial.println(WiFi.localIP());
    Serial.print("URL du serveur: ");
    Serial.println(server_url);
  } else {
    Serial.println("\nÉchec de la connexion WiFi!");
  }
}

void loop() {
  // Vérifier la connexion WiFi
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi déconnecté, tentative de reconnexion...");
    WiFi.begin(ssid, password);
    delay(5000);
    return;
  }
  
  // Lire les données du capteur toutes les 5 secondes
  if (millis() - lastReading >= interval) {
    lastReading = millis();
    
    // Lecture température et humidité
    float humidity = dht.readHumidity();
    float temperature = dht.readTemperature();
    
    // Vérifier si la lecture a réussi
    if (isnan(humidity) || isnan(temperature)) {
      Serial.println("Erreur de lecture du capteur DHT11!");
      return;
    }
    
    // Afficher les valeurs sur le moniteur série
    Serial.println("\n--- Nouvelle lecture ---");
    Serial.print("Température: ");
    Serial.print(temperature);
    Serial.println(" °C");
    Serial.print("Humidité: ");
    Serial.print(humidity);
    Serial.println(" %");
    Serial.print("Adresse IP ESP32: ");
    Serial.println(WiFi.localIP());
    
    // Envoyer les données au serveur
    sendSensorData(temperature, humidity);
  }
  
  delay(1000);
}

void sendSensorData(float temp, float hum) {
  HTTPClient http;
  
  // Construire l'URL avec le device_id
  String url = String(server_url) + "/sensor/" + String(device_id);
  
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  
  // Créer le JSON avec les données du capteur
  StaticJsonDocument<200> doc;
  doc["device_id"] = device_id;
  doc["ip"] = WiFi.localIP().toString();
  doc["temp"] = temp;
  doc["hum"] = hum;
  doc["ts"] = millis() / 1000; // Timestamp en secondes
  
  String jsonPayload;
  serializeJson(doc, jsonPayload);
  
  Serial.println("Envoi des données au serveur...");
  Serial.print("URL: ");
  Serial.println(url);
  Serial.print("Payload: ");
  Serial.println(jsonPayload);
  
  // Envoyer la requête POST
  int httpResponseCode = http.POST(jsonPayload);
  
  if (httpResponseCode > 0) {
    Serial.print("Code de réponse HTTP: ");
    Serial.println(httpResponseCode);
    
    if (httpResponseCode == 200) {
      String response = http.getString();
      Serial.print("Réponse du serveur: ");
      Serial.println(response);
      Serial.println("✓ Données envoyées avec succès!");
    } else {
      Serial.print("✗ Erreur HTTP: ");
      Serial.println(httpResponseCode);
    }
  } else {
    Serial.print("✗ Erreur de connexion: ");
    Serial.println(http.errorToString(httpResponseCode));
  }
  
  http.end();
}
