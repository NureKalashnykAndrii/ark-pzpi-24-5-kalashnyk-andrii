#include "Clock.h"

#include <cstdio>

void Clock::sync(int64_t serverUtcS, int64_t uptimeS) {
    offsetS_ = serverUtcS - uptimeS;
    synced_ = true;
}

int64_t Clock::stamp(int64_t uptimeS) {
    int64_t utc = toUtc(uptimeS);
    if (utc <= lastStampS_) utc = lastStampS_ + 1;
    lastStampS_ = utc;
    return utc;
}

namespace timefmt {

// Дні від 1970-01-01 за григоріанським календарем (рік починається з березня,
// щоб 29 лютого було останнім днем).
static int64_t daysFromDate(int y, int m, int d) {
    if (m <= 2) y--;
    int64_t era = y / 400;
    int yoe = y - static_cast<int>(era * 400);
    int doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    int doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + doe - 719468;
}

static void dateFromDays(int64_t days, int& y, int& m, int& d) {
    days += 719468;
    int64_t era = days / 146097;
    int doe = static_cast<int>(days - era * 146097);
    int yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    int doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    int mp = (5 * doy + 2) / 153;
    d = doy - (153 * mp + 2) / 5 + 1;
    m = mp + (mp < 10 ? 3 : -9);
    y = static_cast<int>(yoe + era * 400) + (m <= 2 ? 1 : 0);
}

std::string iso(int64_t utcS) {
    int y, m, d;
    dateFromDays(utcS / 86400, y, m, d);
    char text[48];
    snprintf(text, sizeof(text), "%04d-%02d-%02dT%sZ", y, m, d, clock(utcS).c_str());
    return text;
}

std::string clock(int64_t seconds) {
    int s = static_cast<int>(seconds % 86400);
    char text[40];
    snprintf(text, sizeof(text), "%02d:%02d:%02d", s / 3600, s / 60 % 60, s % 60);
    return text;
}

bool parseIso(const std::string& text, int64_t& utcS) {
    int y, mo, d, h, mi, s, used = 0;
    if (sscanf(text.c_str(), "%4d-%2d-%2dT%2d:%2d:%2d%n", &y, &mo, &d, &h, &mi, &s, &used) != 6) return false;
    if (y < 2020 || mo < 1 || mo > 12 || d < 1 || d > 31 || h > 23 || mi > 59 || s > 60) return false;

    size_t pos = static_cast<size_t>(used);
    if (pos < text.size() && text[pos] == '.') {
        pos++;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') pos++;
    }
    int64_t zone = 0;
    std::string suffix = text.substr(pos);
    if (suffix != "Z") {
        char sign;
        int zh, zm;
        if (sscanf(suffix.c_str(), "%c%2d:%2d", &sign, &zh, &zm) != 3 || (sign != '+' && sign != '-')) return false;
        zone = (zh * 60 + zm) * 60 * (sign == '+' ? 1 : -1);
    }
    utcS = daysFromDate(y, mo, d) * 86400 + h * 3600 + mi * 60 + s - zone;
    return true;
}

}  // namespace timefmt
