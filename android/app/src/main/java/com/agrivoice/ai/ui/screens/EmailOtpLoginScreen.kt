package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material.icons.filled.Email
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.viewmodel.EmailUiState

@Composable
fun EmailOtpLoginScreen(
    initialEmail: String,
    uiState: EmailUiState,
    onRequestLoginOtp: (String) -> Unit,
    onVerifyLoginOtp: (email: String, otp: String) -> Unit,
    onLoginSuccess: () -> Unit,
    onResetFlags: () -> Unit,
    onBack: () -> Unit
) {
    var emailInput by remember(initialEmail) { mutableStateOf(initialEmail) }
    var otpInput by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        onResetFlags()
    }

    LaunchedEffect(uiState.loginOtpVerified) {
        if (uiState.loginOtpVerified) {
            onLoginSuccess()
        }
    }

    Scaffold(
        topBar = { AgriTopBar(title = "Sign In with Email OTP", onBack = onBack) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Text(
                "Optional passwordless sign-in for accounts with a verified email address.",
                style = MaterialTheme.typography.bodyMedium
            )

            uiState.successMessage?.let { StatusBanner(text = it) }
            uiState.errorMessage?.let { StatusBanner(text = it, isError = true) }

            AgriSectionCard {
                Text("Step 1: Request Login Code", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = emailInput,
                    onValueChange = { emailInput = it },
                    label = { Text("Verified Email Address") },
                    leadingIcon = { Icon(Icons.Default.Email, contentDescription = null) },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = { onRequestLoginOtp(emailInput) },
                    enabled = !uiState.isRequestingOtp && uiState.resendCooldownSeconds == 0,
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth().height(48.dp)
                ) {
                    if (uiState.isRequestingOtp) {
                        CircularProgressIndicator(strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Sending Login OTP...")
                    } else if (uiState.resendCooldownSeconds > 0) {
                        Text("Resend Available in ${uiState.resendCooldownSeconds}s")
                    } else {
                        Text("Send Login OTP")
                    }
                }
            }

            AgriSectionCard {
                Text("Step 2: Enter 6-Digit Login OTP", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = otpInput,
                    onValueChange = { raw -> otpInput = raw.filter { it.isDigit() }.take(6) },
                    label = { Text("6-Digit OTP") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = { onVerifyLoginOtp(emailInput, otpInput) },
                    enabled = otpInput.length == 6 && !uiState.isLoading,
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth().height(48.dp)
                ) {
                    if (uiState.isLoading) {
                        CircularProgressIndicator(strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Signing In...")
                    } else {
                        Text("Verify & Sign In")
                    }
                }
            }
        }
    }
}
