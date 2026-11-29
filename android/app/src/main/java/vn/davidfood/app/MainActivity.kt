package vn.davidfood.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.view.View
import android.webkit.CookieManager
import android.webkit.GeolocationPermissions
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.TextView
import android.widget.Toast
import androidx.activity.addCallback
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.google.android.material.progressindicator.LinearProgressIndicator

/**
 * DavidFood for Android: the DavidFood website in a WebView, plus what a browser tab cannot do on its own
 * (PDF downloads with the login session, photo upload, GPS permission, phone/map/bank links to other apps,
 * pull to refresh, back button, an offline screen and a choice of server).
 */
class MainActivity : AppCompatActivity() {
    private lateinit var webView: WebView
    private lateinit var swipe: SwipeRefreshLayout
    private lateinit var progress: LinearProgressIndicator
    private lateinit var errorView: View
    private lateinit var errorMessage: TextView

    /** Base address in use: the saved server, or 10.0.2.2 after the emulator fallback. */
    private lateinit var base: Uri
    /** Server address the page was opened with, to notice a change made in SettingsActivity. */
    private var openedWith: String? = null
    private var triedEmulatorFallback = false
    private var failedUrl: String? = null

    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var pendingGeo: Pair<String, GeolocationPermissions.Callback>? = null
    /** Downloads started from this screen, opened as soon as they finish. */
    private val ourDownloads = mutableSetOf<Long>()

