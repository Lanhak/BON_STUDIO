from pathlib import Path

root=Path("source")
hits=list(root.rglob("MainActivity.java"))
if len(hits)!=1: raise SystemExit(f"Expected one MainActivity.java, found {len(hits)}")
p=hits[0]; s=p.read_text()

def replace_once(old,new,label):
    global s
    if old not in s: raise SystemExit("Missing patch anchor: "+label)
    s=s.replace(old,new,1)

replace_once("    private Button installModelButton;\n", """    private Button installModelButton;
    private TextView taskPercentView,taskStageView,taskStateView,taskErrorView;
    private ProgressBar taskProgressBar;
    private LinearLayout taskStepsContainer;
    private static volatile int taskProgress=0;
    private static volatile String taskTitle="Chưa có tiến trình",taskStage="Sẵn sàng",taskState="CHƯA CHẠY",taskError="";
""","task fields")

s=s.replace('String[] labels = {"Tổng quan","Tạo video","Thư viện","Tác vụ","Cài đặt"};',
            'String[] labels = {"Tổng quan","Tạo video","Thư viện","Tiến độ","Cài đặt"};')
s=s.replace('String[] labels={"Tổng quan","Tạo video","Thư viện","Tác vụ","Cài đặt"};',
            'String[] labels={"Tổng quan","Tạo video","Thư viện","Tiến độ","Cài đặt"};')

if "DubbingPrepPipeline.prepareMultiple(this,inputUri" in s:
    replace_once('            start.setEnabled(false);progress.setProgress(1);progressText.setText("Đang chuẩn bị...");\n            new Thread(()->{',
                 '            start.setEnabled(false);progress.setProgress(1);progressText.setText("Đang chuẩn bị...");\n            beginTask("Lồng tiếng video · "+fileName);showPage(3);\n            new Thread(()->{',"multi start")
    replace_once('targets,(stage,pct)->runOnUiThread(()->{progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");}));',
                 'targets,(stage,pct)->runOnUiThread(()->{int overall=Math.min(74,(int)(pct*0.88));progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");updateTaskProgress(stage,overall,"ĐANG CHẠY","");}));',
                 "multi prep callback")
    replace_once('runOnUiThread(()->{progressText.setText("Đang tạo video "+language+" ("+current+"/"+total+")");progress.setProgress(25+(current-1)*70/total);});',
                 'runOnUiThread(()->{progressText.setText("Đang tạo video "+language+" ("+current+"/"+total+")");int overall=75+(current-1)*25/total;progress.setProgress(overall);updateTaskProgress("Đang tạo video "+language+" ("+current+"/"+total+")",overall,"ĐANG CHẠY","");});',
                 "multi output start")
    replace_once('DubbingRenderPipeline.RenderResult rendered=DubbingRenderPipeline.render(this,inputUri,prep,voiceId,originalVolume,language,(stage,pct)->runOnUiThread(()->{progressText.setText(language+" · "+stage);progress.setProgress(25+(current-1)*70/total+pct*70/total/100);}));',
                 'DubbingRenderPipeline.RenderResult rendered=DubbingRenderPipeline.render(this,inputUri,prep,voiceId,originalVolume,language,(stage,pct)->runOnUiThread(()->{int overall=75+(int)(((current-1)+pct/100.0)*25.0/total);progressText.setText(language+" · "+stage);progress.setProgress(pct);updateTaskProgress(language+" · "+stage,overall,"ĐANG CHẠY","");}));',
                 "multi render callback")
    replace_once('runOnUiThread(()->{progress.setProgress(100);progressText.setText("Hoàn tất! Đã xuất "+targets.size()+" video theo ngôn ngữ.");start.setEnabled(true);toast("Đã xuất "+targets.size()+" video lồng tiếng.");});',
                 'runOnUiThread(()->{progress.setProgress(100);progressText.setText("Hoàn tất! Đã xuất "+targets.size()+" video theo ngôn ngữ.");start.setEnabled(true);updateTaskProgress("Đã xuất "+targets.size()+" video và các tệp phụ trợ vào Thư viện.",100,"HOÀN TẤT","");toast("Đã xuất "+targets.size()+" video lồng tiếng.");});',
                 "multi done")
    replace_once('catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi: "+msg);toast("Không xử lý được: "+msg);});}',
                 'catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi: "+msg);updateTaskProgress("Dừng tại: "+taskStage,taskProgress,"THẤT BẠI",msg);toast("Không xử lý được: "+msg);});}',
                 "multi failure")
