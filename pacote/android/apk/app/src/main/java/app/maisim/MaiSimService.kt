package app.maisim

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.IBinder
import android.os.PowerManager
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

// o estado que a tela mostra (a etapa, o progresso, as últimas linhas do MaiSim, pronto ou erro): o serviço escreve, a tela lê
object Estado {
    @Volatile var etapa = ""; @Volatile var progresso = -1; @Volatile var bytes = 0L; @Volatile var total = 0L
    @Volatile var pronto = false; @Volatile var erro: String? = null; @Volatile var rodando = false
    @Volatile var primeira = false                             // ainda montando (a primeira abertura)
    @Volatile var aviso: String? = null                        // a internet caiu: esperando para continuar (não é um erro)
    private val linhas = ArrayDeque<String>()
    fun etapa(t: String) { etapa = t; progresso = -1; bytes = 0; total = 0; aviso = null }
    fun progresso(p: Int, b: Long = 0, t: Long = 0) { progresso = p; bytes = b; total = t }
    fun anota(l: String) = synchronized(linhas) { linhas.addLast(l); while (linhas.size > 12) linhas.removeFirst() }
    fun ultimas(tudo: Boolean): String = synchronized(linhas) { linhas.filter { tudo || !it.startsWith("rede: ") }.joinToString("\n") }   // (o motivo técnico de a internet cair: só num erro)
}

