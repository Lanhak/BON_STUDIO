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

print("TurboScribe is now the primary transcription/translation route; MainActivity no longer gates or invokes Groq. Korva rendering starts from the downloaded translated SRT.")
