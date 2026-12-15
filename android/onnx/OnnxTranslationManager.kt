package com.bon.studio.engine.onnx

import android.content.Context
import android.util.Log
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/** Offline NLLB translation adapter. Existing Whisper/ASR and TTS are untouched. */
object OnnxTranslationManager {
    private const val TAG = "BON_ONNX_TRANSLATOR"
    private const val REVISION = "c998583de40ac4331dce8e8d7254d4456696133a"
    // Try the community mirror first; fall back to the official Hugging Face host.
    // The mirror is third-party and may be unavailable in some regions/networks.
    private val BASES = listOf(
        "https://hf-mirror.com/ADPer/nllb-200-distilled-600M-mobile/resolve/$REVISION/",
        "https://huggingface.co/ADPer/nllb-200-distilled-600M-mobile/resolve/$REVISION/"
    )
    private val lock = Any()
    @Volatile private var engine: NllbTranslatorEngine? = null
    private data class ModelFile(val name: String, val size: Long, val sha256: String)
    private val files = listOf(
        ModelFile("encoder.onnx",4590467L,"c776129b906fff1a29cddde26d7f6b1980fba3a91da5963ff759e8aba338f192"),
        ModelFile("encoder.bin",155353088L,"17b46e94fb7bf5cce244356d3a45d4d2c99b22791d82d0a9d3bda937406da85b"),
        ModelFile("decoder.onnx",10115640L,"2ff9baa71ae0ff15f848fc71e7e30c2753afffa4c1481cd42e6bca671f76d6bb"),
        ModelFile("decoder.bin",208437248L,"a5a9a6cfcbb7bcccf09bef86ead95ba0e6e6bfb993b005631e4fc57b72e6f053"),
        ModelFile("shared.bin",262354944L,"db4bec614ad38a9aacbb3c5be9e7dffb55630050b9e3994025759c5668bfd60a"),
        ModelFile("tokenizer.json",17331224L,"8ac789ad7dabea44d41537822d48c516ba358374c51813e2cba78c006e150c94")
    )

    @JvmStatic
    fun translateBlocking(context: Context, text: String, sourceLanguage: String, targetLanguage: String): String {
        if (text.isBlank()) return ""
        synchronized(lock) {
            val dir = File(context.filesDir, "models/bon-nllb-onnx")
            if (!isReady(dir)) downloadModel(dir)
            var active = engine
            if (active == null) {
                Log.i(TAG, "Loading local NLLB ONNX sessions")
                active = NllbTranslatorEngine.load(dir, tuning = OrtTuningConfig(intraOpThreads = 2))
                engine = active
                Log.i(TAG, "NLLB ONNX ready; " + active.loadMetrics.totalMs + " ms")
            }
            val src = resolveSource(sourceLanguage, text)
            val tgt = languageCode(targetLanguage)
            Log.i(TAG, "Local ONNX translation " + src + " -> " + tgt + ", chars=" + text.length)
            val result = active.translate(text, src, tgt).trim()
            if (result.isEmpty()) throw IllegalStateException("NLLB ONNX returned an empty translation")
            return result
        }
    }

    private fun languageCode(raw: String): String = when (raw.trim().lowercase()) {
        "zh","zh-cn","zh-hans","chinese" -> "zho_Hans"
        "en","en-us","english" -> "eng_Latn"
        "ja","japanese" -> "jpn_Jpan"
        "ko","ko-kr","korean" -> "kor_Hang"
        "vi","vi-vn","vietnamese" -> "vie_Latn"
        else -> throw IllegalArgumentException("NLLB language is not configured: " + raw)
    }

    private fun resolveSource(raw: String, text: String): String {
        val normalized = raw.trim().lowercase()
        if (normalized.isNotEmpty() && normalized != "auto") return languageCode(normalized)
        var hangul=false; var kana=false; var han=false
        for (ch in text) {
            val cp=ch.code
            if (cp in 0xAC00..0xD7AF || cp in 0x1100..0x11FF) hangul=true
            if (cp in 0x3040..0x30FF) kana=true
            if (cp in 0x3400..0x9FFF) han=true
        }
        return when { hangul -> "kor_Hang"; kana -> "jpn_Jpan"; han -> "zho_Hans"; else -> "eng_Latn" }
    }

    private fun isReady(dir: File): Boolean {
        val marker = File(dir, ".verified")
        return marker.isFile && marker.readText().trim() == REVISION && files.all {
            val f = File(dir, it.name)
            f.isFile && f.length() == it.size
        }
    }

