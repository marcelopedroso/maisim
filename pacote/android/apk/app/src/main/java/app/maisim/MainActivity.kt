package app.maisim

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ContentValues
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.Message
import android.provider.MediaStore
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.MimeTypeMap
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import java.io.File
import java.io.OutputStream
import java.net.HttpURLConnection
import java.net.URL

private const val NAVEGADOR_MIN = 94      // o Chrome mais antigo que entende as telas do MaiSim (o editor do código de controle; as outras, o 88)

// a tela do app: enquanto prepara (a primeira vez) e liga, o progresso; pronto, o MaiSim do celular (/movel.html) numa
// WebView. Os links de fora (o site, o login da IA) abrem no navegador; o Exportar vai para os Downloads; o Importar abre o
// seletor de arquivos do Android
class MainActivity : Activity() {
    private lateinit var raiz: FrameLayout
    private lateinit var web: WebView
    private val janelas = ArrayList<WebView>()                        // o que o MaiSim abriu por cima (o Figuras, o guia), na ordem
    private lateinit var preparo: LinearLayout
    private lateinit var etapa: TextView
    private lateinit var nota: TextView
    private lateinit var barra: ProgressBar
    private lateinit var linhas: TextView
    private lateinit var tentar: Button
    private lateinit var religar: Button
    private lateinit var enviar: Button
    private var carregou = false
    private var escolha: ValueCallback<Array<Uri>>? = null
    private val h = Handler(Looper.getMainLooper())
    private val base = "http://127.0.0.1:$PORTA"

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        raiz = FrameLayout(this).apply { setBackgroundColor(Color.parseColor("#f4f4f8")) }
        raiz.setOnApplyWindowInsetsListener { v, ins ->               // de ponta a ponta (Android 15): as barras e o teclado
            if (android.os.Build.VERSION.SDK_INT >= 30) {             // (WindowInsets.Type e CONSUMED: Android 11+)
                val b = ins.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.ime())
                v.setPadding(b.left, b.top, b.right, b.bottom); WindowInsets.CONSUMED
            } else {                                                  // Android 10: o jeito antigo (as barras e o teclado juntos)
                @Suppress("DEPRECATION")
                v.setPadding(ins.systemWindowInsetLeft, ins.systemWindowInsetTop, ins.systemWindowInsetRight, ins.systemWindowInsetBottom)
                @Suppress("DEPRECATION") ins.consumeSystemWindowInsets()
            }
        }
        web = WebView(this).apply { visibility = View.GONE }
        preparo = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; setPadding(64, 64, 64, 64) }
        val logo = ImageView(this).apply { setImageResource(R.drawable.logo) }
        val tit = TextView(this).apply { text = getString(R.string.preparando); textSize = 22f; setTextColor(Color.parseColor("#1b1d2a")); setTypeface(typeface, Typeface.BOLD); gravity = Gravity.CENTER; setPadding(0, 32, 0, 8) }
        nota = TextView(this).apply { text = getString(R.string.primeira_vez); textSize = 14f; setTextColor(Color.parseColor("#585d72")); gravity = Gravity.CENTER }
        etapa = TextView(this).apply { textSize = 15f; setTextColor(Color.parseColor("#1b1d2a")); gravity = Gravity.CENTER; setPadding(0, 48, 0, 16) }
        barra = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100 }
        linhas = TextView(this).apply { textSize = 11f; typeface = Typeface.MONOSPACE; setTextColor(Color.parseColor("#585d72")); setPadding(0, 32, 0, 0) }
        tentar = Button(this).apply { text = getString(R.string.tentar); visibility = View.GONE; setOnClickListener { visibility = View.GONE; liga() } }
        religar = Button(this).apply { text = getString(R.string.religar); visibility = View.GONE
            setOnClickListener { visibility = View.GONE; startForegroundService(Intent(this@MainActivity, MaiSimService::class.java).setAction("religar")) } }
        enviar = Button(this).apply { text = getString(R.string.enviar_registros); visibility = View.GONE; setOnClickListener { enviaRegistros() } }
        listOf(logo, tit, nota, etapa, barra, linhas, tentar, religar, enviar).forEach { preparo.addView(it, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)) }
        logo.layoutParams = LinearLayout.LayoutParams(220, 220)
        raiz.addView(preparo); raiz.addView(web)
        setContentView(raiz)
        // o fundo é claro: o relógio e a bateria em escuro (no Android 15 a barra de cima é transparente, e eles sumiam)
        if (android.os.Build.VERSION.SDK_INT >= 30) android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS.let { window.insetsController?.setSystemBarsAppearance(it, it) }
        if (BuildConfig.DEBUG) WebView.setWebContentsDebuggingEnabled(true)   // o APK de teste: chrome://inspect pelo cabo
        configuraWeb(web)
        if (android.os.Build.VERSION.SDK_INT >= 33 &&                  // (antes do Android 13 a notificação não pede permissão)
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        avisaNavegador()
        h.post(object : Runnable { override fun run() { mostra(); h.postDelayed(this, 300) } })
    }

    // a cada vez que o app aparece (e não só ao ser criado): reaberto logo depois do Parar, ele vinha para a frente sem ligar nada
    // (o toque no ícone com ele já na tela chega pelo onNewIntent)
    override fun onStart() { super.onStart(); liga() }
    override fun onNewIntent(i: Intent?) { super.onNewIntent(i); liga() }

    private fun liga() { startForegroundService(Intent(this, MaiSimService::class.java)) }

    // a tela do MaiSim roda no navegador de dentro do Android (o Android System WebView), que se atualiza pela Play Store; num
    // celular com um muito antigo, o circuito não abriria e ninguém saberia por quê
    private fun avisaNavegador() {
        val p = WebView.getCurrentWebViewPackage() ?: return
        val v = p.versionName?.substringBefore('.')?.toIntOrNull() ?: return
        if (v >= NAVEGADOR_MIN) return
        android.app.AlertDialog.Builder(this).setTitle(R.string.navegador_tit).setMessage(getString(R.string.navegador_txt, v, NAVEGADOR_MIN))
            .setPositiveButton(R.string.navegador_atualizar) { _, _ ->
                try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=${p.packageName}"))) }
                catch (_: ActivityNotFoundException) {          // um celular sem a Play Store
                    try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=${p.packageName}"))) }
                    catch (_: ActivityNotFoundException) { }
                }
            }.setNegativeButton(R.string.navegador_assim, null).show()
    }

    private fun TextView.poe(t: String) { if (text.toString() != t) text = t }      // (só mexe na tela quando muda)

    private fun mostra() {
        val erro = Estado.erro
        if (Estado.pronto && !carregou) { carregou = true; web.loadUrl("$base/movel.html") }
        if (Estado.pronto) { web.visibility = View.VISIBLE; preparo.visibility = View.GONE; return }
        if (!Estado.pronto && carregou) { carregou = false; web.visibility = View.GONE; janelas.toList().forEach { fechaJanela(it) } }   // parou ou religando: a tela do preparo
        preparo.visibility = View.VISIBLE
        nota.visibility = if (Estado.primeira) View.VISIBLE else View.INVISIBLE      // (o recado da primeira vez, só nela)
        val mb = if (Estado.total > 0) "\n" + getString(R.string.mb_de, Estado.bytes shr 20, Estado.total shr 20) else ""
        etapa.poe(erro ?: (Estado.etapa + mb + (Estado.aviso?.let { "\n$it" } ?: "")))
        preparo.keepScreenOn = erro == null                         // enquanto prepara, a tela não apaga (o Android corta a rede de quem dorme)
        etapa.setTextColor(Color.parseColor(if (erro != null) "#c0303a" else "#1b1d2a"))
        barra.isIndeterminate = Estado.progresso < 0 && erro == null
        if (Estado.progresso >= 0) barra.progress = Estado.progresso
        linhas.poe(Estado.ultimas(erro != null))
        tentar.visibility = if (erro != null && !Estado.rodando) View.VISIBLE else View.GONE
        religar.visibility = if (erro != null && Estado.rodando) View.VISIBLE else View.GONE      // ligado, mas sem responder
        enviar.visibility = if (erro != null) View.VISIBLE else View.GONE
    }

    // os registros (o do app e os do MaiSim dentro do Ubuntu: o lançador, a atualização, o Gecko), o fim de cada um, pelo
    // compartilhar do Android (e-mail, WhatsApp…): para quem ajuda ver o motivo sem cabo nem terminal
    private fun enviaRegistros() {
        val c = Caminhos(this)
        val cache = File(c.ubuntu, "root/.cache/maisim/logs")
        val arqs = listOf(File(c.logs, "maisim-antes.log"), File(c.logs, "maisim.log")) + (cache.listFiles()?.filter { it.name.endsWith(".log") }?.sortedBy { it.name } ?: emptyList())
        val txt = StringBuilder("MaiSim ${BuildConfig.VERSION_NAME} · Android ${android.os.Build.VERSION.RELEASE} · ${android.os.Build.MODEL}\n")
        for (f in arqs) if (f.isFile) {
            val l = try { f.readLines() } catch (_: Exception) { emptyList() }
            txt.append("\n===== ${f.name} (${l.size})\n").append(l.takeLast(120).joinToString("\n")).append("\n")
        }
        val envio = Intent(Intent.ACTION_SEND).setType("text/plain")
            .putExtra(Intent.EXTRA_SUBJECT, getString(R.string.registros_assunto)).putExtra(Intent.EXTRA_TEXT, txt.takeLast(100_000).toString())
        startActivity(Intent.createChooser(envio, getString(R.string.enviar_registros)))
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configuraWeb(w: WebView) {
        w.settings.javaScriptEnabled = true
        w.settings.domStorageEnabled = true
        w.settings.setSupportMultipleWindows(true)                            // o Figuras e o guia, por cima (onCreateWindow)
        w.addJavascriptInterface(Ponte(), "MaiSimApp")
        w.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean = deFora(v, r.url)
            override fun onPageStarted(v: WebView, url: String, icone: Bitmap?) {
                if (v === web || v !in janelas || deFora(v, Uri.parse(url))) return
                if (v.parent == null && url != "about:blank") raiz.addView(v)     // (só agora: o endereço de fora não pisca uma tela em branco)
            }
            // (as janelas dividem o mesmo processo: quando ele cai, cada uma é avisada, e a principal refaz a tela)
            override fun onRenderProcessGone(v: WebView, d: android.webkit.RenderProcessGoneDetail): Boolean { if (v === web) { carregou = false; recreate() }; return true }
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(v: WebView, cb: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
                escolha?.onReceiveValue(null); escolha = cb
                // ".msd" não é um tipo conhecido do Android: todos os arquivos (o MaiSim confere o que veio)
                try { startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 7) }
                catch (e: ActivityNotFoundException) { escolha = null; cb.onReceiveValue(null); avisa(e.message ?: "") }
                return true
            }
            // o que o MaiSim abre em outra janela (o Figuras, o guia do controle): por cima, e o Voltar fecha. Sem isto abria no
            // lugar da tela inteira, e o circuito saía da vista
            override fun onCreateWindow(v: WebView, dialogo: Boolean, toque: Boolean, msg: Message): Boolean {
                val j = WebView(this@MainActivity).apply { setBackgroundColor(Color.WHITE) }
                configuraWeb(j); janelas.add(j)
                (msg.obj as WebView.WebViewTransport).webView = j; msg.sendToTarget(); return true
            }
            override fun onCloseWindow(v: WebView) { fechaJanela(v) }
        }
        w.setDownloadListener { url, _, disp, mime, _ -> baixa(url, disp, mime); if (w !== web && w.parent == null) fechaJanela(w) }
    }

    // o site, o login da IA: no navegador do celular
    private fun deFora(v: WebView, u: Uri): Boolean {
        val host = u.host ?: return false
        if (host == "127.0.0.1" || host == "localhost") return false
        if (v !== web) v.stopLoading()
        try { startActivity(Intent(Intent.ACTION_VIEW, u)) } catch (e: ActivityNotFoundException) { avisa(e.message ?: u.toString()) }
        if (v !== web && v.parent == null) h.post { fechaJanela(v) }               // (a janela que só existiu para abrir o navegador)
        return true
    }

    private fun fechaJanela(v: WebView) { if (janelas.remove(v)) { raiz.removeView(v); v.destroy() } }

    private fun avisa(t: String) = h.post { Toast.makeText(this, t, Toast.LENGTH_LONG).show() }

    // um arquivo novo nos Downloads (sem permissão). O tipo é o da extensão do nome: com outro tipo, o Android põe mais uma extensão
    private fun novoArquivo(nome: String): Uri {
        val limpo = nome.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_")
        val tipo = MimeTypeMap.getSingleton().getMimeTypeFromExtension(limpo.substringAfterLast('.', "").lowercase()) ?: "application/octet-stream"
        val cv = ContentValues().apply { put(MediaStore.Downloads.DISPLAY_NAME, limpo); put(MediaStore.Downloads.MIME_TYPE, tipo); put(MediaStore.Downloads.IS_PENDING, 1) }
        return contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv) ?: throw Exception("MediaStore")
    }

    // gravado inteiro: só agora ele aparece nos Downloads (antes, outro app veria um arquivo pela metade)
    private fun conclui(u: Uri, nome: String) {
        contentResolver.update(u, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null); avisa(getString(R.string.salvo, nome))
    }

    // o Exportar (.msd): o próprio app baixa, com os cookies da página, e grava nos Downloads, com o nome que o MaiSim deu (o
    // Android 15 trocava o .msd por .bin, e o arquivo não abria no PC)
    private fun baixa(url: String, disp: String?, mime: String?) {
        val nome = Regex("filename=\"([^\"]+)\"").find(disp ?: "")?.groupValues?.get(1) ?: URLUtil.guessFileName(url, disp, mime)
        Thread {
            var uri: Uri? = null
            try {
                val con = URL(url).openConnection() as HttpURLConnection
                CookieManager.getInstance().getCookie(url)?.let { con.setRequestProperty("Cookie", it) }
                con.inputStream.use { ent -> uri = novoArquivo(nome); contentResolver.openOutputStream(uri!!)!!.use { ent.copyTo(it) } }
                conclui(uri!!, nome)
            } catch (e: Exception) { uri?.let { contentResolver.delete(it, null, null) }; avisa(getString(R.string.erro_salvar, e.message)) }
        }.start()
    }

    // o que a página monta na hora (uma figura, a imagem do Scope, o controle em C): o navegador de dentro do app não sabe salvar,
    // então a página manda em pedaços (app/public/maisim-i18n.js) e daqui vai para os Downloads. Devolve false se não deu
    inner class Ponte {
        private val abertos = HashMap<String, Pair<Uri, OutputStream>>()
        @JavascriptInterface @Synchronized
        fun salva(id: String, nome: String, parte: String?, fim: Boolean): Boolean {
            var aqui = abertos[id]
            try {
                if (parte == null) throw Exception(nome)                        // a página não conseguiu ler o que montou
                if (aqui == null) aqui = novoArquivo(nome).let { it to contentResolver.openOutputStream(it)!! }.also { abertos[id] = it }
                aqui.second.write(Base64.decode(parte, Base64.DEFAULT))
                if (fim) { aqui.second.close(); abertos.remove(id); conclui(aqui.first, nome) }
                return true
            } catch (e: Exception) {                                             // (sem espaço, por exemplo: não deixa um arquivo pela metade)
                abertos.remove(id); aqui?.let { runCatching { it.second.close() }; contentResolver.delete(it.first, null, null) }
                avisa(getString(R.string.erro_salvar, e.message)); return false
            }
        }
    }

    // (refeita, quando o Android fecha o processo do navegador para liberar memória: a tela de antes não fica viva por trás da nova)
    override fun onDestroy() { h.removeCallbacksAndMessages(null); janelas.toList().forEach { fechaJanela(it) }; raiz.removeView(web); web.destroy(); super.onDestroy() }

    @Deprecated("Activity sem AndroidX")
    override fun onActivityResult(req: Int, res: Int, data: Intent?) {
        if (req == 7) { escolha?.onReceiveValue(if (res == RESULT_OK && data?.data != null) arrayOf(data.data!!) else null); escolha = null; return }
        super.onActivityResult(req, res, data)
    }

    // (pela página, e não pelo histórico do navegador, que é o dos quadros dela: o Scope ficava em branco)
    @Deprecated("o voltar do sistema: a página fecha o que está aberto ou volta ao Início; nele, o app vai para trás (o MaiSim continua ligado)")
    override fun onBackPressed() {
        if (web.visibility != View.VISIBLE) { moveTaskToBack(true); return }
        janelas.lastOrNull { it.parent != null }?.let { fechaJanela(it); return }
        web.evaluateJavascript("!!(window.maisimVoltar && maisimVoltar())") { if (it != "true") moveTaskToBack(true) }
    }
}
