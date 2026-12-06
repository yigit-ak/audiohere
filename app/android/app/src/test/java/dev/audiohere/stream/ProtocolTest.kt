package dev.audiohere.stream

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class ProtocolTest {
  @Test
  fun macVector() {
    assertEquals(
        "dfd09e76cf227d033f7fddc1ea02e3aefb99c2809c31f82640eb859d93ee24e5",
        Protocol.computeMac("AAAAAAAAAAAAAAAAAAAAAAAAAA", "00".repeat(16)))
  }

  @Test
  fun macNormalizesToken() {
    assertEquals(
        Protocol.computeMac("AAAAAAAAAAAAAAAAAAAAAAAAAA", "00".repeat(16)),
        Protocol.computeMac(" aaaaaaaaaaaaaaaaaaaaaaaaaa\n", "00".repeat(16)))
  }

  @Test
  fun audioHeader() {
    val payload = ByteArray(960) { 7 }
    val p = Protocol.packAudio(0x01020304, 0x0A0B0C0D, payload, false)
    assertEquals(972, p.size)
    assertArrayEquals(
        byteArrayOf(0x50, 0x4D, 1, 0, 1, 2, 3, 4, 0x0A, 0x0B, 0x0C, 0x0D), p.copyOf(12))
    assertEquals(7, p[12].toInt())
  }

  @Test
  fun mutedPacketHasNoPayload() {
    val p = Protocol.packAudio(1, 2, ByteArray(960), true)
    assertEquals(12, p.size)
    assertEquals(1, p[3].toInt())
  }
}
