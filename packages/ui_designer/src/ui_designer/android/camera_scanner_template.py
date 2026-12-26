"""Kotlin Compose template for CameraX scanner pane."""

from __future__ import annotations


def render_scanner_pane_kt(package_name: str, app_name: str = "This app") -> str:
    """Render the CameraScannerPane Compose UI and CameraX analyzer Kotlin source."""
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


__all__ = ["render_scanner_pane_kt"]
