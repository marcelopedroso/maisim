package app.maisim

import android.content.Context
import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import org.apache.commons.compress.archivers.tar.TarArchiveEntry
import org.apache.commons.compress.archivers.tar.TarArchiveInputStream
import org.apache.commons.compress.compressors.gzip.GzipCompressorInputStream
import org.json.JSONArray
import java.io.BufferedInputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

// a porta do MaiSim do app: as sete a partir dela (7300…7306); a 7100 fica para um MaiSim do Termux no mesmo celular
const val PORTA = 7300

// onde fica cada coisa: a base Linux (o rootfs do proot; a pasta se chama "ubuntu" porque até a 0.10.1 ela era um Ubuntu, e os
// celulares já montados seguem com o deles), os circuitos (fora dela: trocar a base ou o programa não toca neles), o temporário
// do proot e os /proc de mentira; o proot e o loader no nativeLibraryDir (muda a cada atualização do APK)
class Caminhos(ctx: Context) {
    val base: File = ctx.filesDir
    val ubuntu = File(base, "ubuntu")
    val dados = File(base, "MaiSim")
    val tmp = File(base, "proot-tmp")
    val falsos = File(base, "falsos")
    val logs = File(base, "logs")
    val app = File(ubuntu, "root/maisim-app")
    private val nld = File(ctx.applicationInfo.nativeLibraryDir)
    val proot = File(nld, "libproot.so")
    val loader = File(nld, "libproot_loader.so")
}

// o que a primeira abertura faz (e as seguintes conferem): a base Linux, que vem dentro do app (assets/base.bin, montada e
// provada no CI por pacote/android/base: uma Debian com a tela virtual, as bibliotecas do Java e o curl), só é extraída, sem
// internet; os ajustes que o proot-distro faz (DNS, hosts, /proc de mentira); e o MaiSim ARM desta versão, o único download:
// continua de onde parou e é conferido pelo .sha256 dele. Até a 0.10.1 eram três servidores (a base da Canonical, os pacotes
// pelo apt e o MaiSim), e uma queda no meio recomeçava o arquivo do zero
class Instalador(private val ctx: Context, private val c: Caminhos) {
    private val repo = "marcelopedroso/maisim"
    private val novo = File(c.ubuntu, "root/.maisim-app.novo")      // o MaiSim enquanto é extraído

    fun garante() {
        listOf(c.dados, c.tmp, c.falsos, c.logs).forEach { it.mkdirs() }
        listOf("ubuntu.tar.gz", "maisim.tar.gz").forEach { File(c.base, it).delete() }   // os pedaços de um download de app antigo
        if (!File(c.app, "AppRun").exists()) restaura()        // antes do espaço: pôr a de antes no lugar não baixa nada (Codex, #441)
        // o app fechado no meio de instalar: o que ficou pela metade não conta como espaço ocupado, e o arquivo já usado não sobra
        if (!File(c.app, "AppRun").exists()) novo.deleteRecursively()
        else c.base.listFiles()?.filter { it.name.endsWith(PARTE) || it.name.endsWith(".tar.gz") }?.forEach { it.delete() }
        confereCelular()
        if (!basePronta()) instalaBase()
        ajustaBase()
        testaProot()
        if (!File(c.app, "AppRun").exists()) instalaMaisim()
    }

    // a base extraída por inteiro (o .maisim-ok é a última coisa gravada). O Ubuntu de um app antigo em que o MaiSim nunca ligou
    // parou no meio da primeira abertura: não há nada dele a guardar, e a base do app entra no lugar. O de quem já usa o MaiSim fica
    private fun basePronta(): Boolean {
        val ok = File(c.ubuntu, ".maisim-ok")
        return ok.exists() && (ok.readText().startsWith(MARCA) || File(c.app, "AppRun").exists() || File(c.ubuntu, "root/.cache/maisim").exists())
    }