else:
    replace_once("""            start.setEnabled(false);progress.setProgress(1);progressText.setText("Đang chuẩn bị...");
            new Thread(()->{
                try{
                    DubbingPrepPipeline.Result prep=DubbingPrepPipeline.prepare(this,inputUri,sourceCode,(stage,pct)->runOnUiThread(()->{progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");}));
                    runOnUiThread(()->showTranslationEditor(prep,inputUri,voiceId,originalVolume,start,progress,progressText));
                }catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi: "+msg);toast("Không xử lý được: "+msg);});}
            },"bon-dubbing-prep").start();
""","""            start.setEnabled(false);progress.setProgress(1);progressText.setText("Đang chuẩn bị...");
            beginTask("Lồng tiếng video · "+fileName);showPage(3);
            new Thread(()->{
                try{
                    DubbingPrepPipeline.Result prep=DubbingPrepPipeline.prepare(this,inputUri,sourceCode,(stage,pct)->runOnUiThread(()->{
                        int overall=mapPrepProgress(stage,pct);progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");
                        updateTaskProgress(stage,overall,"ĐANG CHẠY","");
                    }));
                    runOnUiThread(()->{updateTaskProgress("Đã nhận dạng và dịch xong. Đang chờ bạn rà soát bản dịch.",73,"CHỜ RÀ SOÁT","");
                        showTranslationEditor(prep,inputUri,voiceId,originalVolume,start,progress,progressText);});
                }catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{
                    start.setEnabled(true);progressText.setText("Lỗi: "+msg);updateTaskProgress("Dừng tại: "+taskStage,taskProgress,"THẤT BẠI",msg);
                    toast("Không xử lý được: "+msg);});}
            },"bon-dubbing-prep").start();
""","start pipeline")

s=s.replace('setNegativeButton("HỦY",(d,w)->{start.setEnabled(true);progressText.setText("Đã hủy trước khi tạo giọng.");})',
'''setNegativeButton("HỦY",(d,w)->{start.setEnabled(true);progressText.setText("Đã hủy trước khi tạo giọng.");updateTaskProgress("Người dùng đã hủy trước khi tạo giọng.",taskProgress,"ĐÃ HỦY","");})''')
s=s.replace('dialog.setOnCancelListener(d->{start.setEnabled(true);progressText.setText("Đã hủy trước khi tạo giọng.");});',
'''dialog.setOnCancelListener(d->{start.setEnabled(true);progressText.setText("Đã hủy trước khi tạo giọng.");updateTaskProgress("Người dùng đã hủy trước khi tạo giọng.",taskProgress,"ĐÃ HỦY","");});''')

