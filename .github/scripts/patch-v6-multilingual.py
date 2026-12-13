from pathlib import Path
import re

root = Path("source")
main = next(root.rglob("MainActivity.java"))
prep = next(root.rglob("DubbingPrepPipeline.java"))
groq = next(root.rglob("GroqTranslator.java"))

# Groq target-language support.
s = groq.read_text()
# Reduce reserved completion tokens to lower TPM pressure.
old_token_line = 'body.put("max_completion_tokens",2048);'
if old_token_line not in s: raise SystemExit("Không tìm thấy giới hạn token gốc; dừng để tránh build sai")
# GPT-OSS needs room for its internal reasoning tokens; 256 can leave message.content empty.
s = s.replace(old_token_line,'body.put("max_completion_tokens",512);body.put("reasoning_effort","low");',1)
if 'body.put("max_completion_tokens",2048);' in s: raise SystemExit("Vẫn còn giới hạn token 2048")

s = s.replace('    private GroqTranslator() {}','    private GroqTranslator() {}\n    private static final ThreadLocal<Integer> RATE_RETRIES=new ThreadLocal<Integer>() { @Override protected Integer initialValue() { return 0; } };\n    private static long LAST_REQUEST_AT=0L;\n    private static synchronized void paceRequests() throws InterruptedException { long wait=6000L-(System.currentTimeMillis()-LAST_REQUEST_AT); if(wait>0) Thread.sleep(wait); LAST_REQUEST_AT=System.currentTimeMillis(); }',1)
old_http = '''String response=bytes.toString("UTF-8");con.disconnect();if(code<200||code>=300)throw new IOException("Groq HTTP "+code+": "+response);
        return new JSONObject(response).getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content").trim();'''
new_http = '''String response=bytes.toString("UTF-8");String retryAfterHeader=con.getHeaderField("Retry-After");con.disconnect();
        if(code==429) {
            int attempt=RATE_RETRIES.get();
            if(attempt>=6){RATE_RETRIES.set(0);throw new IOException("Groq HTTP 429 sau 7 lần thử: "+response);}
            long waitMs=0;
            if(retryAfterHeader!=null)try{waitMs=(long)(Double.parseDouble(retryAfterHeader.trim())*1000)+500;}catch(Exception ignored){}
            java.util.regex.Matcher retry=java.util.regex.Pattern.compile("try again in ([0-9]+(?:\\\\.[0-9]+)?)s",java.util.regex.Pattern.CASE_INSENSITIVE).matcher(response);
            if(waitMs<=0 && retry.find())try{waitMs=(long)(Double.parseDouble(retry.group(1))*1000)+500;}catch(Exception ignored){}
            if(waitMs<=0)waitMs=20000;
            waitMs=Math.max(1000,Math.min(120000,waitMs));
            RATE_RETRIES.set(attempt+1);
            try{Thread.sleep(waitMs);}catch(InterruptedException ie){RATE_RETRIES.set(0);Thread.currentThread().interrupt();throw new IOException("Đã hủy khi chờ Groq giới hạn tốc độ.",ie);}
            return translate(c,text,sourceLanguage,targetLanguage);
        }
        if(code<200||code>=300){RATE_RETRIES.set(0);throw new IOException("Groq HTTP "+code+": "+response);}
        RATE_RETRIES.set(0);
        return new JSONObject(response).getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content").trim();'''
if old_http not in s: raise SystemExit("Groq HTTP response block marker missing")
s = s.replace(old_http,new_http,1)
s = s.replace('        HttpURLConnection con=(HttpURLConnection)new URL("https://api.groq.com/openai/v1/chat/completions").openConnection();', '        try{paceRequests();}catch(InterruptedException ie){Thread.currentThread().interrupt();throw new IOException("Đã hủy khi chờ lượt gửi Groq.",ie);}\n        HttpURLConnection con=(HttpURLConnection)new URL("https://api.groq.com/openai/v1/chat/completions").openConnection();',1)
old = '''    public static String translateLong(Context c,String text,String sourceLanguage) throws Exception {
        if(text==null || text.trim().isEmpty()) return "";'''
