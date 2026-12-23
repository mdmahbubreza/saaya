package com.saaya.companion

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.os.Build
import android.content.pm.PackageManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.IOException

/** Temporary setup screen; the primary application interface remains Termux. */
class MainActivity : Activity() {
    companion object {
        private const val EXPORT_REQUEST = 701
        private const val WIFI_REQUEST = 702
        private const val BLE_REQUEST = 703
    }

    private lateinit var preview: TextView
    private var pendingReport: String? = null
    private lateinit var feasibility: SensorFeasibility
    private lateinit var sensorPreview: TextView
    private lateinit var wifiButton: Button
    private lateinit var bleButton: Button
    private lateinit var exportTestButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pendingReport = savedInstanceState?.getString("pending_report")
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val padding = (20 * resources.displayMetrics.density).toInt()
            setPadding(padding, padding, padding, padding)
        }
        layout.addView(TextView(this).apply {
            text = "Saaya sensor setup"
            textSize = 24f
        })
        layout.addView(TextView(this).apply {
            text = "Capability report and optional one-time sensor tests. Aggregate counts only; no identifiers, GPS coordinates, network requests or background scanning. Counts do not establish safety."
        })
        preview = TextView(this).apply {
            textSize = 14f
            setTextIsSelectable(true)
        }
        layout.addView(Button(this).apply {
            text = "Refresh capability report"
            setOnClickListener { refresh() }
        })
        layout.addView(Button(this).apply {
            text = "Export local JSON"
            setOnClickListener { export(CapabilityReport.create(this@MainActivity).toString(2), "saaya-capabilities.json") }
        })
        layout.addView(preview)
        sensorPreview = TextView(this)
        feasibility = SensorFeasibility(this) { refreshSensor() }
        wifiButton = Button(this).apply {
            text = "Test cached Wi-Fi results"
            setOnClickListener {
                if (ensurePermissions(WIFI_REQUEST, arrayOf("android.permission.ACCESS_COARSE_LOCATION", "android.permission.ACCESS_FINE_LOCATION"),
                        "android.permission.ACCESS_FINE_LOCATION")) feasibility.readWifiCache()
            }
        }
        bleButton = Button(this).apply {
            text = "Test BLE (10 seconds)"
            setOnClickListener {
                val required = if (Build.VERSION.SDK_INT >= 31) "android.permission.BLUETOOTH_SCAN"
                    else "android.permission.ACCESS_FINE_LOCATION"
                val permissions = if (Build.VERSION.SDK_INT >= 31) arrayOf(required)
                    else arrayOf("android.permission.ACCESS_COARSE_LOCATION", required)
                if (ensurePermissions(BLE_REQUEST, permissions, required)) feasibility.startBle()
            }
        }
        exportTestButton = Button(this).apply {
            text = "Export aggregate test results"
            setOnClickListener { export(feasibility.report().toString(2), "saaya-feasibility.json") }
        }
        layout.addView(wifiButton)
        layout.addView(bleButton)
        layout.addView(Button(this).apply {
            text = "Cancel BLE test"
            setOnClickListener { feasibility.cancel() }
        })
        layout.addView(exportTestButton)
        layout.addView(sensorPreview)
        setContentView(ScrollView(this).apply { addView(layout) })
        refresh()
        refreshSensor()
    }

    private fun refresh() {
        preview.text = CapabilityReport.create(this).toString(2)
    }

    private fun ensurePermissions(code: Int, permissions: Array<String>, required: String): Boolean {
        if (checkSelfPermission(required) == PackageManager.PERMISSION_GRANTED) return true
        feasibility.permissionResult(code == WIFI_REQUEST, granted = false)
        requestPermissions(permissions, code)
        return false
    }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != WIFI_REQUEST && requestCode != BLE_REQUEST) return
        refresh()
        val wifi = requestCode == WIFI_REQUEST
        val required = if (!wifi && Build.VERSION.SDK_INT >= 31)
            "android.permission.BLUETOOTH_SCAN" else "android.permission.ACCESS_FINE_LOCATION"
        val granted = checkSelfPermission(required) == PackageManager.PERMISSION_GRANTED
        feasibility.permissionResult(wifi, granted)
        val message = if (granted) "Permission granted. Tap the test to run it."
            else "Permission unavailable. This test did not run."
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    }

    private fun refreshSensor() {
        sensorPreview.text = feasibility.report().toString(2)
        wifiButton.isEnabled = !feasibility.running
        bleButton.isEnabled = !feasibility.running
        exportTestButton.isEnabled = !feasibility.running
    }

    override fun onResume() {
        super.onResume()
        if (::preview.isInitialized) refresh()
    }

    override fun onPause() {
        if (::feasibility.isInitialized) feasibility.cancel()
        super.onPause()
    }

    private fun export(report: String, filename: String) {
        pendingReport = report
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/json"
            putExtra(Intent.EXTRA_TITLE, filename)
        }
        try {
            startActivityForResult(intent, EXPORT_REQUEST)
        } catch (_: android.content.ActivityNotFoundException) {
            pendingReport = null
            Toast.makeText(this, "No document picker available.", Toast.LENGTH_LONG).show()
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("pending_report", pendingReport)
        super.onSaveInstanceState(outState)
    }

    @Deprecated("Uses the platform document picker without additional dependencies")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != EXPORT_REQUEST) return
        val report = pendingReport
        pendingReport = null
        if (resultCode != RESULT_OK || report == null) return
        val uri = data?.data ?: return
        try {
            val stream = contentResolver.openOutputStream(uri) ?: throw IOException("No output stream")
            stream.use { it.write(report.toByteArray(Charsets.UTF_8)) }
            Toast.makeText(this, "Report exported.", Toast.LENGTH_SHORT).show()
        } catch (_: IOException) {
            Toast.makeText(this, "Export failed. Try a local folder.", Toast.LENGTH_LONG).show()
        } catch (_: SecurityException) {
            Toast.makeText(this, "Selected destination is not writable.", Toast.LENGTH_LONG).show()
        }
    }
}