    // o Atualizar do MaiSim troca a pasta do programa por dois rename (a de agora vira .maisim-app.antigo); se o Android
    // matou tudo entre os dois, a pasta do programa sumiu mas a de antes está inteira: ela volta para o lugar
    private fun restaura(): Boolean {
        val antes = File(c.app.parentFile, ".${c.app.name}.antigo")
        if (!File(antes, "AppRun").exists()) return false
        Estado.etapa(ctx.getString(R.string.restaurando))
        c.app.deleteRecursively()
        return antes.renameTo(c.app)
    }

    // o mínimo do celular, antes de começar: o espaço do que falta montar (a base e o MaiSim, com o arquivo baixado ao lado
    // enquanto é extraído, e folga para as simulações) e a memória (abaixo de 3 GB o Java e o Python juntos ficam no limite:
    // avisa e deixa tentar). O Android 10+ e os 64 bits o próprio instalador do Android já exige (minSdk, só arm64)
    private val ESPACO_BASE = 200L shl 20
    private val ESPACO_MAISIM = 750L shl 20
    private fun confereCelular() {
        val gb = 1L shl 30
        // (o que já foi baixado antes de uma queda não conta de novo)
        val parte = c.base.listFiles()?.filter { it.name.endsWith(PARTE) || it.name.endsWith(".tar.gz") }?.sumOf { it.length() } ?: 0L
        espaco((if (!basePronta()) ESPACO_BASE else 0L) + (if (!File(c.app, "AppRun").exists()) ESPACO_MAISIM - parte else 0L))
        val mem = android.app.ActivityManager.MemoryInfo()
        (ctx.getSystemService(Context.ACTIVITY_SERVICE) as android.app.ActivityManager).getMemoryInfo(mem)
        if (mem.totalMem < 2_900L * (1L shl 20)) Estado.anota(ctx.getString(R.string.aviso_memoria, "%.1f".format(mem.totalMem.toDouble() / gb)))
    }

    // o espaço do que ainda falta, conferido antes de cada etapa (o celular pode encher no meio: a mensagem clara, não a falha
    // genérica no meio de um download)
    private fun espaco(falta: Long) {
        val gb = (1L shl 30).toDouble(); val livre = android.os.StatFs(c.base.path).availableBytes
        if (falta > 0 && livre < falta) throw Falha(ctx.getString(R.string.erro_espaco, "%.1f".format(falta / gb), "%.1f".format(livre / gb)))
    }

    private fun instalaBase() {
        Estado.etapa(ctx.getString(R.string.extraindo_base))
        c.ubuntu.deleteRecursively()
        ctx.assets.openFd(BASE).use { fd -> fd.createInputStream().use { extrai(it, fd.length, c.ubuntu) } }   // (sem compressão no APK: o openFd dá o tamanho)
        File(c.ubuntu, ".maisim-ok").writeText("$MARCA ${BuildConfig.VERSION_NAME}\n")
    }

    // o que o proot-distro faz para um Linux comum funcionar no Android (proot_distro/sysdata.py): o DNS e o hosts como
    // arquivos comuns, o apt sem o usuário _apt (no proot não há troca de usuário) e os /proc que o Android esconde dos apps
    private fun ajustaBase() {
        val etc = File(c.ubuntu, "etc")
        File(etc, "resolv.conf").let { it.delete(); it.writeText("nameserver 8.8.8.8\nnameserver 1.1.1.1\n") }
        File(etc, "hosts").writeText("127.0.0.1 localhost\n::1 localhost ip6-localhost ip6-loopback\n")
        File(etc, "apt/apt.conf.d").mkdirs()
        File(etc, "apt/apt.conf.d/01-maisim").writeText("APT::Sandbox::User \"root\";\n")
        File(c.ubuntu, "tmp").apply { mkdirs(); Os.chmod(path, "1777".toInt(8)) }
        val n = Runtime.getRuntime().availableProcessors()
        val cpus = (0 until n).joinToString("") { "cpu$it 1957 0 2877 93280 262 342 254 87 0 0\n" }
        mapOf(
            "loadavg" to "0.12 0.07 0.02 2/165 765\n",
            "stat" to "cpu  1957 0 2877 93280 262 342 254 87 0 0\n${cpus}intr 0\nctxt 0\nbtime 1700000000\nprocesses 1\nprocs_running 1\nprocs_blocked 0\n",
            "uptime" to "124.08 932.80\n",
            "version" to "Linux version 6.2.1-MaiSim (proot) #1 SMP PREEMPT_DYNAMIC\n",
            "vmstat" to "nr_free_pages 136352\nnr_zone_inactive_anon 0\nnr_zone_active_anon 0\npgpgin 0\npgpgout 0\n",
            "cap_last_cap" to "40\n",
            "max_user_watches" to "4096\n",
        ).forEach { (k, v) -> File(c.falsos, k).writeText(v) }
        File(c.falsos, "selinux").mkdirs()
    }