new = '''    public static String translateLong(Context c,String text,String sourceLanguage) throws Exception {
        return translateLong(c,text,sourceLanguage,"vi");
    }
    public static String translateLong(Context c,String text,String sourceLanguage,String targetLanguage) throws Exception {
        if(text==null || text.trim().isEmpty()) return "";'''
if old not in s: raise SystemExit("translateLong marker missing")
s = s.replace(old,new,1)
s = s.replace('translated.append(translate(c,chunk,sourceLanguage));','translated.append(translate(c,chunk,sourceLanguage,targetLanguage));',1)
old = '''    public static String translate(Context c,String text,String sourceLanguage) throws Exception {
        JSONObject body=new JSONObject();'''
new = '''    public static String translate(Context c,String text,String sourceLanguage) throws Exception {
        return translate(c,text,sourceLanguage,"vi");
    }
    public static String translate(Context c,String text,String sourceLanguage,String targetLanguage) throws Exception {
        JSONObject body=new JSONObject();'''
if old not in s: raise SystemExit("translate marker missing")
s = s.replace(old,new,1)
old = 'messages.put(new JSONObject().put("role","system").put("content","Bạn là biên dịch viên phim. Dịch lời thoại sang tiếng Việt tự nhiên, giữ nguyên ý nghĩa, sắc thái, xưng hô. Chỉ trả về bản dịch, không giải thích."));'
new = 'messages.put(new JSONObject().put("role","system").put("content","Bạn là biên dịch viên phim. Dịch lời thoại sang ngôn ngữ đích có mã "+targetLanguage+" một cách tự nhiên, giữ nguyên ý nghĩa, sắc thái và xưng hô. Chỉ trả về bản dịch, không giải thích."));'
if old not in s: raise SystemExit("Groq system prompt marker missing")
s = s.replace(old,new,1)
groq.write_text(s)