// o serviço em primeiro plano: prepara (a primeira vez), liga o MaiSim dentro do proot e o mantém ligado enquanto o app é
// usado (a notificação, com o Parar); o Android não mata um serviço assim no meio de uma simulação
class MaiSimService : Service() {
    private var proc: Process? = null
    private var trava: PowerManager.WakeLock? = null
    @Volatile private var parando = false
    private var querLigar = false                                     // aberto de novo enquanto o Parar ainda desligava
    private var querParar = false                                     // o Parar enquanto o Religar ainda trabalhava

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "parar") { para(); return START_NOT_STICKY }
        // (o Android 12+ às vezes não deixa um serviço que ele mesmo religou voltar ao primeiro plano com o app fechado: sem
        // isto o app caía; quem abrir o app de novo liga o MaiSim)
        try { primeiroPlano() } catch (_: IllegalStateException) { stopSelf(); return START_NOT_STICKY }
        if (intent?.action == "religar") { religa(); return START_STICKY }
        if (parando) { querLigar = true; return START_STICKY }
        if (!Estado.rodando) comeca()
        return START_STICKY
    }

    private val naPrincipal = android.os.Handler(android.os.Looper.getMainLooper())
    private fun comeca() { Estado.rodando = true; Estado.erro = null; Estado.pronto = false; Thread { roda() }.start() }

    private fun primeiroPlano() {
        val preparando = !File(Caminhos(this).app, "AppRun").exists()
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("maisim", getString(R.string.notif_canal), NotificationManager.IMPORTANCE_LOW))
        val abrir = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val parar = PendingIntent.getService(this, 1, Intent(this, MaiSimService::class.java).setAction("parar"), PendingIntent.FLAG_IMMUTABLE)
        val religar = PendingIntent.getService(this, 2, Intent(this, MaiSimService::class.java).setAction("religar"), PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(this, "maisim").setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(getString(if (preparando) R.string.preparando else R.string.notif_canal))
            .setContentText(getString(if (preparando) R.string.notif_preparando else R.string.notif_texto))
            .setContentIntent(abrir).setOngoing(true)
            .addAction(Notification.Action.Builder(null, getString(R.string.religar), religar).build())
            .addAction(Notification.Action.Builder(null, getString(R.string.parar), parar).build()).build()
        if (android.os.Build.VERSION.SDK_INT >= 34) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        else startForeground(1, n)                                     // (o tipo specialUse só existe no Android 14+)
        if (trava == null) trava = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "maisim:servidor").apply { acquire() }
    }

    private fun roda() {
        val c = Caminhos(this); var seguidas = 0
        try {
            while (true) {
                proc = null                                            // (até ele subir de novo, está preparando)
                val primeira = !File(c.app, "AppRun").exists(); Estado.primeira = primeira
                Instalador(this, c).garante()
                if (parando) return                                    // o Parar durante a preparação: não liga o MaiSim
                if (primeira) runCatching { primeiroPlano() }          // (a notificação: de preparando para ligado)
                Estado.etapa(getString(if (primeira) R.string.ligando_1a else if (seguidas > 0) R.string.ligando_de_novo else R.string.ligando))
                encerraSobras()
                val p = synchronized(this) {                            // (o Parar pode chegar agora: confere de novo junto com o start)
                    if (parando) return
                    Proot.processo(c, listOf("/root/maisim-app/AppRun")).redirectErrorStream(true).start().also { proc = it }
                }
                File(c.logs, "maisim.log").let { if (it.exists()) it.renameTo(File(c.logs, "maisim-antes.log")) }   // (por que caiu: fica nos registros)
                val log = File(c.logs, "maisim.log").printWriter()
                // (desligar o proot corta esta leitura no meio: sem o runCatching, o app fechava com erro no Parar e no Religar)
                Thread { runCatching { p.inputStream.bufferedReader().forEachLine { if (!it.startsWith("proot warning: can't sanitize")) Estado.anota(it); log.println(it); log.flush() } } }.start()
                val prazo = System.currentTimeMillis() + PRAZO_MIN * 60_000L
                while (p.isAlive && !Estado.pronto) {                  // pronto quando a tela do celular responde
                    if (responde()) { Estado.erro = null; Estado.pronto = true } else Thread.sleep(1000)
                    // demorou demais (preso instalando, sem memória): o aviso, com o Religar e os registros; segue esperando
                    if (!Estado.pronto && Estado.erro == null && System.currentTimeMillis() > prazo) Estado.erro = getString(R.string.erro_demorou, PRAZO_MIN)
                }
                val ligou = Estado.pronto; val desde = System.currentTimeMillis()
                val cod = p.waitFor(); log.close()
                if (parando) return
                // caiu sem ninguém pedir, no ar ou ainda ligando: o Android fecha processos de um app em segundo plano (memória,
                // bateria). Liga de novo sozinho; caindo três vezes seguidas sem ficar um minuto no ar, mostra o erro. Ainda
                // ligando, só se foi morto (128 + o sinal): o lançador que desistiu por um erro dele não se resolve repetindo
                seguidas = if (System.currentTimeMillis() - desde > 60_000) 1 else seguidas + 1
                if ((!ligou && cod < 128) || seguidas > 3) { Estado.erro = getString(R.string.erro_parou, cod); return }
                Estado.pronto = false; Estado.anota(getString(R.string.caiu, cod))
            }
        } catch (e: Exception) {
            Estado.erro = e.message ?: e.javaClass.simpleName
        } finally {
            Estado.rodando = false; Estado.pronto = false
        }
    }

    // a página e o simulador: a página liga uns segundos antes, e a tela mostrada cedo demais vinha sem os exemplos
    // (o /maisim/pronto: o motor do editor, que sobe por último; tocar num exemplo antes dele dava erro)
    private fun responde(): Boolean = le("/maisim/pronto", 3000)?.contains("true") == true && le("/maisim/simu/modelos", 8000) != null

    private fun le(caminho: String, prazo: Int): String? = try {
        (URL("http://127.0.0.1:$PORTA$caminho").openConnection() as HttpURLConnection).run {
            connectTimeout = 1500; readTimeout = prazo
            try { if (responseCode == 200) inputStream.bufferedReader().readText() else null } finally { disconnect() } }
    } catch (_: Exception) { null }

    // religar (o botão da tela ou da notificação): desliga o MaiSim como o Parar e liga de novo, sem sair do app (o motor
    // caído, preso sem responder). Ainda preparando a primeira vez: nada a religar, a preparação segue
    private fun religa() {
        if (parando || (Estado.rodando && proc == null)) return
        val ligado = synchronized(this) { parando = true; proc != null }
        Thread {
            desliga(ligado)
            while (Estado.rodando) Thread.sleep(200)                   // o roda() de antes terminou
            naPrincipal.post {
                parando = false; proc = null; querLigar = false
                if (querParar) { querParar = false; para() } else comeca()
            }
        }.start()
    }

    // o lançador do MaiSim desliga os servidores (com a porta do app; até 30 s: ele pode ainda estar ligando); depois, o que sobrou
    private fun desliga(ligado: Boolean) {
        if (ligado) try {
            val p = Proot.processo(Caminhos(this), listOf("/root/maisim-app/AppRun", "--parar")).start()
            if (!p.waitFor(30, TimeUnit.SECONDS)) p.destroy()
        } catch (_: Exception) { }
        proc?.destroy(); encerraSobras()
    }

    // o Android fecha os processos de um app um a um: morto só o proot, os do MaiSim ficavam vivos sem ele, sem funcionar mas
    // com as portas ocupadas, e o MaiSim novo não subia. Aqui só se veem os processos deste app: encerra todos, menos o próprio
    private fun encerraSobras() {
        val eu = android.os.Process.myPid(); val uid = android.os.Process.myUid()
        repeat(20) {
            val sobras = File("/proc").list().orEmpty().mapNotNull { it.toIntOrNull() }.filter { p ->
                p != eu && try { android.system.Os.stat("/proc/$p").st_uid == uid && !File("/proc/$p/stat").readText().substringAfterLast(')').startsWith(" Z") } catch (_: Exception) { false }
            }
            if (sobras.isEmpty()) return
            sobras.forEach { android.os.Process.killProcess(it) }; Thread.sleep(100)
        }
    }

    // parar: o MaiSim e o serviço. Quem abre o app no meio disso espera desligar, e ele liga de novo (o fim é na linha principal,
    // a mesma do onStartCommand: um pedido não se perde entre uma coisa e outra)
    private fun para() {
        if (parando) { querLigar = false; querParar = true; return }
        val preparando = synchronized(this) { parando = true; Estado.rodando && proc == null }
        // desligado, o app fecha inteiro (a tela dele ficava aberta, parada em "ligando"), a não ser que alguém o abra nesse instante
        fun fim() {
            trava?.let { if (it.isHeld) it.release() }; trava = null; stopForeground(STOP_FOREGROUND_REMOVE); stopSelf()
            naPrincipal.postDelayed({ if (preparando || !Estado.rodando) android.os.Process.killProcess(android.os.Process.myPid()) }, 300)
        }
        if (preparando) { fim(); return }              // não há MaiSim para desligar; o que já foi baixado fica para a próxima vez
        Thread {
            desliga(proc != null)
            while (Estado.rodando) Thread.sleep(100)                   // o roda() terminou
            naPrincipal.post {
                parando = false; proc = null; querParar = false
                if (querLigar) { querLigar = false; comeca() } else fim()
            }
        }.start()
    }

    companion object { const val PRAZO_MIN = 20 }                 // min: sem responder até aqui, o aviso

    override fun onDestroy() { trava?.let { if (it.isHeld) it.release() }; super.onDestroy() }
}
