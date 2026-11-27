package com.agrivoice.ai.location

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Address
import android.location.Geocoder
import android.location.Location
import android.location.LocationManager
import android.os.Build
import android.util.Log
import androidx.core.content.ContextCompat
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.util.Locale
import kotlin.coroutines.resume

enum class LocationPermissionLevel {
    PRECISE,
    APPROXIMATE,
    DENIED
}

sealed class DeviceLocationResult {
    data class Success(
        val latitude: Double,
        val longitude: Double,
        val displayName: String,
        val permissionLevel: LocationPermissionLevel,
        val reverseGeocoded: Boolean
    ) : DeviceLocationResult()

    data class Failure(
        val reason: String,
        val permissionDenied: Boolean = false,
        val gpsDisabled: Boolean = false
    ) : DeviceLocationResult()
}

interface LocationGateway {
    fun getPermissionLevel(): LocationPermissionLevel
    fun isLocationServiceEnabled(): Boolean
    suspend fun fetchCurrentLocation(): DeviceLocationResult
}

class DeviceLocationManager(private val context: Context) : LocationGateway {

    companion object {
        private const val TAG = "DeviceLocationManager"

        fun isValidCoordinate(lat: Double, lon: Double): Boolean {
            if (lat.isNaN() || lon.isNaN()) return false
            if (lat < -90.0 || lat > 90.0 || lon < -180.0 || lon > 180.0) return false
            if (lat == 0.0 && lon == 0.0) return false
            return true
        }
    }

    private val fusedClient = LocationServices.getFusedLocationProviderClient(context)

    override fun getPermissionLevel(): LocationPermissionLevel {
        val fine = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        if (fine) return LocationPermissionLevel.PRECISE

        val coarse = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        if (coarse) return LocationPermissionLevel.APPROXIMATE

        return LocationPermissionLevel.DENIED
    }

    override fun isLocationServiceEnabled(): Boolean {
        val lm = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return false
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            lm.isLocationEnabled
        } else {
            @Suppress("DEPRECATION")
            lm.isProviderEnabled(LocationManager.GPS_PROVIDER) ||
                lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)
        }
    }

    @SuppressLint("MissingPermission")
    override suspend fun fetchCurrentLocation(): DeviceLocationResult {
        val perm = getPermissionLevel()
        if (perm == LocationPermissionLevel.DENIED) {
            return DeviceLocationResult.Failure(
                reason = "Location permission is denied. Allow location access or search your village/district manually.",
                permissionDenied = true
            )
        }
        if (!isLocationServiceEnabled()) {
            return DeviceLocationResult.Failure(
                reason = "Device GPS / Location service is turned off. Enable Location in phone settings or search your village/district manually.",
                gpsDisabled = true
            )
        }

        val priority = if (perm == LocationPermissionLevel.PRECISE) {
            Priority.PRIORITY_HIGH_ACCURACY
        } else {
            Priority.PRIORITY_BALANCED_POWER_ACCURACY
        }

        val location: Location? = try {
            val active = withTimeoutOrNull(10_000L) {
                requestFusedCurrentLocation(priority)
            }
            active ?: getLastKnownFallback()
        } catch (ce: CancellationException) {
            throw ce
        } catch (e: Exception) {
            Log.w(TAG, "Fused location fetch failed, trying LocationManager fallback", e)
            getLastKnownFallback()
        }

        if (location == null || !isValidCoordinate(location.latitude, location.longitude)) {
            return DeviceLocationResult.Failure(
                reason = "Unable to obtain a valid GPS fix right now. Try moving outdoors or search your village/district manually."
            )
        }

        val geocodedName = reverseGeocodeName(location.latitude, location.longitude)
        val displayName = geocodedName ?: String.format(
            Locale.US,
            "Lat %.3f, Lon %.3f",
            location.latitude,
            location.longitude
        )

        return DeviceLocationResult.Success(
            latitude = location.latitude,
            longitude = location.longitude,
            displayName = displayName,
            permissionLevel = perm,
            reverseGeocoded = geocodedName != null
        )
    }

    @SuppressLint("MissingPermission")
    private suspend fun requestFusedCurrentLocation(priority: Int): Location? =
        suspendCancellableCoroutine { cont ->
            val cts = CancellationTokenSource()
            cont.invokeOnCancellation { cts.cancel() }
            fusedClient.getCurrentLocation(priority, cts.token)
                .addOnSuccessListener { loc ->
                    if (cont.isActive) cont.resume(loc)
                }
                .addOnFailureListener { exc ->
                    Log.w(TAG, "getCurrentLocation failed", exc)
                    if (cont.isActive) cont.resume(null)
                }
        }

    @SuppressLint("MissingPermission")
    private fun getLastKnownFallback(): Location? {
        val lm = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return null
        val providers = listOf(
            LocationManager.GPS_PROVIDER,
            LocationManager.NETWORK_PROVIDER,
            LocationManager.PASSIVE_PROVIDER
        )
        var best: Location? = null
        for (p in providers) {
            try {
                val candidate = lm.getLastKnownLocation(p)
                if (candidate != null && (best == null || candidate.time > best.time)) {
                    best = candidate
                }
            } catch (e: Exception) {
                Log.w(TAG, "getLastKnownLocation($p) failed", e)
            }
        }
        return best
    }

    private suspend fun reverseGeocodeName(lat: Double, lon: Double): String? =
        withContext(Dispatchers.IO) {
            if (!Geocoder.isPresent()) {
                Log.w(TAG, "Android Geocoder is not present on this device")
                return@withContext null
            }
            val geocoder = Geocoder(context, Locale.getDefault())
            try {
                val addresses: List<Address> = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    withTimeoutOrNull(4000L) {
                        suspendCancellableCoroutine { cont ->
                            geocoder.getFromLocation(lat, lon, 1) { list ->
                                if (cont.isActive) cont.resume(list)
                            }
                        }
                    } ?: emptyList()
                } else {
                    @Suppress("DEPRECATION")
                    geocoder.getFromLocation(lat, lon, 1) ?: emptyList()
                }
                val first = addresses.firstOrNull() ?: return@withContext null
                val locality = first.locality ?: first.subAdminArea ?: first.adminArea
                val state = first.adminArea
                listOfNotNull(locality, state)
                    .distinct()
                    .joinToString(", ")
                    .takeIf { it.isNotBlank() }
            } catch (ce: CancellationException) {
                throw ce
            } catch (e: Exception) {
                Log.w(TAG, "Reverse geocoding failed for ($lat, $lon)", e)
                null
            }
        }
}
