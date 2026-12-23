// Запити до сервера протоколом HTTP або HTTPS.
#pragma once

#include <string>

struct ApiResponse {
    int status = 0;     // код HTTP; від'ємний — відповіді не було
    std::string body;
    std::string error;  // причина, якщо відповіді не було
};

class ApiClient {
public:
    void configure(const std::string& serverUrl, const std::string& key);
    bool secure() const;
    static bool hasCertificate();

    ApiResponse getConfig();
    ApiResponse postMeasurements(const std::string& json);

private:
    // body == nullptr — запит GET
    ApiResponse request(const char* path, const std::string* body);

    std::string serverUrl_;
    std::string key_;
};
