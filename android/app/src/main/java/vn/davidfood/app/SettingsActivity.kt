package vn.davidfood.app

import android.os.Bundle
import android.view.inputmethod.EditorInfo
import android.webkit.CookieManager
import android.webkit.WebStorage
import android.webkit.WebView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.enableEdgeToEdge
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import com.google.android.material.appbar.MaterialToolbar
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout

/** Choose which DavidFood server the app opens (local dev server, public demo link or VPS). */
class SettingsActivity : AppCompatActivity() {
    private lateinit var input: TextInputEditText
    private lateinit var layout: TextInputLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)
        // Android 15+ draws behind the system bars: keep the toolbar and fields clear of them and of the keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.settings_root)) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }
        findViewById<MaterialToolbar>(R.id.toolbar).setNavigationOnClickListener { finish() }
        input = findViewById(R.id.url)
        layout = findViewById(R.id.url_layout)
        input.setText(ServerConfig.get(this))
        input.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_GO) { save(); true } else false
        }
        findViewById<TextView>(R.id.version).text =
            getString(R.string.settings_version, BuildConfig.VERSION_NAME, ServerConfig.defaultUrl)
        findViewById<android.view.View>(R.id.save).setOnClickListener { save() }
        findViewById<android.view.View>(R.id.reset).setOnClickListener {
            ServerConfig.set(this, null)
            finish()
        }
        findViewById<android.view.View>(R.id.clear).setOnClickListener {
            CookieManager.getInstance().removeAllCookies(null)
            CookieManager.getInstance().flush()
            WebStorage.getInstance().deleteAllData()
            WebView(this).apply { clearCache(true); destroy() }
            Toast.makeText(this, R.string.settings_cleared, Toast.LENGTH_SHORT).show()
        }
    }

    private fun save() {
        val raw = input.text?.toString().orEmpty().let { if ("://" in it) it else "https://$it" }
        val url = ServerConfig.normalize(raw)
        when {
            url == null -> layout.error = getString(R.string.settings_invalid)
            !ServerConfig.isAllowed(url) -> layout.error = getString(R.string.settings_insecure)
            else -> {
                ServerConfig.set(this, url)
                finish()
            }
        }
    }
}
