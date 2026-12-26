"""Kotlin templates for CameraX permission FSM and GS1 DataMatrix parser."""

from __future__ import annotations


def render_permission_fsm_kt(package_name: str) -> str:
    """Render the fail-closed CameraPermissionStateMachine Kotlin source."""
    return f"""package {package_name}.camera

enum class CameraPermissionStatus {{
    NOT_REQUESTED,
    RATIONALE_REQUIRED,
    REQUESTING,
    GRANTED,
    DENIED_CAN_ASK_AGAIN,
    DENIED_PERMANENTLY,
    REVOKED,
    UNAVAILABLE,
}}

class CameraPermissionStateMachine(
    initialStatus: CameraPermissionStatus = CameraPermissionStatus.NOT_REQUESTED,
) {{
    var status: CameraPermissionStatus = initialStatus
        private set
    var hasRequestedOnce: Boolean = false
        private set

    val canOpenCamera: Boolean
        get() = status == CameraPermissionStatus.GRANTED

    fun onUserInitiatedScan(
        hasCameraHardware: Boolean,
        isCurrentlyGranted: Boolean,
        shouldShowRationale: Boolean,
    ): CameraPermissionStatus {{
        if (!hasCameraHardware) {{
            status = CameraPermissionStatus.UNAVAILABLE
            return status
        }}
        if (isCurrentlyGranted) {{
            status = CameraPermissionStatus.GRANTED
            return status
        }}
        status = if (!hasRequestedOnce || shouldShowRationale) {{
            CameraPermissionStatus.RATIONALE_REQUIRED
        }} else {{
            CameraPermissionStatus.DENIED_PERMANENTLY
        }}
        return status
    }}

    fun onContinueFromRationale(): CameraPermissionStatus {{
        hasRequestedOnce = true
        status = CameraPermissionStatus.REQUESTING
        return status
    }}

    fun onCancelRationale(): CameraPermissionStatus {{
        status = if (hasRequestedOnce) CameraPermissionStatus.DENIED_CAN_ASK_AGAIN else CameraPermissionStatus.NOT_REQUESTED
        return status
    }}

    fun onPermissionResult(granted: Boolean, shouldShowRationale: Boolean): CameraPermissionStatus {{
        hasRequestedOnce = true
        status = when {{
            granted -> CameraPermissionStatus.GRANTED
            shouldShowRationale -> CameraPermissionStatus.DENIED_CAN_ASK_AGAIN
            else -> CameraPermissionStatus.DENIED_PERMANENTLY
        }}
        return status
    }}

    fun onForegroundRecheck(hasCameraHardware: Boolean, isCurrentlyGranted: Boolean): CameraPermissionStatus {{
        if (!hasCameraHardware) {{
            status = CameraPermissionStatus.UNAVAILABLE
            return status
        }}
        if (isCurrentlyGranted) {{
            status = CameraPermissionStatus.GRANTED
            return status
        }}
        if (status == CameraPermissionStatus.GRANTED) {{
            status = CameraPermissionStatus.REVOKED
        }}
        return status
    }}
}}
"""


