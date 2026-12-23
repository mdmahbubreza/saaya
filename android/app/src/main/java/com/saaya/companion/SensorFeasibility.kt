package com.saaya.companion

import android.bluetooth.BluetoothManager
import android.bluetooth.le.BluetoothLeScanner
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.content.Context
import android.net.wifi.WifiManager
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import org.json.JSONObject

/**
 * One explicitly initiated foreground test. Only aggregate counts leave this class.
 * No address, name, advertisement contents, signal fingerprint or location is retained.
 */
class SensorFeasibility(private val context: Context, private val changed: () -> Unit) {
    companion object {
        private const val TEST_MS = 10_000L
        private const val FRESH_US = 60_000_000L
        private const val MAX_COUNT = 100_000
    }

    private val handler = Handler(Looper.getMainLooper())
    private var scanner: BluetoothLeScanner? = null
    private var callback: ScanCallback? = null
    private var timeout: Runnable? = null
    private var eventCount = 0
    private var wifi = wifiResult("not_run")
    private var ble = bleResult("not_run")
    val running: Boolean get() = callback != null

    private fun wifiResult(status: String, total: Int? = null, fresh: Int? = null) =
        JSONObject().put("status", status).put("cached_access_points", total ?: JSONObject.NULL)
            .put("fresh_access_points", fresh ?: JSONObject.NULL)

    private fun bleResult(status: String, count: Int? = null) =
        JSONObject().put("status", status).put("advertisement_events", count ?: JSONObject.NULL)
            .put("window_seconds", if (status == "completed") 10 else JSONObject.NULL)

    fun permissionResult(forWifi: Boolean, granted: Boolean) {
        if (running) return
        val status = if (granted) "not_run" else "permission_denied"
        if (forWifi) wifi = wifiResult(status) else ble = bleResult(status)
        changed()
    }

    fun readWifiCache() {
        if (running) return
        wifi = try {
            val manager = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
            if (manager == null || !manager.isWifiEnabled) {
                wifiResult("unavailable")
            } else {
                // No active Wi-Fi scan; Android may return cached, incomplete results.
                val results = manager.scanResults
                val nowUs = SystemClock.elapsedRealtimeNanos() / 1000
                val fresh = results.count { result ->
                    result.timestamp > 0 && nowUs - result.timestamp in 0L..FRESH_US
                }
                if (results.size > MAX_COUNT) wifiResult("error")
                else wifiResult("completed", results.size, fresh)
            }
        } catch (_: SecurityException) {
            wifiResult("permission_denied")
        } catch (_: RuntimeException) {
            wifiResult("error")
        }
        changed()
    }

    fun startBle() {
        if (running) return
        eventCount = 0
        val candidate = try {
            (context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)
                ?.adapter?.bluetoothLeScanner
        } catch (_: SecurityException) {
            ble = bleResult("permission_denied")
            changed()
            return
        } catch (_: RuntimeException) {
            ble = bleResult("error")
            changed()
            return
        }
        if (candidate == null) {
            ble = bleResult("unavailable")
            changed()
            return
        }
        val active = object : ScanCallback() {
            override fun onScanResult(callbackType: Int, result: ScanResult) {
                // Count callbacks only; do not inspect result fields.
                val origin = this
                handler.post { addEvents(origin, 1) }
            }

            override fun onBatchScanResults(results: MutableList<ScanResult>) {
                val origin = this
                val amount = results.size
                handler.post { addEvents(origin, amount) }
            }

            override fun onScanFailed(errorCode: Int) {
                val origin = this
                handler.post { if (callback === origin) finish("error") }
            }
        }
        scanner = candidate
        callback = active
        ble = bleResult("running")
        val timer = Runnable { if (callback === active) finish("completed") }
        timeout = timer
        try {
            candidate.startScan(active)
            handler.postDelayed(timer, TEST_MS)
            changed()
        } catch (_: SecurityException) {
            finish("permission_denied")
        } catch (_: RuntimeException) {
            finish("error")
        }
    }

    private fun addEvents(origin: ScanCallback, count: Int) {
        if (callback !== origin || count < 0) return
        if (count > MAX_COUNT - eventCount) {
            finish("error")
            return
        }
        eventCount += count
    }

    fun cancel() {
        if (running) finish("canceled")
    }

    private fun finish(status: String) {
        val active = callback ?: return
        val oldScanner = scanner
        callback = null
        scanner = null
        timeout?.let { handler.removeCallbacks(it) }
        timeout = null
        var finalStatus = status
        try {
            oldScanner?.stopScan(active)
        } catch (_: SecurityException) {
            finalStatus = "permission_denied"
        } catch (_: RuntimeException) {
            finalStatus = "error"
        }
        ble = bleResult(finalStatus, if (finalStatus == "completed") eventCount else null)
        eventCount = 0
        changed()
    }

    fun report(): JSONObject = JSONObject()
        .put("schema_version", 1)
        .put("mode", "aggregate_sensor_feasibility")
        .put("identifiers_retained", false)
        .put("wifi", wifi)
        .put("ble", ble)
}