# Single ASR pass, then translate into every selected target language.
s = prep.read_text()
insert = '''
    public static java.util.List<Result> prepareMultiple(Context context,Uri video,String sourceLanguage,java.util.List<String> targetLanguages,Progress progress)throws Exception {
        if(targetLanguages==null||targetLanguages.isEmpty()) throw new IOException("Hãy chọn ít nhất một ngôn ngữ đầu ra");
        File base=new File(context.getFilesDir(),"work/"+System.currentTimeMillis());
        if(!base.mkdirs()&&!base.isDirectory()) throw new IOException("Không tạo được thư mục xử lý");
        File wav=new File(base,"source_16k_mono.wav");
        report(progress,"Đang tách âm thanh từ video",8); AndroidAudioDecoder.decodeToWav(context,video,wav);
        report(progress,"Whisper đang nhận dạng lời thoại (chỉ một lần)",25);
        String raw=WhisperEngine.transcribe(context,wav,sourceLanguage,2);
        List<DialogueSegmenter.Segment> original=splitIntoSentences(DialogueSegmenter.mergeBySilence(DialogueSegmenter.parseWhisper(raw)));
        if(original.isEmpty()) throw new IOException("Whisper không nhận dạng được lời thoại trong video");
        File src=new File(base,"source.srt"); writeUtf8(src,DialogueSegmenter.toSrt(original,false));
        java.util.ArrayList<Result> results=new java.util.ArrayList<>();
        for(int k=0;k<targetLanguages.size();k++) {
            String target=targetLanguages.get(k);
            java.util.ArrayList<DialogueSegmenter.Segment> translated=new java.util.ArrayList<>();
            int segmentIndex=0;
            for(DialogueSegmenter.Segment seg:original) {
                segmentIndex++;
                String sourceText=seg.sourceText==null?"":seg.sourceText.trim();
                if(sourceText.isEmpty()) continue;
                DialogueSegmenter.Segment copy=new DialogueSegmenter.Segment(seg.startMs,seg.endMs,sourceText);
                String translatedText=null;
                Exception lastTranslationError=null;
                for(int attempt=1;attempt<=8;attempt++) {
                    try {
                        translatedText=GroqTranslator.translateLong(context,sourceText,sourceLanguage,target);
                        if(translatedText!=null&&!translatedText.trim().isEmpty()) break;
                        lastTranslationError=new IOException("Groq trả về bản dịch rỗng");
                    } catch(Exception ex) {
                        lastTranslationError=ex;
                        String errorText=ex.getMessage()==null?"":ex.getMessage();
                        if(errorText.contains("Groq HTTP 429")) {
                            long waitMs=20000L;
                            java.util.regex.Matcher rate=java.util.regex.Pattern.compile("try again in ([0-9]+(?:\\\\.[0-9]+)?)s",java.util.regex.Pattern.CASE_INSENSITIVE).matcher(errorText);
                            if(rate.find()) try { waitMs=(long)(Double.parseDouble(rate.group(1))*1000)+1500L; } catch(Exception ignored) {}
                            waitMs=Math.max(3000L,Math.min(120000L,waitMs));
                            report(progress,"Groq giới hạn TPM · chờ "+(waitMs/1000)+" giây rồi thử lại đoạn "+segmentIndex+"/"+original.size(),25+(int)(60.0*(k+(segmentIndex/(double)original.size()))/targetLanguages.size()));
                            try { Thread.sleep(waitMs); } catch(InterruptedException ie) { Thread.currentThread().interrupt(); throw new IOException("Đã hủy khi chờ Groq hết giới hạn TPM",ie); }
                        } else if(attempt<8) {
                            try { Thread.sleep(Math.min(8000L,1000L*attempt)); } catch(InterruptedException ie) { Thread.currentThread().interrupt(); throw new IOException("Đã hủy khi chờ dịch lại",ie); }
                        }
                    }
                }
                if(translatedText==null||translatedText.trim().isEmpty()) {
                    String reason=lastTranslationError==null?"phản hồi rỗng":lastTranslationError.getMessage();
                    throw new IOException("Không có bản dịch cho ngôn ngữ "+target+" ở đoạn "+segmentIndex+"/"+original.size()+" sau 8 lần thử: "+reason,lastTranslationError);
                }
                copy.translatedText=translatedText.trim();
                translated.add(copy);
                int overall=25+(int)(60.0*(k+(segmentIndex/(double)original.size()))/targetLanguages.size());
                report(progress,"Đang dịch "+target+" · đoạn "+segmentIndex+"/"+original.size(),overall);
            }
            if(translated.size()!=original.size()) throw new IOException("Thiếu bản dịch "+target+": "+translated.size()+"/"+original.size()+" đoạn");
            File langDir=new File(base,target); if(!langDir.mkdirs()&&!langDir.isDirectory()) throw new IOException("Không tạo được thư mục cho "+target);
            File targetSrt=new File(langDir,"translated_"+target+".srt");
            writeUtf8(targetSrt,DialogueSegmenter.toSrt(translated,true));
            results.add(new Result(wav,src,targetSrt,translated.size(),translated,langDir));
            report(progress,"Đã dịch "+target+" ("+(k+1)+"/"+targetLanguages.size()+")",25+(int)(65.0*(k+1)/targetLanguages.size()));
        }
        return results;
    }
    private static java.util.List<DialogueSegmenter.Segment> splitIntoSentences(java.util.List<DialogueSegmenter.Segment> input) {
        java.util.ArrayList<DialogueSegmenter.Segment> out=new java.util.ArrayList<>();
        java.util.regex.Pattern sentencePattern=java.util.regex.Pattern.compile("[^.!?。！？]+[.!?。！？]*|[.!?。！？]+");
        for(DialogueSegmenter.Segment seg:input) {
            String source=seg.sourceText==null?"":seg.sourceText.trim();
            if(source.isEmpty()) continue;
            java.util.ArrayList<String> sentences=new java.util.ArrayList<>();
            java.util.regex.Matcher matcher=sentencePattern.matcher(source);
            while(matcher.find()) {
                String sentence=matcher.group().trim();
                if(sentence.isEmpty()) continue;
                sentences.addAll(splitTextSafe(sentence));
            }
            if(sentences.isEmpty()) sentences.addAll(splitTextSafe(source));
            int total=0; for(String sentence:sentences) total+=Math.max(1,sentence.length());
            long duration=Math.max(0,seg.endMs-seg.startMs), cursor=seg.startMs;
            int used=0;
            for(int i=0;i<sentences.size();i++) {
                int weight=Math.max(1,sentences.get(i).length());
                used+=weight;
                long end=(i==sentences.size()-1)?seg.endMs:seg.startMs+(duration*used/total);
                DialogueSegmenter.Segment piece=new DialogueSegmenter.Segment(cursor,end,sentences.get(i));
                out.add(piece); cursor=end;
            }
        }
        return out;
    }
    private static java.util.List<String> splitTextSafe(String text) {
        java.util.ArrayList<String> chunks=new java.util.ArrayList<>();
        if(text==null) return chunks;
        int start=0;
        while(start<text.length()) {
            while(start<text.length() && Character.isWhitespace(text.charAt(start))) start++;
            if(start>=text.length()) break;
            int end=Math.min(start+160,text.length());
            if(end<text.length() && end>start && Character.isHighSurrogate(text.charAt(end-1))) end--;
            if(end<text.length()) {
                int min=start+80, cut=-1;
                for(int i=end-1;i>=min;i--) {
                    char ch=text.charAt(i);
                    if(Character.isWhitespace(ch) || "，。！？；、,.!?;:".indexOf(ch)>=0) { cut=i+1; break; }
                }
                if(cut>start) end=cut;
            }
            String piece=text.substring(start,end).trim();
            if(!piece.isEmpty()) chunks.add(piece);
            start=end;
        }
        return chunks;
    }


'''
marker = '    private static void writeUtf8(File f,String value)throws IOException'
if marker not in s: raise SystemExit("prep insertion marker missing")
s = s.replace(marker,insert+'\n'+marker,1)
prep.write_text(s)