replace_once("""        progress.setProgress(1);progressText.setText("Đang tổng hợp giọng và ghép video...");
        new Thread(()->{try{
            DubbingRenderPipeline.RenderResult rendered=DubbingRenderPipeline.render(this,original,prep,voice,originalVolume,(stage,pct)->runOnUiThread(()->{progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");}));
            File outMp4=new File(libraryDir(),"BON_DUBBED_"+System.currentTimeMillis()+".mp4");File outWav=new File(libraryDir(),"BON_AUDIO_"+System.currentTimeMillis()+".wav");File outSrc=new File(libraryDir(),"SOURCE_"+System.currentTimeMillis()+".srt");File outVi=new File(libraryDir(),"VIETNAMESE_"+System.currentTimeMillis()+".srt");
            copyFile(rendered.mp4,outMp4);copyFile(rendered.mixedWav,outWav);copyFile(prep.sourceSrt,outSrc);copyFile(prep.translatedSrt,outVi);deleteRecursive(prep.workDir);
            runOnUiThread(()->{progress.setProgress(100);progressText.setText("Hoàn tất! MP4 và 3 tệp phụ trợ đã lưu trong Thư viện.");start.setEnabled(true);toast("Đã xuất video lồng tiếng thành công.");});
        }catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi kết xuất: "+msg);toast("Không thể xuất MP4: "+msg);});}},"bon-dubbing-render").start();
""","""        progress.setProgress(1);progressText.setText("Đang tổng hợp giọng và ghép video...");
        updateTaskProgress("Bắt đầu tạo giọng Korva...",75,"ĐANG CHẠY","");
        new Thread(()->{try{
            DubbingRenderPipeline.RenderResult rendered=DubbingRenderPipeline.render(this,original,prep,voice,originalVolume,(stage,pct)->runOnUiThread(()->{
                int overall=mapRenderProgress(stage,pct);progress.setProgress(pct);progressText.setText(stage+" · "+pct+"%");
                updateTaskProgress(stage,overall,"ĐANG CHẠY","");
            }));
            runOnUiThread(()->updateTaskProgress("Đang lưu MP4, WAV và phụ đề vào Thư viện...",98,"ĐANG CHẠY",""));
            File outMp4=new File(libraryDir(),"BON_DUBBED_"+System.currentTimeMillis()+".mp4");File outWav=new File(libraryDir(),"BON_AUDIO_"+System.currentTimeMillis()+".wav");File outSrc=new File(libraryDir(),"SOURCE_"+System.currentTimeMillis()+".srt");File outVi=new File(libraryDir(),"VIETNAMESE_"+System.currentTimeMillis()+".srt");
            copyFile(rendered.mp4,outMp4);copyFile(rendered.mixedWav,outWav);copyFile(prep.sourceSrt,outSrc);copyFile(prep.translatedSrt,outVi);deleteRecursive(prep.workDir);
            runOnUiThread(()->{progress.setProgress(100);progressText.setText("Hoàn tất! MP4 và 3 tệp phụ trợ đã lưu trong Thư viện.");start.setEnabled(true);
                updateTaskProgress("Đã lưu MP4, WAV và 2 tệp phụ đề trong Thư viện.",100,"HOÀN TẤT","");toast("Đã xuất video lồng tiếng thành công.");});
        }catch(Exception ex){String msg=ex.getMessage()==null?ex.toString():ex.getMessage();runOnUiThread(()->{start.setEnabled(true);progressText.setText("Lỗi kết xuất: "+msg);
            updateTaskProgress("Dừng tại: "+taskStage,taskProgress,"THẤT BẠI",msg);toast("Không thể xuất MP4: "+msg);});}},"bon-dubbing-render").start();
""","render pipeline")

