#include "ApiClient.h"

#include <HTTPClient.h>
#include <WiFiClientSecure.h>

#include "ca_cert.h"
#include "config.h"

void ApiClient::configure(const std::string& serverUrl, const std::string& key) {
    serverUrl_ = serverUrl;
    key_ = key;
}

bool ApiClient::secure() const { return serverUrl_.compare(0, 8, "https://") == 0; }

bool ApiClient::hasCertificate() { return CA_CERT[0] != '\0'; }

ApiResponse ApiClient::getConfig() { return request("/api/device/config", nullptr); }

ApiResponse ApiClient::postMeasurements(const std::string& json) {
    return request("/api/device/measurements", &json);
}

ApiResponse ApiClient::request(const char* path, const std::string* body) {
    // Клієнти оголошено раніше за HTTPClient: він звертається до них у деструкторі
    WiFiClient plain;
    WiFiClientSecure encrypted;
    HTTPClient http;
    ApiResponse response;

    WiFiClient* client = &plain;
    if (secure()) {
        if (hasCertificate()) encrypted.setCACert(CA_CERT);
        else encrypted.setInsecure();
        encrypted.setHandshakeTimeout(config::HTTP_RESPONSE_MS / 1000);
        client = &encrypted;
    }

    http.setConnectTimeout(config::HTTP_CONNECT_MS);
    http.setTimeout(config::HTTP_RESPONSE_MS);
    http.setReuse(false);
    if (!http.begin(*client, (serverUrl_ + path).c_str())) {
        response.status = -1;
        response.error = "хибна адреса сервера";
        return response;
    }
    http.addHeader("X-Device-Key", key_.c_str());
    if (body == nullptr) {
        response.status = http.GET();
    } else {
        http.addHeader("Content-Type", "application/json");
        response.status = http.POST(reinterpret_cast<uint8_t*>(const_cast<char*>(body->data())), body->size());
    }
    if (response.status > 0) response.body = http.getString().c_str();
    else response.error = http.errorToString(response.status).c_str();
    http.end();
    return response;
}