# Pass the selected language tag into Supertonic/Korva text normalization.
tts = next(root.rglob("KorvaTtsEngine.java"))
s = tts.read_text()
old = """    public void synthesizeToWav(String text,File output,float speed,int steps) throws Exception {
        if(text==null||text.trim().isEmpty())throw new IllegalArgumentException("Không có nội dung để đọc");"""
new = """    public void synthesizeToWav(String text,File output,float speed,int steps) throws Exception {
        synthesizeToWav(text,output,speed,steps,"vi");
    }
    public void synthesizeToWav(String text,File output,float speed,int steps,String language) throws Exception {
        if(text==null||text.trim().isEmpty())throw new IllegalArgumentException("Không có nội dung để đọc");
        if(language==null||!java.util.Arrays.asList("vi","en","ko","es","pt","fr").contains(language)) throw new IllegalArgumentException("Ngôn ngữ Korva chưa được hỗ trợ: "+language);"""
if old not in s: raise SystemExit("Korva synthesize marker missing")
s = s.replace(old,new,1)
s = s.replace("inferChunk(normalizeText(chunk),speed,steps)","inferChunk(normalizeText(chunk,language),speed,steps)",1)
s = s.replace("private String normalizeText(String text){", "private String normalizeText(String text,String language){",1)
s = s.replace('return "<vi>"+s+"</vi>";', 'return "<"+language+">"+s+"</"+language+">";',1)
tts.write_text(s)

# Render each translated output with its own TTS language tag.
render = next(root.rglob("DubbingRenderPipeline.java"))
s = render.read_text()
old = """    public static RenderResult render(Context context,Uri original,DubbingPrepPipeline.Result prep,String voice,float originalVolume,DubbingPrepPipeline.Progress progress)throws Exception{
        if(!ModelInstaller.isKorvaInstalled(context))"""
new = """    public static RenderResult render(Context context,Uri original,DubbingPrepPipeline.Result prep,String voice,float originalVolume,DubbingPrepPipeline.Progress progress)throws Exception{
        return render(context,original,prep,voice,originalVolume,"vi",progress);
    }
    public static RenderResult render(Context context,Uri original,DubbingPrepPipeline.Result prep,String voice,float originalVolume,String targetLanguage,DubbingPrepPipeline.Progress progress)throws Exception{
        if(!ModelInstaller.isKorvaInstalled(context))"""
