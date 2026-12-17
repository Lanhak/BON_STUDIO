from pathlib import Path
import re

root = Path("source")
mains = list(root.rglob("MainActivity.java"))
turbo = list(root.rglob("TurboScribeActivity.java"))
imports = list(root.rglob("TurboScribeImportActivity.java"))
if len(mains) != 1 or len(turbo) != 1 or len(imports) != 1:
    raise SystemExit(f"Expected one MainActivity/TurboScribeActivity/TurboScribeImportActivity; got {len(mains)}/{len(turbo)}/{len(imports)}")

def replace_activity_click(src, anchor, body):
    pos = src.find(anchor)
    if pos < 0:
        raise SystemExit("MainActivity primary action anchor missing")
    start = src.find("start.setOnClickListener(v->{", pos)
    if start < 0:
        raise SystemExit("MainActivity start click listener missing")
    brace = src.find("{", start)
    depth = 0
    end = -1
    for i in range(brace, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0 or src[end:end+2] != ");":
        raise SystemExit("Could not safely locate MainActivity start click listener")
    return src[:start] + body + src[end+2:]

p = mains[0]
s = p.read_text(encoding="utf-8")
s = s.replace("import com.bon.studio.engine.GroqTranslator;\n", "")
s = s.replace("        installTurboScribeShortcut();\n", "")
s = s.replace('''        TextView eyebrow=text("WORKFLOW  ·  WHISPER + GROQ",10,0xFF9EF1D8,true);''',
              '''        TextView eyebrow=text("WORKFLOW  ·  TURBOSCRIBE + KORVA",10,0xFF9EF1D8,true);''')
s = s.replace('''        hero.addView(text("Chọn video, nhận dạng lời thoại trực tuyến bằng Groq Whisper và dịch bằng Groq. Cần có mạng và API key Groq.",13,0xFFD0E2E5,false));''',
              '''        hero.addView(text("Chọn video → xử lý và dịch trên TurboScribe → tải SRT đã dịch → Korva tạo giọng và ghép video. Không cần khóa dịch riêng.",13,0xFFD0E2E5,false));''')
s = s.replace('''        addStatusLine(statusCard,"01","Whisper.cpp","Nhận dạng giọng nói trên thiết bị",ModelInstaller.isWhisperInstalled(this));
        addStatusLine(statusCard,"02","Groq Translate","Dịch hội thoại qua Internet",GroqTranslator.hasKey(this));
        addStatusLine(statusCard,"03","Korva TTS / MP4","Tổng hợp giọng và ghép video",ModelInstaller.isKorvaInstalled(this));''',
              '''        addStatusLine(statusCard,"01","TurboScribe","Nhận dạng và dịch phụ đề trực tuyến",true);
        addStatusLine(statusCard,"02","Korva TTS","Tổng hợp giọng ngoại tuyến",ModelInstaller.isKorvaInstalled(this));
        addStatusLine(statusCard,"03","MP4 Export","Trộn âm thanh và xuất video",ModelInstaller.isKorvaInstalled(this));''')
s = s.replace('''        quick.addView(text("Video  →  Whisper  →  Gom câu thoại  →  Groq  →  SRT",12,TEAL,true),lp(-1,dp(34)));
        quick.addView(text("Quy trình đầy đủ: rà soát bản dịch → Korva TTS → trộn âm thanh gốc → xuất MP4, WAV và SRT.",12,MUTED,false));''',
              '''        quick.addView(text("Video → TurboScribe → SRT đã dịch → Korva → MP4",12,TEAL,true),lp(-1,dp(34)));
        quick.addView(text("TurboScribe xử lý nhận dạng và dịch. BON STUDIO nhận SRT rồi tạo giọng Korva, trộn âm thanh gốc và xuất video.",12,MUTED,false));''')
s = s.replace('''        Button start=button("BẮT ĐẦU LỒNG TIẾNG");c.addView(start,lp(-1,dp(54)));''',
              '''        Button start=button("MỞ TURBOSCRIBE & TIẾP TỤC");c.addView(start,lp(-1,dp(54)));''')
s = replace_activity_click(s, 'Button start=button("MỞ TURBOSCRIBE & TIẾP TỤC")',
'''        start.setOnClickListener(v->{
            if(videoUri==null){toast("Hãy chọn video trước.");return;}
            if(!ModelInstaller.isKorvaInstalled(this)){toast("Hãy tải đủ model Korva trong Cài đặt trước.");return;}
            if(selectedTargets.isEmpty()){toast("Hãy chọn một ngôn ngữ đầu ra.");return;}
            Intent turboIntent=new Intent(this,TurboScribeActivity.class);
            turboIntent.setData(videoUri);
            turboIntent.putExtra("target_language",selectedTargets.get(0));
            turboIntent.putExtra("voice_id",voiceIds[voice.getSelectedItemPosition()]);
            turboIntent.putExtra("original_volume",volume.getProgress()/100f);
            startActivity(turboIntent);
        });''')
s = s.replace('''        c.addView(text("Quy trình: tách âm thanh → Whisper ngoại tuyến → gom câu theo khoảng nghỉ 1,5 giây → Groq dịch theo từng ngôn ngữ đã chọn → Korva tạo từng video riêng → trộn âm thanh gốc → xuất MP4.",11,MUTED,false));''',
              '''        c.addView(text("Quy trình: chọn video → TurboScribe nhận dạng và dịch → tải phụ đề SRT đã dịch → BON STUDIO tự nhập SRT → Korva TTS → trộn âm thanh gốc → xuất MP4. Xử lý từng ngôn ngữ một lần.",11,MUTED,false));''')
# Hide source-language picker; TurboScribe itself controls the spoken language.
a = s.find('        c.addView(text("NGÔN NGỮ LỜI THOẠI GỐC",12,MUTED,true));')
b = s.find('        c.addView(text("NGÔN NGỮ ĐẦU RA · CÓ THỂ CHỌN NHIỀU",12,MUTED,true));', a)
if a >= 0 and b > a:
    s = s[:a] + s[b:]
# Keep the output selector but explain one SRT/target at a time.
s = s.replace('''        c.addView(text("NGÔN NGỮ ĐẦU RA · CÓ THỂ CHỌN NHIỀU",12,MUTED,true));''',
              '''        c.addView(text("NGÔN NGỮ BẢN DỊCH TURBOSCRIBE",12,MUTED,true));''')
s = s.replace('''        Button chooseTargets=button("CHỌN NGÔN NGỮ ĐẦU RA");''',
              '''        Button chooseTargets=button("CHỌN NGÔN NGỮ ĐÍCH");''')
s = s.replace('''        chooseTargets.setOnClickListener(v->new android.app.AlertDialog.Builder(this).setTitle("Chọn một hoặc nhiều ngôn ngữ")''',
              '''        chooseTargets.setOnClickListener(v->new android.app.AlertDialog.Builder(this).setTitle("Chọn ngôn ngữ đích (mỗi lần một ngôn ngữ)")''')
s = s.replace('''        c.addView(text("GIỌNG LỒNG TIẾNG",12,MUTED,true));Spinner voice=new Spinner(this);''',
              '''        c.addView(text("GIỌNG KORVA",12,MUTED,true));Spinner voice=new Spinner(this);''')

# Remove Groq settings card entirely; no Groq key or test should remain in the UI.
a = s.find('        LinearLayout groqCard=card();')
b = s.find('        LinearLayout info=card();', a)
if a >= 0 and b > a:
    s = s[:a] + s[b:]
s = s.replace('''        heading("Cài đặt", "Quản lý model ngoại tuyến và kết nối dịch thuật");''',
              '''        heading("Cài đặt", "Quản lý model Korva và lồng tiếng ngoại tuyến");''')
s = s.replace('''        TextView modelState=text("Whisper: "+(ModelInstaller.isWhisperInstalled(this)?"đã cài":"chưa tải")+"  ·  Korva: "+(ModelInstaller.isKorvaInstalled(this)?"đã tải":"chưa tải/kiểm chứng"),14,Color.WHITE,true);''',
              '''        TextView modelState=text("Korva: "+(ModelInstaller.isKorvaInstalled(this)?"đã tải":"chưa tải/kiểm chứng"),14,Color.WHITE,true);''')
s = s.replace('''modelState.setText("Whisper: đã cài  ·  Korva: đã tải đủ các tệp model");''',
              '''modelState.setText("Korva: đã tải đủ các tệp model");''')
s = s.replace('''        info.addView(text("Pipeline source: giải mã video → Whisper → Groq → chỉnh sửa bản dịch → Korva TTS → trộn audio → AAC/MP4.\\n\\nHãy thử tạo WAV Korva trước. Khả năng chạy ONNX và codec video phụ thuộc model đã tải và thiết bị Android.",12,MUTED,false));''',
              '''        info.addView(text("Pipeline: TurboScribe xử lý nhận dạng và dịch → nhập SRT đã dịch → Korva TTS → trộn âm thanh gốc → AAC/MP4. TurboScribe cần Internet; Korva chạy trên thiết bị sau khi tải model.",12,MUTED,false));''')
s = s.replace('''"Groq dịch từng đoạn"''','''"TurboScribe nhận dạng và dịch"''')
s = s.replace('''"Dịch lần lượt từng đoạn, cập nhật % theo số đoạn"''','''"Hoàn tất bản chép và dịch phụ đề trên TurboScribe"''')
# Repair dashboard/settings labels without changing Java identifiers.
s = re.sub(r'\.setMessage\("BON STUDIO cần tải model .*?"\)',
    '        .setMessage("BON STUDIO cần tải model Korva về máy. TurboScribe cần Internet để nhận dạng và dịch; Korva chạy ngoại tuyến sau khi tải model")',
    s, count=1)
s = re.sub(r'        hero\.addView\(text\("Chọn video,.*?\n',
    '        hero.addView(text("Chọn video → nhận dạng và dịch trên TurboScribe → tải SRT đã dịch → Korva tạo giọng và ghép video. Không cần API key dịch riêng.",13,0xFFD0E2E5,false));\n',
    s, count=1)
s = re.sub(r'        addStatusLine\(statusCard,"01".*?\n        addStatusLine\(statusCard,"03".*?;\n',
    '        addStatusLine(statusCard,"01","TurboScribe","Nhận dạng và dịch phụ đề trực tuyến",true);\n        addStatusLine(statusCard,"02","Korva TTS","Tổng hợp giọng ngoại tuyến",ModelInstaller.isKorvaInstalled(this));\n        addStatusLine(statusCard,"03","MP4 Export","Trộn âm thanh và xuất video",ModelInstaller.isKorvaInstalled(this));\n',
    s, count=1, flags=re.S)
s = re.sub(r'        quick\.addView\(text\("Video  →.*?\n        quick\.addView\(text\("Quy trình đầy đủ:.*?\n',
    '        quick.addView(text("Video → TurboScribe → SRT đã dịch → Korva → MP4",12,TEAL,true),lp(-1,dp(34)));\n        quick.addView(text("TurboScribe xử lý nhận dạng và dịch. BON STUDIO nhận SRT rồi tạo giọng Korva, trộn âm thanh gốc và xuất video.",12,MUTED,false));\n',
    s, count=1, flags=re.S)
s = s.replace('TextView modelState=text("TurboScribe: "+(ModelInstaller.isTurboScribeInstalled(this)?"đã cài":"chưa tải")+"  ·  Korva: "+(ModelInstaller.isKorvaInstalled(this)?"đã tải":"chưa tải/kiểm chứng"),14,Color.WHITE,true);',
              'TextView modelState=text("Korva: "+(ModelInstaller.isKorvaInstalled(this)?"đã tải":"chưa tải/kiểm chứng"),14,Color.WHITE,true);')
s = re.sub(r'TextView modelState=text\("Whisper: .*?Color\.WHITE,true\);',
    'TextView modelState=text("Korva: "+(ModelInstaller.isKorvaInstalled(this)?"đã tải":"chưa tải/kiểm chứng"),14,Color.WHITE,true);',
    s, count=1)
s = s.replace('modelState.setText("Whisper: đã cài  ·  Korva: đã tải đủ các tệp model");',
              'modelState.setText("Korva: đã tải đủ các tệp model");')
s = s.replace('modelState.setText("TurboScribe: đã cài  ·  Korva: đã tải đủ các tệp model");',
              'modelState.setText("Korva: đã tải đủ các tệp model");')
s = re.sub(r'        info\.addView\(text\("Pipeline source:.*?false\)\);',
    '        info.addView(text("Pipeline: TurboScribe nhận dạng và dịch → nhập SRT đã dịch → Korva TTS → trộn âm thanh gốc → AAC/MP4. TurboScribe cần Internet; Korva chạy trên thiết bị sau khi tải model.",12,MUTED,false));',
    s, count=1)
s = s.replace('if(s.contains("groq whisper online"))','if(s.contains("turboscribe nhận dạng"))')
s = s.replace('if(s.contains("whisper"))','if(s.contains("turboscribe"))')
s = s.replace('if(s.contains("groq dịch đoạn"))','if(s.contains("turboscribe dịch đoạn"))')
s = s.replace('if "GroqTranslator" in s or "Groq dịch" in s or "WHISPER + GROQ" in s:',
              'if "Groq" in s or "GroqTranslator" in s or "TurboScribeTranslator" in s or "isTurboScribeInstalled" in s or "isWhisperInstalled" in s:')

s = s.replace("Whisper nhận dạng lời thoại", "TurboScribe nhận dạng lời thoại")
s = s.replace("groq whisper online", "turboscribe nhận dạng")
s = s.replace("groq dịch đoạn", "turboscribe dịch đoạn")
s = re.sub(r'        c\.addView\(text\("Quy trình:.*?\n',
    '        c.addView(text("Quy trình: chọn video → TurboScribe nhận dạng và dịch → tải SRT đã dịch → Korva TTS → trộn âm thanh gốc → xuất MP4.",11,MUTED,false));\n',
    s, count=1)
legacy = [line for line in s.splitlines() if "Groq" in line or "groq" in line or "Whisper" in line or "whisper" in line]
if legacy:
    print("Legacy labels or identifiers remain:")
    print("\n".join(legacy))
    raise SystemExit("Legacy Groq/Whisper references remain in MainActivity after primary migration")
p.write_text(s, encoding="utf-8")

# Carry the selected source video and user choices through TurboScribe WebView -> SRT import.
p = turbo[0]
s = p.read_text(encoding="utf-8")
if "private Uri sourceVideoUri;" not in s:
    raise SystemExit("TurboScribeActivity sourceVideoUri field missing; auto-import patch did not run")
if "private String targetLanguage" not in s:
    s = s.replace("    private Uri sourceVideoUri;", """    private Uri sourceVideoUri;
    private String targetLanguage = "vi";
    private String voiceId = "phuong_linh";
    private float originalVolume = 0.20f;""", 1)
if "sourceVideoUri=getIntent().getData();" not in s:
    s = s.replace("        super.onCreate(state);", """        super.onCreate(state);
        sourceVideoUri=getIntent().getData();
        targetLanguage=getIntent().getStringExtra("target_language")==null?"vi":getIntent().getStringExtra("target_language");
        voiceId=getIntent().getStringExtra("voice_id")==null?"phuong_linh":getIntent().getStringExtra("voice_id");
        originalVolume=getIntent().getFloatExtra("original_volume",0.20f);""", 1)
s = s.replace("Đăng nhập nếu cần → Upload Files → chọn video → Transcribe → Translate sang Tiếng Việt. Khi xong, bấm Download SRT; BON STUDIO sẽ tự nhận SRT và bắt đầu lồng tiếng Korva.",
              "Tải video đã chọn lên TurboScribe → Transcribe → Translate sang ngôn ngữ đích → Download SRT. BON STUDIO tự nhận SRT và chuyển sang lồng tiếng Korva.")
s = s.replace('''                next.putExtra("subtitle_uri", subtitle.toString());''',
              '''                next.putExtra("subtitle_uri", subtitle.toString());
                next.putExtra("target_language", targetLanguage);
                next.putExtra("voice_id", voiceId);
                next.putExtra("original_volume", originalVolume);''')
if 'next.putExtra("target_language", targetLanguage);' not in s:
    raise SystemExit("Could not pass target language/voice settings to SRT importer")
p.write_text(s, encoding="utf-8")

# Preselect the target language and Korva voice in the import screen.
p = imports[0]
s = p.read_text(encoding="utf-8")
s = s.replace('''File outDir=getExternalFilesDir(Environment.DIRECTORY_MOVIES);
                if(outDir==null) outDir=new File(getFilesDir(),"Movies");''',
              '''File baseDir=getExternalFilesDir(Environment.DIRECTORY_MOVIES);
                if(baseDir==null) baseDir=getFilesDir();
                File outDir=new File(baseDir,"BON_STUDIO");''')

s = s.replace('''        language.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,langNames));
        root.addView(language''',
              '''        language.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,langNames));
        String requestedLanguage=getIntent().getStringExtra("target_language");
        if(requestedLanguage!=null) for(int i=0;i<langs.length;i++) if(langs[i].equals(requestedLanguage)) language.setSelection(i);
        root.addView(language''')
s = s.replace('''        voice.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,voiceNames));
        root.addView(voice''',
              '''        voice.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,voiceNames));
        String requestedVoice=getIntent().getStringExtra("voice_id");
        if(requestedVoice!=null) for(int i=0;i<voiceIds.length;i++) if(voiceIds[i].equals(requestedVoice)) voice.setSelection(i);
        root.addView(voice''')
s = s.replace('''                    (stage,pct)->update(stage,35+(int)(pct*0.60))
                );''',
              '''                    (stage,pct)->update(stage,35+(int)(pct*0.60))
                );''')
s = s.replace('''                    this,videoUri,prep,voiceId,0.20f,lang,''',
              '''                    this,videoUri,prep,voiceId,getIntent().getFloatExtra("original_volume",0.20f),lang,''')
p.write_text(s, encoding="utf-8")


# Remove the dormant Groq/Whisper pipeline so it is not shipped in the APK.
engine_files = {p.name: p for p in root.rglob("DubbingPrepPipeline.java")}
if len(engine_files) != 1:
    raise SystemExit("Expected one DubbingPrepPipeline.java for legacy engine cleanup")
engine_dir = next(iter(engine_files.values())).parent

prep_file = engine_dir / "DubbingPrepPipeline.java"
prep_source = prep_file.read_text(encoding="utf-8")
prep_start = prep_source.find("    public static Result prepare(")
prep_end = prep_source.find("    public static Result fromExternalSrt(", prep_start)
if prep_start < 0 or prep_end < 0:
    raise SystemExit("Could not isolate legacy Groq preparation methods safely")
prep_source = prep_source[:prep_start] + "    private static void report(Progress p,String stage,int percent){if(p!=null)p.onProgress(stage,percent);}\n\n" + prep_source[prep_end:]
prep_source = prep_source.replace("/** Preparation stages: Android decode -> Whisper -> silence grouping -> Groq -> editable SRT. */",
                                  "/** Imports TurboScribe-translated SRT and prepares the timeline for Korva rendering. */")
prep_file.write_text(prep_source, encoding="utf-8")

for legacy_name in ("GroqTranslator.java", "WhisperOnlineEngine.java", "WhisperEngine.java"):
    legacy_file = engine_dir / legacy_name
    if legacy_file.exists():
        legacy_file.unlink()

# Preserve the complete final Korva line: let the audio tail continue after the
# final video frame instead of forcing speech into the remaining source duration.
render_files = list(root.rglob("DubbingRenderPipeline.java"))
mixer_files = list(root.rglob("DubbingAudioMixer.java"))
if len(render_files) != 1 or len(mixer_files) != 1:
    raise SystemExit("Expected one dubbing render pipeline and mixer")
render_file = render_files[0]
render_source = render_file.read_text(encoding="utf-8")
old_start = """                long start=Math.max(0,first.startMs);
                StringBuilder spoken=new StringBuilder(first.translatedText.trim());"""
new_start = """                long start=Math.max(0,first.startMs);
                // The final line may legitimately finish after the video picture.
                // Keep it whole and place it after the preceding voice if necessary.
                if(i==prep.segments.size()-1 && !voiceFiles.isEmpty()) {
                    int prev=voiceFiles.size()-1;
                    long previousEnd=timeline.get(prev).startMs+wavDurationMs(voiceFiles.get(prev));
                    start=Math.max(start,previousEnd+SAFETY_GAP_MS);
                }
                StringBuilder spoken=new StringBuilder(first.translatedText.trim());"""
if old_start not in render_source:
    raise SystemExit("Could not locate render start block for safe final-line scheduling")
render_source = render_source.replace(old_start, new_start, 1)
old_window = """                    long nextStart=(last+1<prep.segments.size())
                            ? Math.max(start,prep.segments.get(last+1).startMs)
                            : sourceDurationMs;
                    long boundary=Math.min(sourceDurationMs,Math.max(start,nextStart-SAFETY_GAP_MS));
                    long availableMs=boundary-start;"""
new_window = """                    boolean finalLine=(last+1>=prep.segments.size());
                    long nextStart=finalLine ? sourceDurationMs
                            : Math.max(start,prep.segments.get(last+1).startMs);
                    long boundary=Math.min(sourceDurationMs,Math.max(start,nextStart-SAFETY_GAP_MS));
                    // No artificial duration limit for the final line; the mixer extends
                    // the audio track while the MP4 holds its last video frame.
                    long availableMs=finalLine ? Long.MAX_VALUE/4 : boundary-start;"""
if old_window not in render_source:
    raise SystemExit("Could not locate render timing window")
render_source = render_source.replace(old_window, new_window, 1)
render_file.write_text(render_source, encoding="utf-8")

mixer_file = mixer_files[0]
mixer_source = mixer_file.read_text(encoding="utf-8")
old_samples = """            long sourceSamples=Math.max(1,Math.round(src.samples()*(double)OUTPUT_RATE/src.sampleRate));
            long bytes=sourceSamples*2L;"""
new_samples = """            long sourceSamples=Math.max(1,Math.round(src.samples()*(double)OUTPUT_RATE/src.sampleRate));
            long outputSamples=sourceSamples;
            // Extend only as far as needed to retain every complete dubbed line.
            for(int k=0;k<segments.size();k++) {
                try(PcmWav voice=new PcmWav(voiceWavs.get(k))) {
                    long start=Math.max(0,segments.get(k).startMs)*OUTPUT_RATE/1000L;
                    outputSamples=Math.max(outputSamples,start+voice.samples());
                }
            }
            long bytes=outputSamples*2L;"""
if old_samples not in mixer_source:
    raise SystemExit("Could not locate mixer output sizing")
mixer_source = mixer_source.replace(old_samples, new_samples, 1)
mixer_source = mixer_source.replace("for(long base=0;base<sourceSamples;base+=block)", "for(long base=0;base<outputSamples;base+=block)", 1)
mixer_source = mixer_source.replace("int n=(int)Math.min(block,sourceSamples-base);", "int n=(int)Math.min(block,outputSamples-base);", 1)
mixer_source = mixer_source.replace("if(a<src.samples()) {", "if(a<src.samples()) {", 1)
old_clip = """                    long count=voice.samples();
                    long available=Math.max(0,sourceSamples-start);
                    if(count>available)
                        throw new IOException("Giọng đọc đoạn "+(k+1)+" vượt thời lượng video; từ chối cắt cụt âm thanh.");"""
new_clip = """                    long count=voice.samples();
                    long available=Math.max(0,outputSamples-start);
                    if(count>available)
                        throw new IOException("Không đủ vùng âm thanh để giữ trọn lời thoại đoạn "+(k+1)+".");"""
if old_clip not in mixer_source:
    raise SystemExit("Could not locate mixer clipping guard")
mixer_source = mixer_source.replace(old_clip, new_clip, 1)
mixer_file.write_text(mixer_source, encoding="utf-8")

# The SRT timeline no longer needs the old Whisper-output parser.
dialogue_files = list(root.rglob("DialogueSegmenter.java"))
if len(dialogue_files) != 1:
    raise SystemExit("Expected one DialogueSegmenter.java")
dialogue_file = dialogue_files[0]
dialogue_source = dialogue_file.read_text(encoding="utf-8")
dialogue_source = dialogue_source.replace("/** Parses Whisper JNI rows and joins nearby utterances into natural dubbing blocks. */",
                                          "/** Dialogue timeline entries used by translated SRT and Korva rendering. */")
dialogue_source = dialogue_source.replace("    public static final long DEFAULT_SILENCE_GAP_MS = 800L;\n", "")
parse_start = dialogue_source.find("    /** JNI format:")
parse_end = dialogue_source.find("    public static String toSrt(", parse_start)
if parse_start >= 0 and parse_end > parse_start:
    dialogue_source = dialogue_source[:parse_start] + dialogue_source[parse_end:]
dialogue_file.write_text(dialogue_source, encoding="utf-8")

# Korva is the only model this TurboScribe-first app needs to download.
model_files = list(root.rglob("ModelInstaller.java"))
if len(model_files) != 1:
    raise SystemExit("Expected one ModelInstaller.java")
model_file = model_files[0]
model_source = model_file.read_text(encoding="utf-8")
model_source = re.sub(r'    private static final String WHISPER=.*?;\n', '', model_source, count=1)
is_whisper_start = model_source.find("    public static boolean isWhisperInstalled(")
is_korva_start = model_source.find("    public static boolean isKorvaInstalled(", is_whisper_start)
if is_whisper_start >= 0 and is_korva_start > is_whisper_start:
    model_source = model_source[:is_whisper_start] + model_source[is_korva_start:]
model_source = model_source.replace("return isWhisperInstalled(c) && isKorvaInstalled(c);", "return isKorvaInstalled(c);")
model_source = model_source.replace('File whisper=new File(root,"whisper"); File korva=new File(root,"korva");',
                                    'File korva=new File(root,"korva");')
model_source = model_source.replace("whisper.mkdirs(); onnx.mkdirs(); voices.mkdirs();", "onnx.mkdirs(); voices.mkdirs();")
model_source = re.sub(r'\s*download\(WHISPER,new File\(whisper,"ggml-base.bin"\).*?;\n', '\n', model_source, count=1)
model_source = model_source.replace('target.getName().equals("ggml-base.bin")?100_000_000L:', '')
model_file.write_text(model_source, encoding="utf-8")

# Remove leftover wording in the TurboScribe import screen.
s = imports[0].read_text(encoding="utf-8")
s = s.replace("Không chạy dịch Groq lần nữa.", "Không gọi thêm dịch vụ dịch ngoài TurboScribe.")
imports[0].write_text(s, encoding="utf-8")

# The obsolete native Whisper library is not used by the new flow.
for native_file in root.rglob("*whisper*.so"):
    try:
        native_file.unlink()
    except OSError:
        pass

legacy_java = []
for java_file in root.rglob("*.java"):
    content = java_file.read_text(encoding="utf-8", errors="ignore")
    for line in content.splitlines():
        if "Groq" in line or "groq" in line or "Whisper" in line or "whisper" in line:
            legacy_java.append(f"{java_file}: {line.strip()}")
if legacy_java:
    print("Legacy Groq/Whisper Java references remain:")
    print("\n".join(legacy_java[:40]))
    raise SystemExit("Legacy Groq/Whisper code remains after cleanup")

print("Removed GroqTranslator, WhisperOnlineEngine, WhisperEngine and the obsolete Whisper downloader. TurboScribe SRT is the only transcription/translation input.")

print("TurboScribe is now the primary transcription/translation route; MainActivity no longer gates or invokes Groq. Korva rendering starts from the downloaded translated SRT.")