a=s.find("    private void tasksPage() {"); b=s.find("    private void settingsPage() {",a)
if a<0 or b<0: raise SystemExit("Could not locate tasksPage/settingsPage")
s=s[:a]+r'''    private void tasksPage() {
        heading("Tiến độ xử lý","Theo dõi từng công đoạn đang chạy và kết quả cuối cùng");
        LinearLayout live=card();content.addView(live,lp(-1,-2));
        live.addView(text("TIẾN TRÌNH HIỆN TẠI",11,TEAL,true));
        TextView title=text(taskTitle,14,Color.WHITE,true);title.setPadding(0,dp(8),0,dp(4));live.addView(title);
        taskStateView=text(taskState,10,TEAL,true);taskStateView.setPadding(0,dp(4),0,dp(8));live.addView(taskStateView);
        LinearLayout pr=new LinearLayout(this);pr.setGravity(Gravity.CENTER_VERTICAL);
        taskPercentView=text(taskProgress+"%",28,Color.WHITE,true);pr.addView(taskPercentView);
        pr.addView(text("  HOÀN THÀNH",9,MUTED,true));live.addView(pr);
        taskProgressBar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);taskProgressBar.setMax(100);taskProgressBar.setProgress(taskProgress);
        LinearLayout.LayoutParams bp=lp(-1,dp(10));bp.topMargin=dp(8);live.addView(taskProgressBar,bp);
        taskStageView=text(taskStage,12,Color.WHITE,true);taskStageView.setPadding(0,dp(12),0,dp(8));live.addView(taskStageView);
        taskErrorView=text(taskError,11,0xFFFF8E8E,false);taskErrorView.setPadding(0,dp(4),0,dp(8));
        taskErrorView.setVisibility(taskError.isEmpty()?View.GONE:View.VISIBLE);live.addView(taskErrorView);
        headingSmall("Các bước xử lý");
        taskStepsContainer=new LinearLayout(this);taskStepsContainer.setOrientation(LinearLayout.VERTICAL);content.addView(taskStepsContainer,lp(-1,-2));renderTaskSteps();
        headingSmall("Video đã xuất");
        File[] files=libraryDir().listFiles(File::isFile);
        if(files==null||files.length==0){LinearLayout empty=card();content.addView(empty,lp(-1,-2));
            empty.addView(text("Chưa có video hoàn tất. Sau khi ghép MP4 thành công, kết quả sẽ xuất hiện tại đây.",13,MUTED,false));return;}
        Arrays.sort(files,(a,b)->Long.compare(b.lastModified(),a.lastModified()));int shown=0;
        for(File f:files){if(!extension(f.getName()).equalsIgnoreCase("mp4"))continue;if(shown++>=20)break;
            LinearLayout item=card();LinearLayout.LayoutParams ip=lp(-1,-2);ip.bottomMargin=dp(9);content.addView(item,ip);
            item.addView(text(f.getName(),14,Color.WHITE,true));
            item.addView(text(readableSize(f.length())+"  ·  "+new java.text.SimpleDateFormat("dd/MM/yyyy HH:mm",Locale.getDefault()).format(new java.util.Date(f.lastModified())),11,MUTED,false),lp(-1,dp(28)));
            Button open=button("MỞ VIDEO");item.addView(open,lp(-1,dp(42)));open.setOnClickListener(v->openLibraryFile(f));
        }
        if(shown==0){LinearLayout empty=card();content.addView(empty,lp(-1,-2));
            empty.addView(text("Chưa có MP4 hoàn tất. Các tệp phụ đề và âm thanh riêng vẫn có thể xem trong Thư viện.",13,MUTED,false));}
    }

    private void beginTask(String title){taskTitle=title;taskProgress=1;taskStage="Đang khởi tạo quy trình...";taskState="ĐANG CHẠY";taskError="";}

    private void updateTaskProgress(String stage,int percent,String state,String error){
        taskStage=stage==null?"Đang xử lý...":stage;taskProgress=Math.max(0,Math.min(100,percent));
        taskState=state==null?"ĐANG CHẠY":state;taskError=error==null?"":error;
        if(taskPercentView!=null)taskPercentView.setText(taskProgress+"%");
        if(taskProgressBar!=null)taskProgressBar.setProgress(taskProgress);
        if(taskStageView!=null)taskStageView.setText(taskStage);
        if(taskStateView!=null)taskStateView.setText(taskState);
        if(taskErrorView!=null){taskErrorView.setText(taskError);taskErrorView.setVisibility(taskError.isEmpty()?View.GONE:View.VISIBLE);}
        renderTaskSteps();
    }

    private int mapPrepProgress(String stage,int percent){
        String s=stage==null?"":stage.toLowerCase(Locale.ROOT);
        if(s.contains("tách âm thanh"))return 8;
        if(s.contains("groq whisper online"))return Math.max(9,Math.min(25,percent));
        if(s.contains("whisper"))return 18;
        if(s.contains("đang dịch"))return 40;
        if(s.contains("groq dịch đoạn"))return Math.min(72,40+(int)(30.0*Math.max(0,percent-55)/35.0));
        if(s.contains("hoàn thành nhận dạng"))return 73;
        return Math.max(1,Math.min(73,percent));
    }

    private int mapRenderProgress(String stage,int percent){
        String s=stage==null?"":stage.toLowerCase(Locale.ROOT);
        if(s.contains("korva tạo giọng"))return Math.min(86,74+(int)(12.0*Math.max(0,percent-5)/45.0));
        if(s.contains("giữ âm thanh gốc"))return 87+(int)(2.0*Math.max(0,percent-10)/20.0);
        if(s.contains("trộn giọng"))return Math.min(95,89+(int)(6.0*Math.max(0,percent-30)/50.0));
        if(s.contains("ghép video")||s.contains("aac"))return 98;
        if(s.contains("hoàn tất"))return 100;
        return Math.max(74,Math.min(98,74+(int)(percent*0.24)));
    }

    private void renderTaskSteps(){
        if(taskStepsContainer==null)return;taskStepsContainer.removeAllViews();
        String[] names={"Đọc video và tách âm thanh","Whisper nhận dạng lời thoại","Gom câu thoại theo khoảng nghỉ","Groq dịch từng đoạn",
            "Chuẩn bị bản dịch đầu ra","Korva tổng hợp giọng đọc","Trộn giọng với âm thanh gốc","Ghép MP4 và lưu kết quả"};
        String[] details={"Giải mã track âm thanh từ video nguồn","Nhận diện lời thoại, giữ mốc thời gian","Tạo các đoạn thoại liền mạch để dịch",
            "Dịch lần lượt từng đoạn, cập nhật % theo số đoạn","Hoàn tất dịch và chuẩn bị dữ liệu cho bước tổng hợp giọng",
            "Tạo tệp WAV cho từng đoạn thoại","Giữ timeline và âm thanh gốc theo mức đã chọn","Mã hóa AAC, ghép với video và lưu vào Thư viện"};
        int[] starts={0,8,38,40,72,74,86,95},ends={8,38,40,72,74,86,95,100};
        for(int i=0;i<names.length;i++){
            boolean review="CHỜ RÀ SOÁT".equals(taskState)&&i==4;
            boolean done=taskProgress>=ends[i]&&!review;
            boolean active=!done&&taskProgress>=starts[i]&&(taskProgress<ends[i]||review);
            LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);row.setPadding(0,dp(8),0,dp(8));
            TextView mark=text(done?"✓":active?"●":"○",14,done?TEAL:active?0xFFFFC477:MUTED,true);
            mark.setGravity(Gravity.CENTER);mark.setBackground(roundDrawable(done?0x2239D6B0:active?0x22FFC477:0x2233444C,18,0));row.addView(mark,lp(dp(34),dp(34)));
            LinearLayout words=new LinearLayout(this);words.setOrientation(LinearLayout.VERTICAL);words.setPadding(dp(10),0,0,0);
            words.addView(text(names[i],12,done?TEAL:active?Color.WHITE:MUTED,true));words.addView(text(details[i],10,MUTED,false));
            row.addView(words,new LinearLayout.LayoutParams(0,-2,1));
            row.addView(text(done?"XONG":active?(review?"CHỜ BẠN":"ĐANG LÀM"):"CHỜ",8,done?TEAL:active?0xFFFFC477:MUTED,true));
            taskStepsContainer.addView(row,lp(-1,-2));
            if(i<names.length-1){View line=new View(this);line.setBackgroundColor(0xFF29404A);taskStepsContainer.addView(line,lp(-1,dp(1)));}
        }
    }

''' + s[b:]

p.write_text(s)
print("Patched live task progress UI.")