if old not in s: raise SystemExit("render signature marker missing")
s = s.replace(old,new,1)
s = s.replace("tts.synthesizeToWav(text,part,1.0f,16);", "tts.synthesizeToWav(text,part,1.0f,16,targetLanguage);",1)
render.write_text(s)

# UI: ten voice choices, multi-select output languages, one MP4 per language.
s = main.read_text()
s = s.replace('heading("Tạo video", "Một quy trình từ video gốc đến MP4 lồng tiếng Việt");',
              'heading("Tạo video", "Một video gốc · nhiều bản lồng tiếng theo ngôn ngữ");',1)
old = '''        c.addView(text("NGÔN NGỮ ĐẦU RA",12,MUTED,true));TextView vi=text("Tiếng Việt (vi)  •  Mặc định",16,Color.WHITE,true);vi.setPadding(0,dp(10),0,dp(16));c.addView(vi);
        c.addView(text("GIỌNG LỒNG TIẾNG",12,MUTED,true));Spinner voice=new Spinner(this);
        String[] voiceLabels={"Giọng nữ · Phương Linh","Giọng nam · Hoàng Nam"};String[] voiceIds={"phuong_linh","hoang_nam"};
        voice.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,voiceLabels));c.addView(voice,lp(-1,dp(48)));'''
new = '''        c.addView(text("NGÔN NGỮ ĐẦU RA · CÓ THỂ CHỌN NHIỀU",12,MUTED,true));
        String[] targetLabels={"Tiếng Việt (vi)","English (en)","한국어 (ko)","Español (es)","Português (pt)","Français (fr)"};
        String[] targetCodes={"vi","en","ko","es","pt","fr"};
        boolean[] targetChecked=new boolean[targetCodes.length]; targetChecked[0]=true;
        ArrayList<String> selectedTargets=new ArrayList<>(); selectedTargets.add("vi");
        TextView targetSummary=text("Tiếng Việt (vi)",14,Color.WHITE,true);targetSummary.setPadding(dp(12),dp(14),dp(12),dp(14));targetSummary.setBackground(roundDrawable(0xFF10212B,10,0xFF35515D));c.addView(targetSummary,lp(-1,-2));
        Button chooseTargets=button("CHỌN NGÔN NGỮ ĐẦU RA");c.addView(chooseTargets,lp(-1,dp(46)));
        chooseTargets.setOnClickListener(v->new android.app.AlertDialog.Builder(this).setTitle("Chọn một hoặc nhiều ngôn ngữ")
            .setMultiChoiceItems(targetLabels,targetChecked,(dialog,which,checked)->targetChecked[which]=checked)
            .setNegativeButton("HỦY",null).setPositiveButton("XÁC NHẬN",(dialog,which)->{
                selectedTargets.clear();StringBuilder summary=new StringBuilder();
                for(int i=0;i<targetChecked.length;i++)if(targetChecked[i]){selectedTargets.add(targetCodes[i]);if(summary.length()>0)summary.append(", ");summary.append(targetLabels[i]);}
                if(selectedTargets.isEmpty()){targetSummary.setText("Chưa chọn ngôn ngữ");}else targetSummary.setText(summary.toString());
            }).show());
        c.addView(text("GIỌNG LỒNG TIẾNG",12,MUTED,true));Spinner voice=new Spinner(this);
        String[] voiceLabels={"Nữ · Phương Linh","Nữ · Bảo Kim","Nữ · Khánh Vy","Nữ · Ngọc Huyền","Nữ · Quỳnh Như","Nam · Gia Bảo","Nam · Hoàng Nam","Nam · Hữu Đạt","Nam · Quang Huy","Nam · Thanh Phong"};
        String[] voiceIds={"phuong_linh","bao_kim","khanh_vy","ngoc_huyen","quynh_nhu","gia_bao","hoang_nam","huu_dat","quang_huy","thanh_phong"};
        voice.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,voiceLabels));c.addView(voice,lp(-1,dp(48)));'''
