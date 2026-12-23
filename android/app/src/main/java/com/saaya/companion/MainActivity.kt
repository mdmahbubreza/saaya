package com.saaya.companion

import android.app.Activity
import android.content.Intent
import android.os.Bundle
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
    }

    private lateinit var preview: TextView
    private var pendingReport: String? = null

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
            text = "Checks declared hardware features and permission status only. No scans, device identifiers, locations, or network requests. Sensor access is not verified."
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
            setOnClickListener { export() }
        })
        layout.addView(preview)
        setContentView(ScrollView(this).apply { addView(layout) })
        refresh()
    }

    private fun refresh() {
        preview.text = CapabilityReport.create(this).toString(2)
    }

    private fun export() {
        pendingReport = CapabilityReport.create(this).toString(2)
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/json"
            putExtra(Intent.EXTRA_TITLE, "saaya-capabilities.json")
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
            Toast.makeText(this, "Capability report exported.", Toast.LENGTH_SHORT).show()
        } catch (_: IOException) {
            Toast.makeText(this, "Export failed. Try a local folder.", Toast.LENGTH_LONG).show()
        } catch (_: SecurityException) {
            Toast.makeText(this, "Selected destination is not writable.", Toast.LENGTH_LONG).show()
        }
    }
}
