package dev.uniforge.uniui.runtime

expect fun sha256(data: ByteArray): ByteArray

expect fun secureRandomBytes(size: Int): ByteArray
