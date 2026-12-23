package br.endre.app

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.os.Bundle
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.LinearLayout
import android.speech.tts.TextToSpeech
import java.util.Locale

/**
 * ENDRE no celular: janela para a interface que roda no PC do Erasmo,
 * alcançada pela rede privada do Tailscale, com token no cabeçalho.
 * Na primeira abertura pede o endereço (ex.: http://100.x.y.z:8000) e o token.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private var tts: TextToSpeech? = null

    inner class Ponte {
        @android.webkit.JavascriptInterface
        fun falar(texto: String) {
            tts?.speak(texto, TextToSpeech.QUEUE_ADD, null, "endre")
        }

        @android.webkit.JavascriptInterface
        fun calar() {
            tts?.stop()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.mediaPlaybackRequiresUserGesture = false
        web.webViewClient = WebViewClient()
        web.webChromeClient = WebChromeClient()
        tts = TextToSpeech(this) { estado ->
            if (estado == TextToSpeech.SUCCESS) tts?.language = Locale("pt", "BR")
        }
        web.addJavascriptInterface(Ponte(), "EndreAndroid")
        setContentView(web)

        val prefs = getSharedPreferences("endre", Context.MODE_PRIVATE)
        val endereco = prefs.getString("endereco", "") ?: ""
        val token = prefs.getString("token", "") ?: ""
        if (endereco.isBlank()) pedirConfiguracao(prefs) else abrir(endereco, token)
    }

    private fun abrir(endereco: String, token: String) {
        web.loadUrl(endereco, mapOf("X-Endre-Token" to token))
    }

    private fun pedirConfiguracao(prefs: android.content.SharedPreferences) {
        val campoEndereco = EditText(this).apply { hint = "http://100.x.y.z:8000 (IP do PC no Tailscale)" }
        val campoToken = EditText(this).apply { hint = "Token remoto" }
        val caixa = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(campoEndereco); addView(campoToken)
        }
        AlertDialog.Builder(this)
            .setTitle("Conectar ao ENDRE do PC")
            .setView(caixa)
            .setPositiveButton("Conectar") { _, _ ->
                val endereco = campoEndereco.text.toString().trim()
                val token = campoToken.text.toString().trim()
                prefs.edit().putString("endereco", endereco).putString("token", token).apply()
                abrir(endereco, token)
            }
            .setCancelable(false)
            .show()
    }

    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }
}