    private fun testaProot() {
        Estado.etapa(ctx.getString(R.string.testando))
        var saida = ""
        repeat(3) {                                            // (128 + o sinal: o Android o fechou no meio, e não um erro do proot)
            val p = Proot.processo(c, listOf("/bin/true")).redirectErrorStream(true).start()
            saida = p.inputStream.bufferedReader().readText()
            val cod = p.waitFor(); if (cod == 0) return
            if (cod < 128) throw Falha(ctx.getString(R.string.erro_proot, saida.trim().take(400)))
        }
        throw Falha(ctx.getString(R.string.erro_proot, saida.trim().take(400)))
    }

    private fun instalaMaisim() {
        // o MaiSim desta versão do app (a mesma do VERSION, a do tag); sem ela (um app montado de outro ponto), a release mais
        // nova (com as -rc) que tem o pacote ARM, como o pacote/android/instala.sh. Depois, o Atualizar do MaiSim segue sozinho
        val v = BuildConfig.VERSION_NAME
        var url: String? = BuildConfig.PACOTE; var versao = "v$v"     // (o endereço da release; o teste do CI aponta para outro)
        if (!existe(url!!)) { url = null; versao = "" }
        val rels = if (url == null) JSONArray(texto("https://api.github.com/repos/$repo/releases?per_page=20")) else JSONArray()
        loop@ for (i in 0 until rels.length()) {
            val r = rels.getJSONObject(i); val assets = r.getJSONArray("assets")
            for (j in 0 until assets.length()) {
                val u = assets.getJSONObject(j).getString("browser_download_url")
                if (u.endsWith("-aarch64.tar.gz")) { url = u; versao = r.getString("tag_name"); break@loop }
            }
        }
        if (url == null) throw Falha(ctx.getString(R.string.erro_sem_pacote))
        val tgz = File(c.base, url.substringAfterLast('/'))           // (com a versão no nome: um pedaço de outra versão não serve)
        c.base.listFiles()?.filter { (it.name.endsWith(PARTE) || it.name.endsWith(".tar.gz")) && it.name != tgz.name && it.name != tgz.name + PARTE }?.forEach { it.delete() }
        Estado.etapa(ctx.getString(R.string.baixando_maisim, versao))
        val esperado = texto("$url.sha256").trim().substringBefore(' ')
        // (já inteiro: o app foi fechado enquanto conferia ou instalava. Não baixa de novo)
        if (!tgz.exists() || sha256(tgz) != esperado) {
            baixa(url, tgz)
            Estado.etapa(ctx.getString(R.string.conferindo))
            if (sha256(tgz) != esperado) { tgz.delete(); throw Falha(ctx.getString(R.string.erro_conferencia)) }
        }
        Estado.etapa(ctx.getString(R.string.extraindo_maisim))
        novo.deleteRecursively(); novo.mkdirs()
        FileInputStream(tgz).use { extrai(it, tgz.length(), novo) }
        val dentro = novo.listFiles()?.singleOrNull { it.isDirectory } ?: throw Falha(ctx.getString(R.string.erro_sem_pacote))
        c.app.deleteRecursively()
        if (!dentro.renameTo(c.app)) throw Falha(ctx.getString(R.string.erro_instalar, dentro.name))
        novo.deleteRecursively(); tgz.delete()
    }