if old not in s: raise SystemExit("UI target/voice block marker missing")
s = s.replace(old,new,1)
old = '''            final Uri inputUri=videoUri;final String sourceCode=codes[sourceLanguage.getSelectedItemPosition()];final String voiceId=voiceIds[voice.getSelectedItemPosition()];final float originalVolume=volume.getProgress()/100f;
            start.setEnabled(false);progress.setProgress(1);progressText.setText("Đang chuẩn bị...");
            new Thread(()->{
                try{
                    DubbingPrepPipeline.Result prep=DubbingPrepPipeline.prepare(this,inputUri,sourceCode,(stage,pct)->runOnUiThread(()->{progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");}));
                    runOnUiThread(()->showTranslationEditor(prep,inputUri,voiceId,originalVolume,start,progress,progressText));
                }catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi: "+msg);toast("Không xử lý được: "+msg);});}
            },"bon-dubbing-prep").start();'''
new = '''            if(selectedTargets.isEmpty()){toast("Hãy chọn ít nhất một ngôn ngữ đầu ra.");return;}
            final Uri inputUri=videoUri;final String sourceCode=codes[sourceLanguage.getSelectedItemPosition()];final String voiceId=voiceIds[voice.getSelectedItemPosition()];final float originalVolume=volume.getProgress()/100f;
            final ArrayList<String> targets=new ArrayList<>(selectedTargets);
            start.setEnabled(false);progress.setProgress(1);progressText.setText("Đang chuẩn bị...");
            new Thread(()->{
                try{
                    java.util.List<DubbingPrepPipeline.Result> preps=DubbingPrepPipeline.prepareMultiple(this,inputUri,sourceCode,targets,(stage,pct)->runOnUiThread(()->{progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");}));
                    int index=0;
                    for(DubbingPrepPipeline.Result prep:preps){
                        final int current=index+1;final int total=preps.size();final String language=targets.get(index);
                        runOnUiThread(()->{progressText.setText("Đang tạo video "+language+" ("+current+"/"+total+")");progress.setProgress(25+(current-1)*70/total);});
                        DubbingRenderPipeline.RenderResult rendered=DubbingRenderPipeline.render(this,inputUri,prep,voiceId,originalVolume,language,(stage,pct)->runOnUiThread(()->{progressText.setText(language+" · "+stage);progress.setProgress(25+(current-1)*70/total+pct*70/total/100);}));
                        File outMp4=new File(libraryDir(),"BON_DUBBED_"+language+"_"+System.currentTimeMillis()+".mp4");
                        File outWav=new File(libraryDir(),"BON_AUDIO_"+language+"_"+System.currentTimeMillis()+".wav");
                        File outSrc=new File(libraryDir(),"SOURCE_"+language+"_"+System.currentTimeMillis()+".srt");
                        File outTarget=new File(libraryDir(),"SUBTITLE_"+language+"_"+System.currentTimeMillis()+".srt");
                        copyFile(rendered.mp4,outMp4);copyFile(rendered.mixedWav,outWav);copyFile(prep.sourceSrt,outSrc);copyFile(prep.translatedSrt,outTarget);
                        deleteRecursive(prep.workDir);index++;
                    }
                    runOnUiThread(()->{progress.setProgress(100);progressText.setText("Hoàn tất! Đã xuất "+targets.size()+" video theo ngôn ngữ.");start.setEnabled(true);toast("Đã xuất "+targets.size()+" video lồng tiếng.");});
                }catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi: "+msg);toast("Không xử lý được: "+msg);});}
            },"bon-dubbing-multi-output").start();'''
if old not in s: raise SystemExit("start handler marker missing")
s = s.replace(old,new,1)
s = s.replace('Một quy trình từ video gốc đến MP4 lồng tiếng Việt','Một quy trình từ video gốc đến nhiều MP4 đa ngôn ngữ')
s = s.replace('Groq dịch → bạn rà soát bản dịch → Korva tạo giọng','Groq dịch theo từng ngôn ngữ đã chọn → Korva tạo từng video riêng')
main.write_text(s)
print("Patched: 10 Korva voices, multi-select target languages, one Whisper pass, separate MP4/SRT per language.")
