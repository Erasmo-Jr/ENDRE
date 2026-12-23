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
import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.webkit.PermissionRequest
import android.webkit.ValueCallback

/**
 * ENDRE no celular: janela para a interface que roda no PC do Erasmo,
 * alcançada pela rede privada do Tailscale, com token no cabeçalho.
 * Na primeira abertura pede o endereço (ex.: http://100.x.y.z:8000) e o token.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private var tts: TextToSpeech? = null
    private var retornoArquivo: ValueCallback<Array<Uri>>? = null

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
        web.webChromeClient = object : WebChromeClient() {
            // Upload de arquivo/imagem pelo botão de anexar.
            override fun onShowFileChooser(
                view: WebView?,
                callback: ValueCallback<Array<Uri>>?,
                params: FileChooserParams?
            ): Boolean {
                retornoArquivo?.onReceiveValue(null)
                retornoArquivo = callback
                val intencao = params?.createIntent() ?: Intent(Intent.ACTION_GET_CONTENT).apply {
                    type = "*/*"
                    addCategory(Intent.CATEGORY_OPENABLE)
                }
                startActivityForResult(intencao, 1001)
                return true
            }

            // Microfone da página (gravar mensagem de voz).
            override fun onPermissionRequest(pedido: PermissionRequest) {
                runOnUiThread { pedido.grant(pedido.resources) }
            }
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1002)
        }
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

    override fun onActivityResult(codigo: Int, resultado: Int, dados: Intent?) {
        super.onActivityResult(codigo, resultado, dados)
        if (codigo == 1001) {
            val uris = when {
                resultado != RESULT_OK -> null
                dados?.data != null -> arrayOf(dados.data!!)
                else -> WebChromeClient.FileChooserParams.parseResult(resultado, dados)
            }
            retornoArquivo?.onReceiveValue(uris)
            retornoArquivo = null
        }
    }

    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }
}
