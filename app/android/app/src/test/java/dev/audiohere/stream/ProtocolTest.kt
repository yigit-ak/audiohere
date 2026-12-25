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

  @Test
  fun probeIsAHeaderWithTheProbeFlag() {
    val buf = ByteArray(Protocol.HEADER_BYTES)
    assertEquals(12, Protocol.packProbe(buf, 0x01020304))
    assertArrayEquals(byteArrayOf(0x50, 0x4D, 1, 2, 1, 2, 3, 4, 0, 0, 0, 0), buf)
  }

  @Test
  fun parsesAudioAndMutedPackets() {
    val audio = Protocol.packAudio(9, 3, ByteArray(960), false)
    val muted = Protocol.packAudio(9, 4, null, true)
    assertEquals(960, Protocol.parseAudio(audio, audio.size, 9))
    assertEquals(3, Protocol.seqOf(audio))
    assertEquals(0, Protocol.parseAudio(muted, muted.size, 9))
  }

  @Test
  fun rejectsInvalidPackets() {
    val p = Protocol.packAudio(9, 3, ByteArray(960), false)
    assertEquals(-1, Protocol.parseAudio(p, p.size, 10))
    assertEquals(-1, Protocol.parseAudio(p, p.size - 1, 9))
    assertEquals(-1, Protocol.parseAudio(p, 11, 9))
    assertEquals(-1, Protocol.parseAudio(p.copyOf().also { it[0] = 0 }, p.size, 9))
    assertEquals(-1, Protocol.parseAudio(p.copyOf().also { it[2] = 2 }, p.size, 9))
    val probe = ByteArray(12).also { Protocol.packProbe(it, 9) }
    assertEquals(-1, Protocol.parseAudio(probe, probe.size, 9))
  }

  @Test
  fun helloCarriesTheMode() {
    val hello = org.json.JSONObject(Protocol.hello("Quince Tablet", "ab", Protocol.MODE_SPEAKER))
    assertEquals("speaker", hello.getString("mode"))
  }
}
