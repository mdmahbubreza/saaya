package com.saaya.companion

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import org.json.JSONObject

/** Local, minimal capability snapshot. Never turns radios on, scans, or reads coordinates. */
object CapabilityReport {
    fun create(context: Context): JSONObject {
        val manager = context.packageManager
        val sdk = Build.VERSION.SDK_INT

        fun feature(name: String): Boolean = manager.hasSystemFeature(name)
        fun permission(name: String, applicable: Boolean = true): String =
            if (!applicable) "not_applicable"
            else if (context.checkSelfPermission(name) == PackageManager.PERMISSION_GRANTED) "granted"
            else "not_granted"

        return JSONObject()
            .put("schema_version", 1)
            .put("mode", "android_capabilities")
            .put("android_api", sdk)
            .put("sensor_data_collected", false)
            .put("features", JSONObject()
                .put("wifi", feature(PackageManager.FEATURE_WIFI))
                .put("bluetooth", feature(PackageManager.FEATURE_BLUETOOTH))
                .put("ble", feature(PackageManager.FEATURE_BLUETOOTH_LE))
                .put("gps", feature(PackageManager.FEATURE_LOCATION_GPS)))
            .put("permissions", JSONObject()
                .put("wifi_state", permission("android.permission.ACCESS_WIFI_STATE"))
                .put("bluetooth_scan", permission("android.permission.BLUETOOTH_SCAN", sdk >= 31))
                .put("fine_location", permission("android.permission.ACCESS_FINE_LOCATION"))
                .put("notifications", permission("android.permission.POST_NOTIFICATIONS", sdk >= 33)))
    }
}