    // ---- baixar, conferir, extrair ----
    private fun abre(url: String, desde: Long = 0, sonda: Boolean = false): HttpURLConnection {
        var u = URL(url)
        repeat(6) {                                            // os redirecionamentos (o GitHub manda para outro servidor)
            val con = u.openConnection() as HttpURLConnection
            con.instanceFollowRedirects = false; con.connectTimeout = 20000; con.readTimeout = 30000
            con.setRequestProperty("User-Agent", "MaiSim-Android")
            con.setRequestProperty("Accept-Encoding", "identity")     // (o arquivo como ele é: o tamanho e o pedaço valem)
            if (sonda) con.setRequestProperty("Range", "bytes=0-0") else if (desde > 0) con.setRequestProperty("Range", "bytes=$desde-")
            val cod = con.responseCode
            if (cod in 301..303 || cod == 307 || cod == 308) { u = URL(u, con.getHeaderField("Location")); con.disconnect(); return@repeat }
            if (cod == 200 || cod == 206 || cod == 416) return con
            con.disconnect()
            if (cod >= 500 || cod == 408 || cod == 429) throw IOException("HTTP $cod ${u.host}")       // passa: tenta de novo
            throw SemArquivo(ctx.getString(R.string.erro_servidor, "HTTP $cod ${u.host}"))
        }
        throw Falha(ctx.getString(R.string.erro_servidor, "redirect"))
    }

    // chama de novo enquanto a internet falha: a espera cresce de 2 a 15 s, e só desiste depois de DESISTE_MIN sem avançar nada
    // (o que já foi baixado fica: o Tentar de novo, ou abrir o app outro dia, continua dali)
    private fun <T> insiste(avanco: () -> Long, faz: () -> T): T {
        var desde = System.currentTimeMillis(); var visto = avanco(); var espera = 2000L
        while (true) {
            try { return faz() } catch (e: IOException) {
                if (semEspaco(e)) throw Falha(ctx.getString(R.string.erro_encheu))
                if (avanco() > visto) { visto = avanco(); desde = System.currentTimeMillis(); espera = 2000L }
                if (System.currentTimeMillis() - desde > DESISTE_MIN * 60_000L) throw Falha(ctx.getString(R.string.erro_rede, e.message ?: e.javaClass.simpleName))
                Estado.aviso = ctx.getString(R.string.esperando_rede)
                Estado.anota("rede: ${e.javaClass.simpleName} ${e.message ?: ""}")
                Thread.sleep(espera); espera = minOf(espera * 2, 15000L)
            }
        }
    }

    private fun semEspaco(e: Throwable?): Boolean = e != null && ((e as? ErrnoException)?.errno == OsConstants.ENOSPC || semEspaco(e.cause))

    // (pede um byte só: sem isso o servidor começa a mandar o arquivo inteiro)
    private fun existe(url: String): Boolean = try { insiste({ 0L }) { abre(url, sonda = true).disconnect() }; true } catch (_: SemArquivo) { false }

    private fun texto(url: String): String = insiste({ 0L }) { abre(url).inputStream.use { it.readBytes().decodeToString() } }.also { Estado.aviso = null }