    private fun downloadModel(dir: File) {
        if (!dir.exists() && !dir.mkdirs()) throw IllegalStateException("Cannot create NLLB model folder")
        val total = files.sumOf { it.size }
        var completed = files.filter { spec ->
            val target = File(dir, spec.name)
            target.isFile && target.length() == spec.size && sha256(target) == spec.sha256
        }.sumOf { it.size }

        for (spec in files) {
            val target = File(dir, spec.name)
            if (target.isFile && target.length() == spec.size && sha256(target) == spec.sha256) continue
            if (target.exists()) target.delete()
            val part = File(dir, spec.name + ".part")
            var lastError: Exception? = null
            var verified = false

            // Resume interrupted transfers. Retry transient CDN/network failures without
            // discarding a valid partial file.
            for (attempt in 1..(8 * BASES.size)) {
                val hostIndex = (attempt - 1) % BASES.size
                val hostAttempt = (attempt - 1) / BASES.size + 1
                val downloadBase = BASES[hostIndex]
                var conn: HttpURLConnection? = null
                try {
                    var offset = if (part.isFile) part.length() else 0L
                    if (offset > spec.size) {
                        part.delete()
                        offset = 0L
                    }
                    if (offset == spec.size) {
                        if (sha256(part) == spec.sha256) {
                            if (!part.renameTo(target)) throw IllegalStateException("Cannot finalize " + spec.name)
                            verified = true
                            break
                        } else {
                            part.delete()
                            offset = 0L
                        }
                    }

                    conn = (URL(downloadBase + spec.name).openConnection() as HttpURLConnection).apply {
                        connectTimeout = 30000
                        readTimeout = 60000
                        instanceFollowRedirects = true
                        setRequestProperty("User-Agent", "BON-STUDIO-Android/1.1")
                        setRequestProperty("Accept-Encoding", "identity")
                        if (offset > 0L) setRequestProperty("Range", "bytes=" + offset + "-")
                    }

                    val code = conn.responseCode
                    if (code == 416 && offset == spec.size) {
                        if (sha256(part) == spec.sha256) {
                            if (!part.renameTo(target)) throw IllegalStateException("Cannot finalize " + spec.name)
                            verified = true
                            break
                        }
                        part.delete()
                        throw IllegalStateException("Server rejected resume range for " + spec.name)
                    }

                    val append = when (code) {
                        206 -> {
                            val range = conn.getHeaderField("Content-Range") ?: ""
                            if (offset <= 0L || !range.startsWith("bytes " + offset + "-")) {
                                part.delete()
                                throw IllegalStateException("Invalid Content-Range for " + spec.name + ": " + range)
                            }
                            true
                        }
                        200 -> {
                            // Some mirrors/CDNs ignore Range; restart cleanly to avoid
                            // concatenating a second full response onto a partial file.
                            offset = 0L
                            false
                        }
                        else -> throw IllegalStateException("Download " + spec.name + " HTTP " + code)
                    }

                    conn.inputStream.use { input ->
                        FileOutputStream(part, append).use { output ->
                            val buffer = ByteArray(65536)
                            while (true) {
                                val n = input.read(buffer)
                                if (n < 0) break
                                if (n == 0) continue
                                if (part.length() + n > spec.size) {
                                    throw IllegalStateException("Server sent too much data for " + spec.name)
                                }
                                output.write(buffer, 0, n)
                            }
                            output.fd.sync()
                        }
                    }

                    val actual = part.length()
                    if (actual == spec.size) {
                        val digest = sha256(part)
                        if (digest != spec.sha256) {
                            part.delete()
                            throw IllegalStateException("SHA-256 mismatch for " + spec.name)
                        }
                        if (!part.renameTo(target)) throw IllegalStateException("Cannot finalize " + spec.name)
                        completed += spec.size
                        Log.i(TAG, "Verified " + spec.name + " (" + (completed * 100 / total) + "% total)")
                        verified = true
                        break
                    }

                    if (actual < spec.size) {
                        throw java.io.EOFException("Incomplete " + spec.name + ": " + actual + "/" + spec.size)
                    }
                } catch (e: Exception) {
                    lastError = e
                    Log.w(TAG, "Model download attempt " + hostAttempt + "/8 failed for " + spec.name +
                        " via " + URL(downloadBase).host + ": " + (e.message ?: e.javaClass.simpleName))
                    if (e.message?.contains("SHA-256 mismatch") == true ||
                        e.message?.contains("Server sent too much data") == true) {
                        part.delete()
                    }
                    if (attempt < 8 * BASES.size) {
                        try { Thread.sleep((1000L * attempt).coerceAtMost(8000L)) } catch (_: InterruptedException) {
                            Thread.currentThread().interrupt()
                            throw IllegalStateException("Model download interrupted", e)
                        }
                    }
                } finally {
                    conn?.disconnect()
                }
            }

            if (!verified) {
                throw IllegalStateException(
                    "Unable to download " + spec.name + " after trying mirror and official host (8 attempts each). " +
                    (lastError?.message ?: "Unknown network error")
                )
            }
        }

        if (!files.all { spec ->
                val f = File(dir, spec.name)
                f.isFile && f.length() == spec.size && sha256(f) == spec.sha256
            }) {
            throw IllegalStateException("NLLB ONNX model files incomplete or checksum invalid")
        }
        File(dir, ".verified").writeText(REVISION)
        Log.i(TAG, "NLLB ONNX model downloaded and verified: " + (total / (1024 * 1024)) + " MiB")
    }

    private fun sha256(file: File): String {
        val digest=MessageDigest.getInstance("SHA-256")
        FileInputStream(file).use { input ->
            val buffer=ByteArray(131072)
            while(true){val n=input.read(buffer);if(n<0)break;digest.update(buffer,0,n)}
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }
}
