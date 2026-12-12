from pathlib import Path
import shutil

root=Path("source")
groq=next(root.rglob("GroqTranslator.java"))
s=groq.read_text()
marker="    public static boolean hasKey(Context c) {"
if marker not in s: raise SystemExit("Groq hasKey marker missing")
if "public static String apiKey(Context c)" not in s:
    s=s.replace(marker,"    public static String apiKey(Context c) throws Exception { return readKey(c); }\n"+marker,1)
groq.write_text(s)

whisper=next(root.rglob("WhisperEngine.java"))
s=whisper.read_text()
old='''        File model = new File(context.getFilesDir(), "models/whisper/ggml-base.bin");
        if (!model.isFile() || model.length() < 100_000_000L)
            throw new IllegalStateException("Chưa cài model Whisper. Mở Cài đặt và tải model trước.");
        if (!wav.isFile()) throw new IllegalArgumentException("Không tìm thấy tệp WAV");
        String result = transcribeNative(model.getAbsolutePath(), wav.getAbsolutePath(), language, threads);
        if (result.startsWith("ERROR|")) throw new IllegalStateException(result.substring(6));
        return result;'''
new='''        if (!wav.isFile()) throw new IllegalArgumentException("Không tìm thấy tệp WAV");
        Exception onlineFailure=null;
        if (GroqTranslator.hasKey(context)) {
            try { return WhisperOnlineEngine.transcribe(context,wav,language); }
            catch (Exception ex) { onlineFailure=ex; android.util.Log.w("BONWhisper","Whisper online failed; switching to offline",ex); }
        }
        File model = new File(context.getFilesDir(), "models/whisper/ggml-base.bin");
        if (!model.isFile() || model.length() < 100_000_000L) {
            if(onlineFailure!=null) throw new IllegalStateException("Whisper online lỗi ("+onlineFailure.getMessage()+") và model offline chưa cài.");
            throw new IllegalStateException("Chưa cài model Whisper. Mở Cài đặt và tải model trước.");
        }
        String result = transcribeNative(model.getAbsolutePath(), wav.getAbsolutePath(), language, threads);
        if (result.startsWith("ERROR|")) throw new IllegalStateException(result.substring(6));
        return result;'''
if old not in s: raise SystemExit("WhisperEngine body marker missing")
whisper.write_text(s.replace(old,new,1))

project=whisper.parents[4]
engine=whisper.parent
shutil.copyfile(Path(__file__).resolve().parent/"WhisperOnlineEngine.java",engine/"WhisperOnlineEngine.java")

main=next(root.rglob("MainActivity.java"))
s=main.read_text()
s=s.replace("Chọn video, nhận dạng lời nói ngoại tuyến và dịch bằng Groq. Kết quả phụ đề được lưu trong Thư viện.","Chọn video, Whisper online qua Groq trước; nếu mạng hoặc hạn mức lỗi sẽ tự chuyển sang Whisper offline. Kết quả được lưu trong Thư viện.",1)
s=s.replace("Whisper.cpp","Whisper online / offline",1)
s=s.replace("Nhận dạng giọng nói trên thiết bị","Ưu tiên Whisper online; tự dự phòng offline",1)
s=s.replace("Nhập API key một lần. Key được mã hóa bằng Android Keystore trên thiết bị.","Nhập Groq API key một lần. Key dùng cho Whisper online và dịch; được mã hóa bằng Android Keystore. Hạn mức miễn phí do Groq quy định.",1)
s=s.replace("Video  →  Whisper  →  Gom câu thoại  →  Groq  →  SRT","Video → Whisper online (ưu tiên) / offline (dự phòng) → Gom câu thoại → Groq dịch → SRT",1)
main.write_text(s)
print("Applied online Whisper with automatic offline fallback.")
