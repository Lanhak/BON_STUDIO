from pathlib import Path
import shutil

root=Path("source")
groq=next(root.rglob("GroqTranslator.java"))
s=groq.read_text()
marker="    public static boolean hasKey(Context c) {"
if marker not in s:
    raise SystemExit("Groq hasKey marker missing")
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
        if (!GroqTranslator.hasKey(context))
            throw new IllegalStateException("Whisper online chưa chạy: chưa lưu Groq API key. Vào Cài đặt → API Groq và nhập key.");
        try {
            return WhisperOnlineEngine.transcribe(context,wav,language,
                (current,total)->android.util.Log.i("BONWhisper","Groq Whisper chunk "+current+"/"+total));
        } catch (Exception ex) {
            throw new IllegalStateException("WHISPER ONLINE THẤT BẠI: "+(ex.getMessage()==null?ex.toString():ex.getMessage()),ex);
        }'''
if old in s:
    s=s.replace(old,new,1)
elif "WhisperOnlineEngine.transcribe(context,wav,language" not in s:
    raise SystemExit("WhisperEngine body marker missing; source has unexpected implementation")
whisper.write_text(s)

engine=whisper.parent
shutil.copyfile(Path(__file__).resolve().parent/"WhisperOnlineEngine.java",engine/"WhisperOnlineEngine.java")

pipeline=next(root.rglob("DubbingPrepPipeline.java"))
s=pipeline.read_text()
old='''        report(progress,"Whisper đang nhận dạng lời thoại (xử lý theo chunk 10 phút)",25);String raw=WhisperEngine.transcribe(context,wav,sourceLanguage,2);'''
new='''        report(progress,"Đang gửi âm thanh lên Groq Whisper online",9);
        String raw=WhisperOnlineEngine.transcribe(context,wav,sourceLanguage,(current,total)->{
            int pct=9+(int)(16.0*current/Math.max(1,total));
            report(progress,"Groq Whisper online · đoạn "+current+"/"+total,pct);
        });'''
if old in s:
    s=s.replace(old,new,1)
elif "Groq Whisper online · đoạn" not in s:
    raise SystemExit("DubbingPrepPipeline Whisper call anchor missing")
pipeline.write_text(s)

main=next(root.rglob("MainActivity.java"))
s=main.read_text()
s=s.replace("Chọn video, nhận dạng lời nói ngoại tuyến và dịch bằng Groq. Kết quả phụ đề được lưu trong Thư viện.",
            "Chọn video, nhận dạng lời thoại trực tuyến bằng Groq Whisper và dịch bằng Groq. Cần có mạng và API key Groq.")
s=s.replace("Ưu tiên Whisper online; tự dự phòng offline",
            "Whisper online qua Groq · cần Internet và API key")
s=s.replace("Video → Whisper online (ưu tiên) / offline (dự phòng) → Gom câu thoại → Groq dịch → SRT",
            "Video → Groq Whisper online → Gom câu thoại → Groq dịch → SRT")
# Online transcription must not be blocked by absence of the optional local Whisper model.
s=s.replace('            if(!ModelInstaller.isWhisperInstalled(this)){toast("Hãy tải model Whisper trong Cài đặt trước.");return;}\n', "")
s=s.replace('Button testKey=button("KIỂM TRA KẾT NỐI GROQ")','Button testKey=button("KIỂM TRA GROQ WHISPER ONLINE")')
s=s.replace('result=GroqTranslator.testConnection(this);','result=com.bon.studio.engine.WhisperOnlineEngine.testConnection(this);')
s=s.replace('GROQ TRANSLATE','GROQ WHISPER ONLINE + TRANSLATE')
main.write_text(s)
print("Applied strict online Whisper, 2-minute chunks, visible chunk progress, dedicated Whisper API test and explicit errors.")
