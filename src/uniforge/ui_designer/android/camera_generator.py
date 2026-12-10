"""P8.4: CameraX Lifecycle, Permission State Machine & Deterministic GS1 DataMatrix Generator."""

from __future__ import annotations

from typing import List, Tuple


class CameraGenerator:
    """Emits fail-closed permission FSM, CameraX preview/analyzer, and GS1 DataMatrix parser."""

    def emit_files(self, package_name: str, app_name: str = "This app") -> List[Tuple[str, str]]:
        java_base = f"app/src/main/java/{package_name.replace('.', '/')}"
        return [
            (f"{java_base}/camera/CameraPermissionState.kt", self._permission_fsm_kt(package_name)),
            (f"{java_base}/camera/Gs1DataMatrixParser.kt", self._gs1_parser_kt(package_name)),
            (f"{java_base}/camera/CameraScannerPane.kt", self._scanner_pane_kt(package_name, app_name=app_name)),
        ]

    def _permission_fsm_kt(self, package_name: str) -> str:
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

    def _gs1_parser_kt(self, package_name: str) -> str:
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

    def _scanner_pane_kt(self, package_name: str, app_name: str = "This app") -> str:
        return f"""package {package_name}.camera

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import android.util.Size
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.annotation.OptIn
import androidx.camera.core.CameraSelector
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.common.InputImage
import java.util.concurrent.Executors

@Composable
fun CameraScannerPane(
    onScanConfirmed: (Gs1ParseResult) -> Unit,
    onClose: () -> Unit,
    modifier: Modifier = Modifier,
) {{
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val activity = context as? Activity
    val hasHardware = remember {{
        context.packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)
    }}
    val fsm = remember {{ CameraPermissionStateMachine() }}
    var permStatus by remember {{
        mutableStateOf(
            fsm.onUserInitiatedScan(
                hasCameraHardware = hasHardware,
                isCurrentlyGranted = ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED,
                shouldShowRationale = activity?.let {{
                    ActivityCompat.shouldShowRequestPermissionRationale(it, Manifest.permission.CAMERA)
                }} ?: false,
            )
        )
    }}
    var scanError by remember {{ mutableStateOf<String?>(null) }}
    var lastDecoded by remember {{ mutableStateOf<Gs1ParseResult?>(null) }}

    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {{ granted ->
        val showRationale = activity?.let {{
            ActivityCompat.shouldShowRequestPermissionRationale(it, Manifest.permission.CAMERA)
        }} ?: false
        permStatus = fsm.onPermissionResult(granted, showRationale)
    }}

    DisposableEffect(lifecycleOwner) {{
        val observer = LifecycleEventObserver {{ _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {{
                val granted = ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
                permStatus = fsm.onForegroundRecheck(hasHardware, granted)
            }}
        }}
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose {{ lifecycleOwner.lifecycle.removeObserver(observer) }}
    }}

    Card(modifier = modifier.fillMaxWidth()) {{
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {{
            Text(text = "GS1 DataMatrix Scanner", style = MaterialTheme.typography.titleMedium)

            when (permStatus) {{
                CameraPermissionStatus.RATIONALE_REQUIRED,
                CameraPermissionStatus.NOT_REQUESTED -> {{
                    Text(
                        text = "{app_name} uses your rear camera only when you scan barcodes or GS1 DataMatrix labels. Frames stay local and are never uploaded.",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Button(
                        onClick = {{
                            permStatus = fsm.onContinueFromRationale()
                            launcher.launch(Manifest.permission.CAMERA)
                        }},
                        modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp),
                    ) {{
                        Text("Continue to Camera")
                    }}
                    OutlinedButton(
                        onClick = {{
                            permStatus = fsm.onCancelRationale()
                            onClose()
                        }},
                        modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp),
                    ) {{
                        Text("Cancel")
                    }}
                }}
                CameraPermissionStatus.DENIED_CAN_ASK_AGAIN,
                CameraPermissionStatus.REVOKED -> {{
                    Text(
                        text = "Camera permission is required for barcode scanning. You can continue using manual entry or grant camera access.",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Button(
                        onClick = {{
                            permStatus = fsm.onContinueFromRationale()
                            launcher.launch(Manifest.permission.CAMERA)
                        }},
                        modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp),
                    ) {{
                        Text("Grant Camera Access")
                    }}
                    OutlinedButton(onClick = onClose, modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)) {{
                        Text("Use Manual Entry")
                    }}
                }}
                CameraPermissionStatus.DENIED_PERMANENTLY -> {{
                    Text(
                        text = "Camera access was permanently denied. Enable Camera permission in Android Settings to scan barcodes.",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Button(
                        onClick = {{
                            val intent = Intent(
                                Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                Uri.fromParts("package", context.packageName, null),
                            )
                            context.startActivity(intent)
                        }},
                        modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp),
                    ) {{
                        Text("Open Settings")
                    }}
                    OutlinedButton(onClick = onClose, modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)) {{
                        Text("Use Manual Entry")
                    }}
                }}
                CameraPermissionStatus.UNAVAILABLE -> {{
                    Text(
                        text = "Rear camera hardware is unavailable on this device. Please use manual entry.",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    OutlinedButton(onClick = onClose, modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)) {{
                        Text("Close Scanner")
                    }}
                }}
                CameraPermissionStatus.REQUESTING -> {{
                    Text("Waiting for camera permission decision...", style = MaterialTheme.typography.bodyMedium)
                }}
                CameraPermissionStatus.GRANTED -> {{
                    CameraXPreviewAndAnalyzer(
                        onDecoded = {{ result ->
                            if (result.rawPayload != lastDecoded?.rawPayload) {{
                                lastDecoded = result
                                scanError = if (result.isValid) null else result.errorReason
                            }}
                        }},
                        onError = {{ err -> scanError = err }},
                    )
                    lastDecoded?.let {{ res ->
                        if (res.isValid) {{
                            Text(
                                text = "GTIN: ${{res.gtin14}} | Batch: ${{res.batchLot ?: "-"}} | Exp: ${{res.expiryYymmdd ?: "-"}}",
                                style = MaterialTheme.typography.bodyMedium,
                            )
                            Button(
                                onClick = {{ onScanConfirmed(res) }},
                                modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp),
                            ) {{
                                Text("Confirm Scan")
                            }}
                        }}
                    }}
                    scanError?.let {{ err ->
                        Text(text = "Scan warning: $err", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                    }}
                    OutlinedButton(onClick = onClose, modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)) {{
                        Text("Exit Scanner")
                    }}
                }}
            }}
        }}
    }}
}}

@OptIn(ExperimentalGetImage::class)
@Composable
private fun CameraXPreviewAndAnalyzer(
    onDecoded: (Gs1ParseResult) -> Unit,
    onError: (String) -> Unit,
) {{
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val previewView = remember {{ PreviewView(context) }}
    val analysisExecutor = remember {{ Executors.newSingleThreadExecutor() }}
    val scanner = remember {{
        val options = BarcodeScannerOptions.Builder()
            .setBarcodeFormats(Barcode.FORMAT_DATA_MATRIX)
            .build()
        BarcodeScanning.getClient(options)
    }}

    DisposableEffect(lifecycleOwner) {{
        val providerFuture = ProcessCameraProvider.getInstance(context)
        val mainExecutor = ContextCompat.getMainExecutor(context)
        var boundProvider: ProcessCameraProvider? = null

        providerFuture.addListener({{
            try {{
                val provider = providerFuture.get()
                boundProvider = provider
                val preview = Preview.Builder().build().also {{
                    it.surfaceProvider = previewView.surfaceProvider
                }}
                val analysis = ImageAnalysis.Builder()
                    .setTargetResolution(Size(1280, 720))
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .build()
                analysis.setAnalyzer(analysisExecutor) {{ imageProxy ->
                    val mediaImage = imageProxy.image
                    if (mediaImage == null) {{
                        imageProxy.close()
                        return@setAnalyzer
                    }}
                    val image = InputImage.fromMediaImage(mediaImage, imageProxy.imageInfo.rotationDegrees)
                    scanner.process(image)
                        .addOnSuccessListener {{ barcodes ->
                            val first = barcodes.firstOrNull()
                            val raw = first?.rawValue
                            if (raw != null) {{
                                onDecoded(Gs1DataMatrixParser.parse(raw, isDataMatrixSymbology = first.format == Barcode.FORMAT_DATA_MATRIX))
                            }}
                        }}
                        .addOnFailureListener {{ exc ->
                            onError(exc.message ?: "Barcode analysis failed")
                        }}
                        .addOnCompleteListener {{
                            imageProxy.close()
                        }}
                }}
                provider.unbindAll()
                provider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)
            }} catch (exc: Exception) {{
                onError(exc.message ?: "Camera initialization failed")
            }}
        }}, mainExecutor)

        onDispose {{
            boundProvider?.unbindAll()
            scanner.close()
            analysisExecutor.shutdown()
        }}
    }}

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(240.dp)
            .border(1.dp, MaterialTheme.colorScheme.outline),
        contentAlignment = Alignment.Center,
    ) {{
        AndroidView(factory = {{ previewView }}, modifier = Modifier.fillMaxWidth().height(240.dp))
    }}
}}
"""