    // o pedaço já baixado fica em <arquivo>.parte; cada tentativa pede ao servidor só o que falta (Range)
    private fun baixa(url: String, destino: File) {
        val parte = File(destino.path + PARTE)
        insiste({ parte.length() }) {
            val tem = parte.length(); val con = abre(url, tem)
            try {
                val continua = con.responseCode == 206
                if (con.responseCode == 416) {                 // nada a partir dali: ou já está inteiro, ou o pedaço não serve
                    if (con.getHeaderField("Content-Range")?.substringAfter('/')?.toLongOrNull() != tem) { parte.delete(); throw IOException("HTTP 416") }
                    return@insiste
                }
                var lidos = if (continua) tem else 0L          // (um servidor sem Range manda tudo de novo)
                val total = if (con.contentLengthLong > 0) lidos + con.contentLengthLong else -1L
                con.inputStream.use { ent -> FileOutputStream(parte, continua).use { sai ->
                    val buf = ByteArray(1 shl 16)
                    while (true) { val n = ent.read(buf); if (n < 0) break; sai.write(buf, 0, n); lidos += n; Estado.aviso = null
                        if (total > 0) Estado.progresso((100 * lidos / total).toInt(), lidos, total) }
                } }
                if (total > 0 && lidos < total) throw IOException("${lidos shr 20} de ${total shr 20} MB")       // caiu no meio, sem erro
            } finally { con.disconnect() }
        }
        destino.delete()
        if (!parte.renameTo(destino)) throw Falha(ctx.getString(R.string.erro_instalar, destino.name))
    }

    private fun sha256(f: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        FileInputStream(f).use { val buf = ByteArray(1 shl 16); while (true) { val n = it.read(buf); if (n < 0) break; md.update(buf, 0, n) } }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    // o tar.gz com links simbólicos e permissões (o Android não deixa criar hard links nos dados do app: viram cópias)
    private fun extrai(entrada: InputStream, total: Long, destino: File) = try { extraiTudo(entrada, total, destino) }
        catch (e: IOException) { throw if (semEspaco(e)) Falha(ctx.getString(R.string.erro_encheu)) else e }

    private fun extraiTudo(entrada: InputStream, total: Long, destino: File) {
        var lidosArq = 0L
        val contador = object : java.io.FilterInputStream(BufferedInputStream(entrada, 1 shl 16)) {
            override fun read(b: ByteArray, off: Int, len: Int): Int { val n = super.read(b, off, len); if (n > 0) { lidosArq += n
                Estado.progresso((100 * lidosArq / total).toInt()) }; return n }
        }
        val duros = mutableListOf<Pair<File, String>>()
        val raiz = destino.canonicalPath
        TarArchiveInputStream(GzipCompressorInputStream(contador)).use { tar ->
            while (true) {
                val e: TarArchiveEntry = tar.nextEntry ?: break
                val nome = e.name.split('/').filter { it.isNotEmpty() && it != "." }.joinToString("/")
                if (nome.isEmpty()) continue
                val f = File(destino, nome)
                if (!f.canonicalPath.startsWith(raiz) && !e.isSymbolicLink) continue      // nada fora da pasta
                f.parentFile?.mkdirs()
                when {
                    e.isDirectory -> { f.mkdirs(); Os.chmod(f.path, (e.mode and "7777".toInt(8)) or "700".toInt(8)) }
                    e.isSymbolicLink -> { f.delete(); try { Os.symlink(e.linkName, f.path) } catch (_: Exception) { } }
                    e.isLink -> duros += f to e.linkName.split('/').filter { it.isNotEmpty() && it != "." }.joinToString("/")
                    e.isFile -> { f.delete(); f.outputStream().use { tar.copyTo(it, 1 shl 16) }
                        Os.chmod(f.path, (e.mode and "7777".toInt(8)) or "600".toInt(8)) }
                    else -> { }                                                         // dispositivos e fifos: o proot usa os do Android
                }
            }
        }
        for ((f, alvo) in duros) { val o = File(destino, alvo); if (o.isFile) { f.delete(); o.copyTo(f); Os.chmod(f.path, Os.stat(o.path).st_mode and "7777".toInt(8)) } }
    }
}

private const val BASE = "base.bin"            // (não .tar.gz: o empacotador do Android mexe no que termina em .gz)
private const val PARTE = ".parte"
private const val DESISTE_MIN = 10             // min sem internet até mostrar o erro

private const val MARCA = "maisim-base"        // o começo do .maisim-ok de uma base que veio dentro do app

open class Falha(msg: String) : Exception(msg)
class SemArquivo(msg: String) : Falha(msg)     // o servidor respondeu que o arquivo não existe (não é a internet)
