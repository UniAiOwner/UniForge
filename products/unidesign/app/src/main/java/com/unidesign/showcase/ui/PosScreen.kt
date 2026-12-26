package com.unidesign.showcase.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.ui.components.UniActionButton
import com.unidesign.showcase.ui.components.UniDataRow
import com.unidesign.showcase.ui.components.UniPanel
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.components.UniSuggestedContentNotice

private data class PosSampleProduct(val id: String, val name: String, val sku: String, val priceRupees: Int)

private val posSampleProducts = listOf(
    PosSampleProduct("cable", "USB-C Cable 1m", "ACC-1042", 199),
    PosSampleProduct("charger", "20W Fast Charger", "ACC-2088", 599),
    PosSampleProduct("glass", "Tempered Glass", "ACC-3011", 149),
    PosSampleProduct("neckband", "Bluetooth Neckband", "AUD-1104", 899)
)

/**
 * Non-transactional POS reference slice. Cart state and calculations are local illustrative
 * fixtures; no stock reservation, invoice creation, payment or sale commit is possible here.
 */
@Composable
fun PosScreen() {
    var quantities by rememberSaveable { mutableStateOf(emptyMap<String, Int>()) }
    var billPreview by rememberSaveable { mutableStateOf(false) }
    val cartItems = posSampleProducts.filter { (quantities[it.id] ?: 0) > 0 }
    val subtotal = cartItems.sumOf { it.priceRupees * (quantities[it.id] ?: 0) }
    val illustrativeTax = (subtotal * 18 + 50) / 100
    val total = subtotal + illustrativeTax

    Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Point of sale", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
            Text("A local interaction prototype for cart review and bill preview.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            UniStatusBadge("Demo only · no sale or payment connection")
        }

        UniPanel("Sample catalogue", supportingText = "Add illustrative products to the local cart.") {
            posSampleProducts.forEach { product ->
                val quantity = quantities[product.id] ?: 0
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    UniDataRow(
                        title = product.name,
                        supportingText = "${product.sku} · ₹${product.priceRupees} each",
                        value = if (quantity == 0) "Not added" else "$quantity in cart",
                        status = "Sample",
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            onClick = {
                                quantities = quantities.toMutableMap().apply {
                                    val next = (get(product.id) ?: 0) - 1
                                    if (next <= 0) remove(product.id) else put(product.id, next)
                                }
                                billPreview = false
                            },
                            enabled = quantity > 0,
                            modifier = Modifier.weight(1f)
                        ) { Text("− Remove") }
                        UniActionButton(
                            label = "+ Add item",
                            onClick = {
                                quantities = quantities.toMutableMap().apply { put(product.id, quantity + 1) }
                                billPreview = false
                            },
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }
        }

        UniPanel("Cart", supportingText = "Quantities and totals are calculated from local sample fixtures.") {
            if (cartItems.isEmpty()) {
                Text("Cart is empty. Add a sample product to begin.",
                    style = MaterialTheme.typography.bodyMedium)
            } else {
                cartItems.forEach { product ->
                    val quantity = quantities[product.id] ?: 0
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("${product.name} × $quantity", modifier = Modifier.weight(1f))
                        Text("₹${product.priceRupees * quantity}", fontWeight = FontWeight.SemiBold)
                    }
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Subtotal"); Text("₹$subtotal")
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Illustrative tax (18%)"); Text("₹$illustrativeTax")
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Estimated total", fontWeight = FontWeight.Bold)
                Text("₹$total", fontWeight = FontWeight.Bold)
            }
            UniActionButton(
                label = if (billPreview) "Bill preview refreshed" else "Preview bill",
                onClick = { billPreview = true },
                enabled = cartItems.isNotEmpty(),
                modifier = Modifier.fillMaxWidth()
            )
            if (billPreview) {
                UniPanel("Bill preview", supportingText = "Illustrative preview only · not a tax invoice") {
                    Text("Items: ${cartItems.sumOf { quantities[it.id] ?: 0 }}")
                    Text("Estimated payable: ₹$total", fontWeight = FontWeight.Bold)
                    UniSuggestedContentNotice("Local sample calculation")
                    Text("No invoice, payment, stock reservation or sale has been created.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }

        UniActionButton(
            label = "Clear demo cart",
            onClick = { quantities = emptyMap(); billPreview = false },
            enabled = cartItems.isNotEmpty(),
            modifier = Modifier.fillMaxWidth()
        )
        Text("P2 boundary: payment and sale commit are intentionally unavailable.",
            style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
