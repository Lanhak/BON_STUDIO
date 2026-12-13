package com.bon.studio.engine;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

/** Groq Whisper client with small uploads, progress, bounded retries and actionable errors. */
public final class WhisperOnlineEngine {
    private static final int RATE=16000, CHUNK_SECONDS=120, MAX_RETRIES=3;
    private static final String MODEL="whisper-large-v3";
    public interface Progress { void onChunk(int current,int total); }
    private WhisperOnlineEngine() {}

    public static String testConnection(Context context)throws Exception {
        if(!GroqTranslator.hasKey(context)) throw new IOException("Chưa lưu Groq API key.");
        String key=GroqTranslator.apiKey(context);
        File probe=new File(context.getCacheDir(),"bon_groq_whisper_probe.wav");
        try(RandomAccessFile out=new RandomAccessFile(probe,"rw")) {
            out.setLength(0);header(out,RATE*2L);
            byte[] silence=new byte[8192];long left=RATE*2L;
            while(left>0){int n=(int)Math.min(silence.length,left);out.write(silence,0,n);left-=n;}
            out.getFD().sync();
        }
        try {
            requestWithRetry(probe,key,"",1,1);
            return "Whisper API online OK · "+MODEL;
        } finally { if(probe.exists())probe.delete(); }
    }

    public static String transcribe(Context context,File wav,String language)throws Exception {
        return transcribe(context,wav,language,null);
    }

    public static String transcribe(Context context,File wav,String language,Progress progress)throws Exception {
        if(!wav.isFile()||wav.length()<46) throw new IOException("WAV nguồn không hợp lệ hoặc rỗng.");
        if(!GroqTranslator.hasKey(context)) throw new IOException("Chưa có Groq API key. Vào Cài đặt → API Groq và lưu API key trước khi dùng Whisper online.");
        String key=GroqTranslator.apiKey(context);
        if(key==null||!key.trim().startsWith("gsk_")) throw new IOException("Groq API key lưu trên máy không hợp lệ. Hãy nhập lại key trong Cài đặt.");
        long dataBytes=wav.length()-44L, chunkBytes=(long)RATE*CHUNK_SECONDS*2L;
        if(dataBytes<=0||(dataBytes&1)!=0) throw new IOException("WAV không đúng PCM 16 kHz mono 16-bit.");
        long totalLong=(dataBytes+chunkBytes-1)/chunkBytes;
        if(totalLong>10000) throw new IOException("Video có thời lượng vượt giới hạn xử lý.");
        int total=(int)totalLong;
        StringBuilder result=new StringBuilder();
        File chunk=new File(context.getCacheDir(),"bon_whisper_online_chunk.wav");
        try(RandomAccessFile source=new RandomAccessFile(wav,"r")) {
            byte[] header=new byte[12];source.readFully(header);
            if(header[0]!='R'||header[1]!='I'||header[2]!='F'||header[3]!='F'||header[8]!='W'||header[9]!='A'||header[10]!='V'||header[11]!='E')
                throw new IOException("Tệp âm thanh không phải WAV hợp lệ.");
            source.seek(44L); long offset=0; int index=0;
            while(offset<dataBytes) {
                long count=Math.min(chunkBytes,dataBytes-offset);
                try(RandomAccessFile out=new RandomAccessFile(chunk,"rw")) {
                    out.setLength(0); header(out,count);
                    byte[] b=new byte[128*1024]; long left=count;
                    while(left>0){int n=source.read(b,0,(int)Math.min(b.length,left));if(n<0)throw new EOFException("WAV bị thiếu dữ liệu ở đoạn "+(index+1));out.write(b,0,n);left-=n;}
                    out.getFD().sync();
                }
                JSONObject response=requestWithRetry(chunk,key,language,index+1,total);
                JSONArray segments=response.optJSONArray("segments");
                long baseMs=offset*1000L/(RATE*2L);
                if(segments!=null&&segments.length()>0) {
                    for(int i=0;i<segments.length();i++){
                        JSONObject seg=segments.optJSONObject(i);if(seg==null)continue;
                        String txt=seg.optString("text","").trim();if(txt.isEmpty())continue;
                        long st=baseMs+Math.max(0,Math.round(seg.optDouble("start",0)*1000));
                        long en=baseMs+Math.max(0,Math.round(seg.optDouble("end",0)*1000));
                        append(result,st,Math.max(st,en),txt);
                    }
                } else {
                    String txt=response.optString("text","").trim();
                    if(!txt.isEmpty())append(result,baseMs,baseMs+count*1000L/(RATE*2L),txt);
                }
                offset+=count;index++;
                if(progress!=null)progress.onChunk(index,total);
            }
        } finally { if(chunk.exists())chunk.delete(); }
        if(result.length()==0)throw new IOException("Groq Whisper đã phản hồi thành công nhưng không nhận diện được lời thoại. Kiểm tra video có tiếng nói hay không.");
        return result.toString();
    }

    private static JSONObject requestWithRetry(File audio,String key,String language,int part,int total)throws Exception {
        Exception last=null;
        for(int attempt=1;attempt<=MAX_RETRIES;attempt++) {
            try { return request(audio,key,language); }
            catch(Exception ex) {
                last=ex;
                String m=ex.getMessage()==null?ex.toString():ex.getMessage();
                if(m.contains("HTTP 400")||m.contains("HTTP 401")||m.contains("HTTP 403")||m.contains("HTTP 404")||m.contains("HTTP 413"))
                    throw new IOException("Groq Whisper đoạn "+part+"/"+total+": "+friendly(m),ex);
                if(attempt<MAX_RETRIES) try{Thread.sleep(attempt*2500L);}catch(InterruptedException ie){Thread.currentThread().interrupt();throw new IOException("Đã hủy gửi Whisper online.",ie);}
            }
        }
        String m=last==null?"Lỗi không xác định":last.getMessage();
        throw new IOException("Không gửi được đoạn Whisper "+part+"/"+total+" sau "+MAX_RETRIES+" lần. "+friendly(m),last);
    }