def render_gs1_parser_kt(package_name: str) -> str:
    """Render the deterministic Gs1DataMatrixParser Kotlin source."""
    return f"""package {package_name}.camera

data class Gs1ParseResult(
    val rawPayload: String,
    val isValid: Boolean,
    val gtin14: String? = null,
    val expiryYymmdd: String? = null,
    val batchLot: String? = null,
    val serialNumber: String? = null,
    val errorCode: String? = null,
    val errorReason: String? = null,
)

object Gs1DataMatrixParser {{
    private const val GS_CHAR = '\\u001D'
    private const val MAX_PAYLOAD_LENGTH = 512

    private fun fail(raw: String, code: String, reason: String): Gs1ParseResult =
        Gs1ParseResult(rawPayload = raw, isValid = false, errorCode = code, errorReason = reason)

    fun parse(rawInput: String, isDataMatrixSymbology: Boolean = true): Gs1ParseResult {{
        if (!isDataMatrixSymbology) {{
            return fail(rawInput, "UNSUPPORTED_SYMBOLOGY", "Unsupported symbology; GS1 DataMatrix required")
        }}
        if (rawInput.isBlank()) {{
            return fail(rawInput, "EMPTY_PAYLOAD", "Empty barcode payload")
        }}
        if (rawInput.length > MAX_PAYLOAD_LENGTH) {{
            return fail(rawInput.take(64), "PAYLOAD_TOO_LARGE", "Payload exceeds safety bound")
        }}

        var body = rawInput.trim()
        if (body.startsWith("]C1")) {{
            return fail(rawInput, "UNSUPPORTED_GS1_128_IDENTIFIER", "GS1-128 (]C1) is not supported by DataMatrix-only scanner")
        }}
        if (body.startsWith("]d2")) {{
            body = body.substring(3)
        }} else if (body.startsWith("]") && body.length >= 3) {{
            val prefix = body.substring(0, 3)
            return fail(rawInput, "UNSUPPORTED_AIM_IDENTIFIER", "Unsupported AIM symbology identifier '$prefix'")
        }}
        if (body.startsWith(GS_CHAR)) {{
            body = body.substring(1)
        }}
        if (body.isEmpty()) {{
            return fail(rawInput, "NO_ELEMENT_STRINGS", "No GS1 element strings after prefix")
        }}

        var idx = 0
        var gtin: String? = null
        var expiry: String? = null
        var batch: String? = null
        var serial: String? = null

        while (idx < body.length) {{
            if (body[idx] == GS_CHAR) {{
                idx++
                continue
            }}
            if (idx + 2 > body.length) {{
                return fail(rawInput, "TRUNCATED_AI", "Truncated Application Identifier")
            }}
            val ai = body.substring(idx, idx + 2)
            idx += 2
            when (ai) {{
                "01" -> {{
                    if (gtin != null) return fail(rawInput, "DUPLICATE_AI", "Duplicate AI 01")
                    if (idx + 14 > body.length) return fail(rawInput, "INCOMPLETE_GTIN_14", "Incomplete GTIN-14")
                    val valStr = body.substring(idx, idx + 14)
                    if (!valStr.all {{ it.isDigit() }} || !isValidGtin14CheckDigit(valStr)) {{
                        return fail(rawInput, "INVALID_GTIN_CHECK_DIGIT", "Invalid GTIN-14 digits or check digit")
                    }}
                    gtin = valStr
                    idx += 14
                }}
                "17" -> {{
                    if (expiry != null) return fail(rawInput, "DUPLICATE_AI", "Duplicate AI 17")
                    if (idx + 6 > body.length) return fail(rawInput, "INCOMPLETE_EXPIRY_DATE", "Incomplete AI 17 expiry")
                    val valStr = body.substring(idx, idx + 6)
                    val dateErr = validateHealthcareExpiryYymmdd(valStr)
                    if (dateErr != null) {{
                        return fail(rawInput, dateErr.first, dateErr.second)
                    }}
                    expiry = valStr
                    idx += 6
                }}
                "10" -> {{
                    if (batch != null) return fail(rawInput, "DUPLICATE_AI", "Duplicate AI 10")
                    val end = body.indexOf(GS_CHAR, idx).let {{ if (it == -1) body.length else it }}
                    val valStr = body.substring(idx, end)
                    if (valStr.isEmpty() || valStr.length > 20) {{
                        return fail(rawInput, "INVALID_BATCH_LENGTH", "Invalid AI 10 batch length")
                    }}
                    batch = valStr
                    idx = if (end < body.length) end + 1 else end
                }}
                "21" -> {{
                    if (serial != null) return fail(rawInput, "DUPLICATE_AI", "Duplicate AI 21")
                    val end = body.indexOf(GS_CHAR, idx).let {{ if (it == -1) body.length else it }}
                    val valStr = body.substring(idx, end)
                    if (valStr.isEmpty() || valStr.length > 20) {{
                        return fail(rawInput, "INVALID_SERIAL_LENGTH", "Invalid AI 21 serial length")
                    }}
                    serial = valStr
                    idx = if (end < body.length) end + 1 else end
                }}
                else -> return fail(rawInput, "UNKNOWN_AI", "Unsupported GS1 AI '$ai'")
            }}
        }}

        if (gtin == null) {{
            return fail(rawInput, "MISSING_GTIN", "Missing required AI 01 (GTIN-14)")
        }}
        return Gs1ParseResult(
            rawPayload = rawInput,
            isValid = true,
            gtin14 = gtin,
            expiryYymmdd = expiry,
            batchLot = batch,
            serialNumber = serial,
        )
    }}

    fun isValidGtin14CheckDigit(gtin: String): Boolean {{
        if (gtin.length != 14 || !gtin.all {{ it.isDigit() }}) return false
        var sum = 0
        for (i in 0 until 13) {{
            val d = gtin[i] - '0'
            sum += if (i % 2 == 0) d * 3 else d
        }}
        val check = (10 - (sum % 10)) % 10
        return check == (gtin[13] - '0')
    }}

    /**
     * Regulated Healthcare AI 17 YYMMDD policy (2-digit year mapped to 2000..2099):
     * - Day 00 is strictly prohibited for regulated healthcare products (GS1 Healthcare Jan 2025).
     * - Validates exact Gregorian calendar month/day including leap years.
     */
    fun validateHealthcareExpiryYymmdd(yymmdd: String): Pair<String, String>? {{
        if (yymmdd.length != 6 || !yymmdd.all {{ it.isDigit() }}) {{
            return "INVALID_EXPIRY_DATE" to "AI 17 expiry must be 6 numeric digits (YYMMDD)"
        }}
        val year = 2000 + yymmdd.substring(0, 2).toInt()
        val mm = yymmdd.substring(2, 4).toInt()
        val dd = yymmdd.substring(4, 6).toInt()
        if (mm !in 1..12) {{
            return "INVALID_EXPIRY_DATE" to "Invalid AI 17 month '$mm'"
        }}
        if (dd == 0) {{
            return "HEALTHCARE_DAY_00_PROHIBITED" to "AI 17 day '00' is prohibited for regulated healthcare products"
        }}
        val isLeap = (year % 4 == 0 && year % 100 != 0) || (year % 400 == 0)
        val maxDay = when (mm) {{
            2 -> if (isLeap) 29 else 28
            4, 6, 9, 11 -> 30
            else -> 31
        }}
        if (dd !in 1..maxDay) {{
            return "INVALID_EXPIRY_DATE" to "Invalid calendar day '$dd' for $year-$mm"
        }}
        return null
    }}
}}
"""


__all__ = ["render_gs1_parser_kt", "render_permission_fsm_kt"]
