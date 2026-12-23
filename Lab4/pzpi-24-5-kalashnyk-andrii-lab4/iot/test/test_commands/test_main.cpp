// Команди монітора порту.
#include <unity.h>

#include "CommandParser.h"

void setUp() {}
void tearDown() {}

static void assertType(CommandType expected, const char* line) {
    TEST_ASSERT_TRUE_MESSAGE(parseCommand(line).type == expected, line);
}

static void test_simple_commands_ignore_case_and_spaces() {
    assertType(CommandType::Help, "help");
    assertType(CommandType::Status, "  STATUS \r");
    assertType(CommandType::Show, "Show");
    assertType(CommandType::Raw, "raw");
    assertType(CommandType::Test, "test");
    assertType(CommandType::Sync, "sync");
    assertType(CommandType::Reboot, "reboot");
    assertType(CommandType::FactoryReset, "Factory-Reset");
    assertType(CommandType::Yes, "yes");
}

static void test_empty_and_unknown() {
    assertType(CommandType::Empty, "");
    assertType(CommandType::Empty, "  \t\r\n");
    assertType(CommandType::Unknown, "hello");
    assertType(CommandType::Invalid, "reboot now");
}

static void test_wifi() {
    Command c = parseCommand("wifi \"Моя мережа\"   \"пароль 123\"");
    TEST_ASSERT_TRUE(c.type == CommandType::Wifi);
    TEST_ASSERT_EQUAL_STRING("Моя мережа", c.arg1.c_str());
    TEST_ASSERT_EQUAL_STRING("пароль 123", c.arg2.c_str());

    c = parseCommand("WIFI Home Secret123");
    TEST_ASSERT_EQUAL_STRING("Home", c.arg1.c_str());
    TEST_ASSERT_EQUAL_STRING("Secret123", c.arg2.c_str());

    c = parseCommand("wifi Wokwi-GUEST");
    TEST_ASSERT_TRUE(c.type == CommandType::Wifi);
    TEST_ASSERT_EQUAL_STRING("", c.arg2.c_str());
    assertType(CommandType::Wifi, "wifi \"Wokwi-GUEST\" \"\"");
}

static void test_wifi_errors() {
    assertType(CommandType::Invalid, "wifi");
    assertType(CommandType::Invalid, "wifi \"\"");
    assertType(CommandType::Invalid, "wifi \"Home");
    assertType(CommandType::Invalid, "wifi Home short");
    assertType(CommandType::Invalid, "wifi My Home Secret123");
    assertType(CommandType::Invalid, "wifi 123456789012345678901234567890123");
}

static void test_key_may_start_with_dash() {
    Command c = parseCommand("key -AbC_12-x\r");
    TEST_ASSERT_TRUE(c.type == CommandType::Key);
    TEST_ASSERT_EQUAL_STRING("-AbC_12-x", c.arg1.c_str());
    TEST_ASSERT_EQUAL_STRING("--help", parseCommand("KEY   --help  ").arg1.c_str());
    assertType(CommandType::Invalid, "key");
    assertType(CommandType::Invalid, "key one two");
}

static void test_server() {
    TEST_ASSERT_EQUAL_STRING("http://localhost:8000", parseCommand("server http://localhost:8000/").arg1.c_str());
    TEST_ASSERT_EQUAL_STRING("https://a.example.com", parseCommand("server HTTPS://a.example.com//").arg1.c_str());
    assertType(CommandType::Invalid, "server");
    assertType(CommandType::Invalid, "server localhost:8000");
    assertType(CommandType::Invalid, "server ftp://localhost");
    assertType(CommandType::Invalid, "server http://");
    assertType(CommandType::Invalid, "server http://a b");
}

static void test_power() {
    assertType(CommandType::PowerEco, "power eco");
    assertType(CommandType::PowerNormal, "Power NORMAL");
    assertType(CommandType::Invalid, "power");
    assertType(CommandType::Invalid, "power off");
}

static std::string filtered(const std::string& input) {
    InputFilter filter;
    std::string text;
    for (char c : input) {
        if (filter.accept(c)) text += c;
    }
    return text;
}

static void test_arrow_keys_are_ignored() {
    TEST_ASSERT_EQUAL_STRING("power normal", filtered("power \x1b[Dnormal\x1b[A").c_str());
    TEST_ASSERT_EQUAL_STRING("test", filtered("\x1bOHte\x1b[3~st\x1b[1;5C").c_str());
    TEST_ASSERT_EQUAL_STRING("raw", filtered("r\x03" "a\tw").c_str());
    TEST_ASSERT_EQUAL_STRING("wifi Мережа", filtered("wifi Мережа").c_str());
}

static void test_input_echo_hides_secrets() {
    TEST_ASSERT_EQUAL_STRING("test", maskInput("test").c_str());
    TEST_ASSERT_EQUAL_STRING("factory-reset", maskInput("factory-reset").c_str());
    TEST_ASSERT_EQUAL_STRING("server http://a:8000", maskInput("server http://a:8000").c_str());
    TEST_ASSERT_EQUAL_STRING("key ", maskInput("key ").c_str());
    TEST_ASSERT_EQUAL_STRING("KEY ****", maskInput("KEY -aB1").c_str());
    TEST_ASSERT_EQUAL_STRING("  key ***", maskInput("  key abc").c_str());
    TEST_ASSERT_EQUAL_STRING("wifi ****** **********", maskInput("wifi \"Home\" \"пароль12\"").c_str());
    TEST_ASSERT_EQUAL_STRING("kye ***", maskInput("kye abc").c_str());
    TEST_ASSERT_EQUAL_STRING("abcdefghijklm***", maskInput("abcdefghijklmnop").c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_simple_commands_ignore_case_and_spaces);
    RUN_TEST(test_empty_and_unknown);
    RUN_TEST(test_wifi);
    RUN_TEST(test_wifi_errors);
    RUN_TEST(test_key_may_start_with_dash);
    RUN_TEST(test_server);
    RUN_TEST(test_power);
    RUN_TEST(test_input_echo_hides_secrets);
    RUN_TEST(test_arrow_keys_are_ignored);
    return UNITY_END();
}
