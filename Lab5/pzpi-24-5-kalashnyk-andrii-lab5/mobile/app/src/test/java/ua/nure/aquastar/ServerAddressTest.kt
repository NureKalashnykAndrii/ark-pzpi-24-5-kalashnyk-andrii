package ua.nure.aquastar

import org.junit.Assert.assertEquals
import org.junit.Test
import ua.nure.aquastar.logic.ServerAddress
import ua.nure.aquastar.logic.ServerAddress.InsecureHttp
import ua.nure.aquastar.logic.ServerAddress.Malformed
import ua.nure.aquastar.logic.ServerAddress.Valid

class ServerAddressTest {
    private fun check(input: String, expected: ServerAddress) = assertEquals(input, expected, ServerAddress.parse(input))

    @Test
    fun `https дозволено будь-який`() {
        check("https://aquastar.example.com", Valid("https://aquastar.example.com"))
        check(" https://8.8.8.8:8443/ ", Valid("https://8.8.8.8:8443"))
    }

    @Test
    fun `http дозволено лише в приватній мережі`() {
        listOf("localhost:8080", "127.0.0.1:8080", "127.9.9.9", "10.1.2.3", "172.16.0.1", "172.31.255.255", "192.168.0.10:8080")
            .forEach { check("http://$it", Valid("http://$it")) }
        listOf("example.com", "8.8.8.8", "172.15.0.1", "172.32.0.1", "192.169.0.1", "11.0.0.1", "169.254.1.1")
            .forEach { check("http://$it", InsecureHttp) }
    }

    @Test
    fun `схожі на приватні імена не обманюють перевірку`() {
        listOf("localhost.example.com", "192.168.0.1.example.com", "10.0.0.1.nip.io", "127.1", "10.0.0")
            .forEach { check("http://$it", InsecureHttp) }
        check("http://192.168.0.1@example.com", Malformed)
        check("http://example.com#192.168.0.1", Malformed)
    }

    @Test
    fun `без схеми для своєї мережі http, для решти https`() {
        check("192.168.0.10:8080", Valid("http://192.168.0.10:8080"))
        check("aquastar.example.com", Valid("https://aquastar.example.com"))
    }

    @Test
    fun `сміття відхиляється`() {
        listOf("", "   ", "ftp://192.168.0.1", "http://", "http://192.168.0.1/api", "http://192.168.0.1:99999", "два слова")
            .forEach { check(it, Malformed) }
    }
}
