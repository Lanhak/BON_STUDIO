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
    private const val BASE = "https://huggingface.co/ADPer/nllb-200-distilled-600M-mobile/resolve/$REVISION/"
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
        val total=files.sumOf { it.size }
        var done=0L
        for (spec in files) {
            val target=File(dir,spec.name)
            if (target.isFile && target.length()==spec.size && sha256(target)==spec.sha256) { done+=spec.size; continue }
            if (target.exists()) target.delete()
            val part=File(dir,spec.name+".part")
            var offset=if(part.isFile) part.length() else 0L
            if(offset>spec.size){part.delete();offset=0L}
            var conn: HttpURLConnection?=null
            try {
                conn=(URL(BASE+spec.name).openConnection() as HttpURLConnection).apply {
                    connectTimeout=20000; readTimeout=120000
                    setRequestProperty("User-Agent","BON-STUDIO-Android")
                    if(offset>0L) setRequestProperty("Range","bytes=$offset-")
                }
                val code=conn.responseCode
                val append=if(offset>0L && code==206) true else {
                    if(code!=200) throw IllegalStateException("Download "+spec.name+" HTTP "+code)
                    offset=0L; false
                }
                conn.inputStream.use { input ->
                    FileOutputStream(part,append).use { output ->
                        val buffer=ByteArray(65536)
                        while(true) {
                            val n=input.read(buffer); if(n<0) break
                            if(n==0) continue
                            output.write(buffer,0,n); done+=n
                            if(done%(8L*1024L*1024L)<n) Log.i(TAG,"Downloading NLLB "+(done*100/total).coerceAtMost(100)+"%")
                        }
                        output.fd.sync()
                    }
                }
            } finally { conn?.disconnect() }
            if(part.length()!=spec.size) throw IllegalStateException("Incomplete "+spec.name+": "+part.length()+"/"+spec.size)
            if(sha256(part)!=spec.sha256){part.delete();throw IllegalStateException("SHA-256 mismatch for "+spec.name)}
            if(!part.renameTo(target)) throw IllegalStateException("Cannot finalize "+spec.name)
        }
        if(!isReady(dir)) throw IllegalStateException("NLLB ONNX model files incomplete")
        Log.i(TAG,"NLLB ONNX model downloaded and verified: "+(total/(1024*1024))+" MiB")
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