    private static String friendly(String message) {
        if(message==null)return "Không rõ nguyên nhân.";
        String m=message.toLowerCase(java.util.Locale.ROOT);
        if(m.contains("unknownhost")||m.contains("unable to resolve")||m.contains("resolve host"))return "Không phân giải được DNS api.groq.com. Kiểm tra Private DNS hoặc đổi mạng 4G/Wi-Fi.";
        if(m.contains("http 401"))return "API key Groq sai hoặc đã bị thu hồi (HTTP 401). Hãy tạo key mới và nhập lại.";
        if(m.contains("http 403"))return "Groq từ chối quyền truy cập (HTTP 403). Kiểm tra trạng thái tài khoản/API key.";
        if(m.contains("http 413"))return "Tệp âm thanh vượt giới hạn tải lên của Groq (HTTP 413).";
        if(m.contains("http 429"))return "Groq đang giới hạn tốc độ hoặc hết hạn mức (HTTP 429). Chờ hạn mức hồi phục rồi thử lại.";
        if(m.contains("http 400"))return "Groq từ chối định dạng hoặc tham số âm thanh (HTTP 400): "+message;
        if(m.contains("sockettimeoutexception")||m.contains("timeout"))return "Mạng quá chậm hoặc Groq phản hồi quá lâu. Thử Wi-Fi/4G ổn định hơn.";
        if(m.contains("failed to connect")||m.contains("connection reset"))return "Không kết nối được api.groq.com. Kiểm tra mạng hoặc Private DNS.";
        return message;
    }

    private static void append(StringBuilder b,long start,long end,String text){
        if(b.length()>0)b.append('\n');
        b.append(start).append('\t').append(end).append('\t').append(text.replace('\n',' ').replace('\r',' ').replace('\t',' '));
    }

    private static JSONObject request(File audio,String key,String language)throws Exception{
        String boundary="BONWhisper"+Long.toHexString(System.nanoTime());
        byte[] head=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n"+MODEL+"\r\n"+
          "--"+boundary+"\r\nContent-Disposition: form-data; name=\"response_format\"\r\n\r\nverbose_json\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] lang=new byte[0];
        if(language!=null&&!language.trim().isEmpty()&&!language.equalsIgnoreCase("auto"))
          lang=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"language\"\r\n\r\n"+language.trim()+"\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] fileHead=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.wav\"\r\nContent-Type: audio/wav\r\n\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] tail=("\r\n--"+boundary+"--\r\n").getBytes(StandardCharsets.UTF_8);
        HttpURLConnection con=(HttpURLConnection)new URL("https://api.groq.com/openai/v1/audio/transcriptions").openConnection();
        try {
            con.setRequestMethod("POST");con.setConnectTimeout(30000);con.setReadTimeout(180000);con.setDoOutput(true);con.setDoInput(true);con.setUseCaches(false);
            con.setRequestProperty("Authorization","Bearer "+key);con.setRequestProperty("Content-Type","multipart/form-data; boundary="+boundary);
            con.setRequestProperty("Accept","application/json");con.setRequestProperty("Accept-Encoding","identity");con.setRequestProperty("Connection","close");
            con.setFixedLengthStreamingMode((long)head.length+lang.length+fileHead.length+audio.length()+tail.length);
            try(OutputStream out=new BufferedOutputStream(con.getOutputStream());InputStream in=new BufferedInputStream(new FileInputStream(audio))){
                out.write(head);out.write(lang);out.write(fileHead);byte[] b=new byte[128*1024];int n;
                while((n=in.read(b))!=-1)out.write(b,0,n);out.write(tail);out.flush();
            }
            int code=con.getResponseCode();InputStream stream=code>=200&&code<300?con.getInputStream():con.getErrorStream();
            ByteArrayOutputStream bytes=new ByteArrayOutputStream();
            if(stream!=null){byte[] b=new byte[8192];int n;while((n=stream.read(b))!=-1){bytes.write(b,0,n);if(bytes.size()>1024*1024)break;}stream.close();}
            String body=bytes.toString("UTF-8");
            if(code<200||code>=300) {
                String detail=body;
                try{JSONObject e=new JSONObject(body).optJSONObject("error");if(e!=null)detail=e.optString("message",body);}catch(Exception ignored){}
                throw new IOException("HTTP "+code+": "+detail);
            }
            try{return new JSONObject(body);}catch(Exception ex){throw new IOException("Groq trả về dữ liệu JSON không hợp lệ: "+body,ex);}
        } finally {con.disconnect();}
    }
    private static void header(RandomAccessFile f,long size)throws IOException{
        f.writeBytes("RIFF");le32(f,(int)(36+size));f.writeBytes("WAVE");f.writeBytes("fmt ");le32(f,16);
        le16(f,1);le16(f,1);le32(f,RATE);le32(f,RATE*2);le16(f,2);le16(f,16);f.writeBytes("data");le32(f,(int)size);
    }
    private static void le16(RandomAccessFile f,int n)throws IOException{f.write(n&255);f.write((n>>>8)&255);}
    private static void le32(RandomAccessFile f,int n)throws IOException{le16(f,n&65535);le16(f,(n>>>16)&65535);}
}
