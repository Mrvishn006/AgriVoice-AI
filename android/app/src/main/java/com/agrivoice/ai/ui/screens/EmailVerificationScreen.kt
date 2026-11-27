package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.MarkEmailUnread
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.theme.HarvestAmber
import com.agrivoice.ai.ui.viewmodel.EmailUiState

@Composable
fun EmailVerificationScreen(
    initialEmail: String,
    uiState: EmailUiState,
    onLoadStatus: () -> Unit,
    onRequestOtp: (String) -> Unit,
    onResendOtp: (String) -> Unit,
    onVerifyOtp: (email: String, otp: String) -> Unit,
    onClearMessages: () -> Unit,
    onBack: () -> Unit
) {
    var emailInput by remember(initialEmail, uiState.email) {
        mutableStateOf(uiState.email.ifBlank { initialEmail })
    }
    var otpInput by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        onClearMessages()
        onLoadStatus()
    }

    Scaffold(
        topBar = { AgriTopBar(title = "Email Verification", onBack = onBack) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            AgriSectionCard(containerColor = if (uiState.emailVerified) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Icon(
                        imageVector = if (uiState.emailVerified) Icons.Default.CheckCircle else Icons.Default.MarkEmailUnread,
                        contentDescription = null,
                        tint = if (uiState.emailVerified) AgriGreenPrimary else HarvestAmber
                    )
                    Column {
                        Text(
                            text = if (uiState.emailVerified) "Email Verified" else "Email Not Verified",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = uiState.email.ifBlank { "Link and verify your email for OTP login & PIN recovery." },
                            style = MaterialTheme.typography.bodyMedium
                        )
                    }
                }
            }

            uiState.successMessage?.let { StatusBanner(text = it) }
            uiState.errorMessage?.let { StatusBanner(text = it, isError = true) }

            AgriSectionCard {
                Text("1. Enter Email Address", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = emailInput,
                    onValueChange = { emailInput = it },
                    label = { Text("Email Address") },
                    leadingIcon = { Icon(Icons.Default.Email, contentDescription = null) },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = { onRequestOtp(emailInput) },
                    enabled = !uiState.isRequestingOtp && uiState.resendCooldownSeconds == 0,
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth().height(48.dp)
                ) {
                    if (uiState.isRequestingOtp) {
                        CircularProgressIndicator(strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Sending OTP...")
                    } else if (uiState.resendCooldownSeconds > 0) {
                        Text("Wait ${uiState.resendCooldownSeconds}s to Request Again")
                    } else {
                        Text("Send 6-Digit Verification OTP")
                    }
                }
            }

            AgriSectionCard {
                Text("2. Verify 6-Digit Code", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    "Codes expire in 5 minutes. Never share your OTP with anyone.",
                    style = MaterialTheme.typography.bodySmall
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = otpInput,
                    onValueChange = { raw ->
                        val digits = raw.filter { it.isDigit() }.take(6)
                        otpInput = digits
                    },
                    label = { Text("6-Digit OTP") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = { onVerifyOtp(emailInput, otpInput) },
                    enabled = otpInput.length == 6 && !uiState.isLoading,
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth().height(48.dp)
                ) {
                    if (uiState.isLoading) {
                        CircularProgressIndicator(strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Verifying...")
                    } else {
                        Text("Verify OTP")
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(
                    onClick = { onResendOtp(emailInput) },
                    enabled = !uiState.isRequestingOtp && uiState.resendCooldownSeconds == 0,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        if (uiState.resendCooldownSeconds > 0) "Resend OTP in ${uiState.resendCooldownSeconds}s"
                        else "Resend OTP"
                    )
                }
            }
        }
    }
}
