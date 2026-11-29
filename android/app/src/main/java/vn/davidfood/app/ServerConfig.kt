package vn.davidfood.app

import android.content.Context
import android.net.Uri
import android.os.Build
import androidx.core.content.edit

/** Where the DavidFood website lives. Saved per device; defaults to the value baked in at build time. */
object ServerConfig {
    private const val PREFS = "server"
    private const val KEY_URL = "url"

    /** Hosts the app may reach over plain http (see res/xml/network_security_config.xml). */
    val LOCAL_HOSTS = setOf("localhost", "127.0.0.1", "10.0.2.2")

    val defaultUrl: String get() = normalize(BuildConfig.SERVER_URL) ?: "http://localhost:8000/"

    fun get(context: Context): String =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_URL, null) ?: defaultUrl

    fun set(context: Context, url: String?) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit {
            if (url == null) remove(KEY_URL) else putString(KEY_URL, url)
        }
    }

    /** "example.com" -> null; "http://host:8000" -> "http://host:8000/". Only http(s) with a host is accepted. */
    fun normalize(raw: String): String? {
        val uri = Uri.parse(raw.trim())
        if (uri.scheme !in setOf("http", "https") || uri.host.isNullOrBlank()) return null
        val path = uri.path.orEmpty().let { if (it.endsWith("/")) it else "$it/" }
        return uri.buildUpon().encodedPath(path).query(null).fragment(null).build().toString()
    }

    /** Plain http is only allowed to this computer's dev server; real servers need https. */
    fun isAllowed(url: String): Boolean {
        val uri = Uri.parse(url)
        return uri.scheme == "https" || uri.host in LOCAL_HOSTS
    }

    /** Android Studio emulator: 10.0.2.2 reaches the computer when `adb reverse` was not set up. */
    fun isEmulator(): Boolean =
        Build.FINGERPRINT.startsWith("generic") || Build.FINGERPRINT.contains("emulator") ||
            Build.HARDWARE.contains("ranchu") || Build.HARDWARE.contains("goldfish") ||
            Build.PRODUCT.contains("sdk")
}