    private val downloadDone = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val id = intent.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID, -1)
            if (ourDownloads.remove(id)) openDownloaded(id)
        }
    }

    private val fileChooser = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        fileCallback?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data))
        fileCallback = null
    }

    private val locationPermission = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { grants ->
        val granted = grants.values.any { it }
        pendingGeo?.let { (origin, callback) -> callback.invoke(origin, granted, false) }
        pendingGeo = null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        webView = findViewById(R.id.web)
        swipe = findViewById(R.id.swipe)
        progress = findViewById(R.id.progress)
        errorView = findViewById(R.id.error)
        errorMessage = findViewById(R.id.error_message)

        // Keep the page clear of the status bar, navigation bar and keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root)) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }

        setupWebView()
        swipe.setColorSchemeResources(R.color.brand_orange)
        swipe.setOnRefreshListener { webView.reload() }
        // The map page pans by dragging; pull-to-refresh only when the page itself is scrolled to the top.
        swipe.setOnChildScrollUpCallback { _, _ -> webView.scrollY > 0 || isMapPage(webView.url) }

        findViewById<View>(R.id.retry).setOnClickListener { retry() }
        findViewById<View>(R.id.open_settings).setOnClickListener {
            startActivity(Intent(this, SettingsActivity::class.java))
        }
        onBackPressedDispatcher.addCallback(this) {
            if (errorView.visibility != View.VISIBLE && webView.canGoBack()) {
                webView.goBack()
            } else {
                isEnabled = false
                onBackPressedDispatcher.onBackPressed()
                isEnabled = true
            }
        }

        ContextCompat.registerReceiver(this, downloadDone, IntentFilter(DownloadManager.ACTION_DOWNLOAD_COMPLETE),
            ContextCompat.RECEIVER_EXPORTED)   // sent by the system download provider

        resetBase()
        val restored = savedInstanceState?.let { webView.restoreState(it) } != null
        if (!restored) webView.loadUrl(startUrl(intent))
        if (savedInstanceState == null) handleConnectLink(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        intent.getStringExtra(EXTRA_PATH)?.let { webView.loadUrl(startUrl(intent)) }
        handleConnectLink(intent)
    }

    /**
     * davidfood://ket-noi?may-chu=<url> from the website's /ung-dung/ page. Any page could send this link,
     * so the server only changes after the user confirms the address shown.
     */
    private fun handleConnectLink(intent: Intent?) {
        val data = intent?.data ?: return
        if (data.scheme != "davidfood" || data.host != "ket-noi") return
        intent.data = null   // handle once, not again after rotation or onResume
        val url = data.getQueryParameter("may-chu")?.let { ServerConfig.normalize(it) }
        if (url == null || !ServerConfig.isAllowed(url)) {
            Toast.makeText(this, R.string.connect_invalid, Toast.LENGTH_LONG).show()
            return
        }
        if (url == ServerConfig.get(this)) return
        AlertDialog.Builder(this)
            .setTitle(R.string.connect_title)
            .setMessage(getString(R.string.connect_message, url))
            .setPositiveButton(R.string.connect_ok) { _, _ ->
                ServerConfig.set(this, url)
                resetBase()
                failedUrl = null
                webView.clearHistory()
                webView.loadUrl(base.toString())
            }
            .setNegativeButton(R.string.connect_cancel, null)
            .show()
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        // Server changed in SettingsActivity: start over on the new one.
        if (openedWith != null && openedWith != ServerConfig.get(this)) {
            resetBase()
            webView.clearHistory()
            webView.loadUrl(base.toString())
        }
    }

    override fun onPause() {
        webView.onPause()
        CookieManager.getInstance().flush()
        super.onPause()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        webView.saveState(outState)
    }

    override fun onDestroy() {
        fileCallback?.onReceiveValue(null)
        fileCallback = null
        unregisterReceiver(downloadDone)
        webView.destroy()
        super.onDestroy()
    }

    private fun resetBase() {
        openedWith = ServerConfig.get(this)
        base = Uri.parse(openedWith)
        triedEmulatorFallback = false
    }

    private fun startUrl(intent: Intent?): String {
        val path = intent?.getStringExtra(EXTRA_PATH)?.trimStart('/') ?: return base.toString()
        return base.buildUpon().appendEncodedPath(path).build().toString()
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun setupWebView() {
        with(webView.settings) {
            javaScriptEnabled = true
            domStorageEnabled = true
            setGeolocationEnabled(true)
            allowFileAccess = false
            allowContentAccess = true
            setSupportMultipleWindows(false)   // target="_blank" (PDF, maps) opens in this same view
            javaScriptCanOpenWindowsAutomatically = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            mediaPlaybackRequiresUserGesture = true
            // Lets the website know it runs inside the app (it hides its own "install app" and print buttons).
            userAgentString = "$userAgentString DavidFoodAndroid/${BuildConfig.VERSION_NAME}"
        }
        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(webView, false)
        }
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        webView.webViewClient = Client()
        webView.webChromeClient = Chrome()
        webView.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            download(url, userAgent, contentDisposition, mimeType)
        }
    }

    private fun isOwnSite(uri: Uri): Boolean =
        uri.scheme in setOf("http", "https") && uri.host == base.host && effectivePort(uri) == effectivePort(base)

    private fun effectivePort(uri: Uri): Int = when {
        uri.port != -1 -> uri.port
        uri.scheme == "https" -> 443
        else -> 80
    }

    private fun isMapPage(url: String?): Boolean = url?.contains("/ban-do-quanh-day/") == true

    private fun showPage() {
        errorView.visibility = View.GONE
        swipe.visibility = View.VISIBLE
    }

    private fun showError(url: String, description: CharSequence?) {
        failedUrl = url
        swipe.isRefreshing = false
        progress.hide()
        // Developer instructions (start_android.ps1) only in debug builds; a downloaded release APK tells the user how to connect.
        val hint = getString(when {
            base.host !in ServerConfig.LOCAL_HOSTS -> R.string.error_hint_remote
            BuildConfig.DEBUG -> R.string.error_hint_local
            else -> R.string.error_hint_user
        })
        val detail = description?.takeIf { it.isNotBlank() }?.let { "($it)\n\n" } ?: ""
        errorMessage.text = getString(R.string.error_message, base.toString(), detail + hint)
        swipe.visibility = View.INVISIBLE
        errorView.visibility = View.VISIBLE
    }

    /** Try the saved server again (also after the 10.0.2.2 fallback), on the page that failed. */
    private fun retry() {
        val failed = failedUrl?.let { Uri.parse(it) }
        failedUrl = null
        resetBase()
        val target = failed?.let { base.buildUpon().encodedPath(it.encodedPath).encodedQuery(it.encodedQuery).build() } ?: base
        webView.loadUrl(target.toString())
    }

    /** localhost failed on the emulator (no `adb reverse`): reach the computer through 10.0.2.2 instead. */
    private fun tryEmulatorFallback(failed: Uri): Boolean {
        if (triedEmulatorFallback || base.host !in setOf("localhost", "127.0.0.1") || !ServerConfig.isEmulator()) return false
        triedEmulatorFallback = true
        val authority = "10.0.2.2" + if (base.port != -1) ":${base.port}" else ""
        base = base.buildUpon().encodedAuthority(authority).build()
        webView.loadUrl(failed.buildUpon().encodedAuthority(authority).build().toString())
        return true
    }

    private fun openExternal(uri: Uri) {
        try {
            val intent = if (uri.scheme == "intent") {
                Intent.parseUri(uri.toString(), Intent.URI_INTENT_SCHEME).apply {
                    addCategory(Intent.CATEGORY_BROWSABLE)
                    component = null
                    selector = null
                }
            } else {
                Intent(Intent.ACTION_VIEW, uri)
            }
            startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            val fallback = if (uri.scheme == "intent") {
                runCatching { Intent.parseUri(uri.toString(), Intent.URI_INTENT_SCHEME).getStringExtra("browser_fallback_url") }.getOrNull()
            } else null
            if (fallback != null) webView.loadUrl(fallback) else Toast.makeText(this, R.string.no_app, Toast.LENGTH_SHORT).show()
        } catch (e: java.net.URISyntaxException) {
            Toast.makeText(this, R.string.no_app, Toast.LENGTH_SHORT).show()
        }
    }

    /** PDF invoices and CSV reports: download with the logged-in session's cookies. */
    private fun download(url: String, userAgent: String, contentDisposition: String?, mimeType: String?) {
        val name = fileName(contentDisposition) ?: URLUtil.guessFileName(url, contentDisposition, mimeType)
        try {
            val request = DownloadManager.Request(Uri.parse(url))
                .setMimeType(mimeType)
                .addRequestHeader("User-Agent", userAgent)
                .setTitle(name)
                .setDescription(getString(R.string.app_name))
                .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            CookieManager.getInstance().getCookie(url)?.let { request.addRequestHeader("Cookie", it) }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                request.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
            } else {
                request.setDestinationInExternalFilesDir(this, Environment.DIRECTORY_DOWNLOADS, name)
            }
            ourDownloads += getSystemService(DownloadManager::class.java).enqueue(request)
            Toast.makeText(this, getString(R.string.download_started, name), Toast.LENGTH_LONG).show()
        } catch (e: Exception) {
            Toast.makeText(this, R.string.download_failed, Toast.LENGTH_SHORT).show()
        }
    }

    /** filename from "inline; filename=..." too (URLUtil only reads it for "attachment"). */
    private fun fileName(contentDisposition: String?): String? {
        val match = Regex("""filename\*?=(?:UTF-8'')?"?([^";]+)"?""", RegexOption.IGNORE_CASE)
            .find(contentDisposition ?: return null) ?: return null
        return Uri.decode(match.groupValues[1]).substringAfterLast('/').substringAfterLast('\\').takeIf { it.isNotBlank() }
    }

    /** Show the invoice right away in the phone's PDF viewer; it also stays in Download. */
    private fun openDownloaded(id: Long) {
        val manager = getSystemService(DownloadManager::class.java)
        val uri = manager.getUriForDownloadedFile(id) ?: return Toast.makeText(this, R.string.download_failed, Toast.LENGTH_SHORT).show()
        val view = Intent(Intent.ACTION_VIEW).setDataAndType(uri, manager.getMimeTypeForDownloadedFile(id))
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try {
            startActivity(view)
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, R.string.download_saved, Toast.LENGTH_LONG).show()
        }
    }

    private inner class Client : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val uri = request.url
            if (isOwnSite(uri)) return false
            // Phone, email, Google Maps directions, bank apps, other websites: hand over to the right app.
            openExternal(uri)
            return true
        }

        override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
            progress.show()
        }

        override fun onPageFinished(view: WebView, url: String?) {
            swipe.isRefreshing = false
            progress.hide()
            if (failedUrl == null) showPage()
            CookieManager.getInstance().flush()
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (!request.isForMainFrame) return
            if (tryEmulatorFallback(request.url)) return
            showError(request.url.toString(), error.description)
        }
    }

    private inner class Chrome : WebChromeClient() {
        override fun onProgressChanged(view: WebView, newProgress: Int) {
            progress.setProgressCompat(newProgress, true)
        }

        override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
            fileCallback?.onReceiveValue(null)
            fileCallback = callback
            return try {
                fileChooser.launch(params.createIntent())
                true
            } catch (e: ActivityNotFoundException) {
                fileCallback = null
                false
            }
        }

        override fun onGeolocationPermissionsShowPrompt(origin: String, callback: GeolocationPermissions.Callback) {
            if (!isOwnSite(Uri.parse(origin))) {
                callback.invoke(origin, false, false)
                return
            }
            val granted = listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
                .any { ContextCompat.checkSelfPermission(this@MainActivity, it) == PackageManager.PERMISSION_GRANTED }
            if (granted) {
                callback.invoke(origin, true, false)
            } else {
                pendingGeo = origin to callback
                locationPermission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
            }
        }
    }

    companion object {
        const val EXTRA_PATH = "path"
    }
}
