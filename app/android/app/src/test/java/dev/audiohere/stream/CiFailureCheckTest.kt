package dev.audiohere.stream

import org.junit.Assert.fail
import org.junit.Test

class CiFailureCheckTest {
  @Test fun failsOnPurpose() = fail("Fails on purpose to check that CI reports it")
}
