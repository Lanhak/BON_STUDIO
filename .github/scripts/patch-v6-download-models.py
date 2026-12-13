from pathlib import Path

root = Path("source")
matches = list(root.rglob("ModelInstaller.java"))
if len(matches) != 1:
    raise SystemExit(f"Expected one ModelInstaller.java, found {len(matches)}")
p = matches[0]
s = p.read_text()

start = s.find("    private static void download(")
end = s.find("    private static String digest(", start)
if start < 0 or end < 0:
    raise SystemExit("ModelInstaller download method markers not found; refusing unsafe patch")

method = r'''    private static void download(String url,File target,String label,Listener l,String sha1) throws Exception {
        boolean voiceStyle=target.getParentFile()!=null&&target.getParentFile().getName().equals("voice_styles");
        long minimum=target.getName().equals("ggml-base.bin")?100_000_000L:target.getName().equals("vector_estimator.onnx")?200_000_000L:voiceStyle?100_000L:target.getName().endsWith(".json")?1000L:50_000L;

        // A completed file is reusable only after the same integrity checks used below.
        if(target.isFile() && target.length()>=minimum) {
            if(sha1==null || sha1.equalsIgnoreCase(digest(target,"SHA-1"))) {
                l.onProgress(label,100);
                return;
            }
            target.delete();
        }

        File part=new File(target.getParentFile(),target.getName()+".part");
        long expectedTotal=-1L;
        boolean completed=false;
        IOException lastError=null;

        // Mobile networks often reset long HTTPS transfers. Resume only when the server
        // confirms the exact byte offset; otherwise restart safely from byte zero.
        for(int attempt=1;attempt<=8&&!completed;attempt++) {
            HttpURLConnection con=null;
            try {
                long offset=part.isFile()?part.length():0L;
                con=(HttpURLConnection)new URL(url).openConnection();
                con.setConnectTimeout(60000);
                con.setReadTimeout(180000);
                con.setInstanceFollowRedirects(true);
                con.setUseCaches(false);
                con.setRequestProperty("User-Agent","BON-STUDIO-Android/1.0");
                con.setRequestProperty("Accept","*/*");
                con.setRequestProperty("Accept-Encoding","identity");
                con.setRequestProperty("Connection","close");
                if(offset>0) con.setRequestProperty("Range","bytes="+offset+"-");

                int code=con.getResponseCode();
                boolean append=false;

                if(code==416) {
                    String contentRange=con.getHeaderField("Content-Range");
                    long serverTotal=-1L;
                    if(contentRange!=null && contentRange.startsWith("bytes */")) {
                        try { serverTotal=Long.parseLong(contentRange.substring(8).trim()); }
                        catch(NumberFormatException ignored) {}
                    }
                    con.disconnect(); con=null;
                    if(serverTotal>=0 && part.isFile() && part.length()==serverTotal && part.length()>=minimum) {
                        expectedTotal=serverTotal;
                        completed=true;
                        break;
                    }
                    if(part.exists()) part.delete();
                    throw new IOException(label+": máy chủ không chấp nhận tải tiếp (HTTP 416), đã đặt lại tệp tải dở");
                }

                if(code==408 || code==425 || code==429 || code>=500) {
                    throw new IOException(label+": máy chủ tạm thời trả HTTP "+code);
                }
                if(code!=200 && code!=206) {
                    throw new IOException(label+": máy chủ trả HTTP "+code);
                }

                if(code==206) {
                    String range=con.getHeaderField("Content-Range");
                    if(range==null || !range.startsWith("bytes ")) {
                        if(part.exists()) part.delete();
                        throw new IOException(label+": máy chủ trả Content-Range không hợp lệ");
                    }
                    String[] rangeParts=range.substring(6).split("/",2);
                    String[] bounds=rangeParts[0].split("-",2);
                    long rangeStart=Long.parseLong(bounds[0]);
                    if(rangeStart!=offset) {
                        if(part.exists()) part.delete();
                        throw new IOException(label+": vị trí tải tiếp không khớp; đã xóa tệp dở để tải lại");
                    }
                    if(rangeParts.length==2 && !rangeParts[1].equals("*")) {
                        expectedTotal=Long.parseLong(rangeParts[1]);
                    }
                    append=offset>0;
                } else {
                    // Server ignored Range or started a fresh transfer: never append a
                    // full 200 response to a partial file.
                    expectedTotal=con.getContentLengthLong();
                    offset=0L;
                    append=false;
                }

                long done=append?offset:0L;
                int last=-1;
                try(InputStream in=new BufferedInputStream(con.getInputStream());
                    OutputStream out=new BufferedOutputStream(new FileOutputStream(part,append))) {
                    byte[] buffer=new byte[256*1024];
                    int n;
                    while((n=in.read(buffer))!=-1) {
                        out.write(buffer,0,n);
                        done+=n;
                        long total=expectedTotal>0?expectedTotal:con.getContentLengthLong();
                        int percent=total>0?(int)Math.min(99,done*100/total):0;
                        if(percent!=last) {
                            l.onProgress(label,percent);
                            last=percent;
                        }
                    }
                    out.flush();
                }

                if(expectedTotal>0 && part.length()!=expectedTotal) {
                    throw new IOException(label+": tải chưa đủ ("+part.length()+"/"+expectedTotal+" byte)");
                }
                if(part.length()<minimum) {
                    throw new IOException(label+": tệp tải về quá nhỏ ("+part.length()+" byte)");
                }
                completed=true;
            } catch(Exception ex) {
                String message=ex.getMessage()==null?ex.toString():ex.getMessage();
                lastError=ex instanceof IOException?(IOException)ex:new IOException(message,ex);
                if(attempt<8) {
                    l.onProgress(label+" · kết nối chập chờn, thử lại "+(attempt+1)+"/8",0);
                    try { Thread.sleep(Math.min(30000L,1500L*attempt)); }
                    catch(InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IOException(label+": đã hủy khi chờ kết nối lại",interrupted);
                    }
                }
            } finally {
                if(con!=null) con.disconnect();
            }
        }

        if(!completed) {
            throw new IOException(label+": không tải được sau 8 lần thử. "+
                (lastError==null?"Không rõ nguyên nhân":lastError.getMessage()),lastError);
        }
        if(expectedTotal>0 && part.length()!=expectedTotal) {
            throw new IOException(label+": kích thước cuối cùng không khớp ("+part.length()+"/"+expectedTotal+" byte)");
        }
        if(sha1!=null && !sha1.equalsIgnoreCase(digest(part,"SHA-1"))) {
            part.delete();
            throw new IOException(label+": SHA-1 không khớp; đã xóa tệp lỗi");
        }
        if(target.exists() && !target.delete()) throw new IOException("Không thể thay tệp cũ "+label);
        if(!part.renameTo(target)) throw new IOException("Không lưu được "+label);
        l.onProgress(label,100);
    }
    
'''
s = s[:start] + method + s[end:]

# Do not tell users that Wi-Fi is mandatory: the app does not impose a Wi-Fi-only rule.
s = s.replace("Tải xong nhưng kiểm tra model không đạt. Hãy thử lại bằng Wi-Fi.",
              "Tải xong nhưng kiểm tra model không đạt. Hãy kiểm tra mạng di động/Wi-Fi và thử tải lại.")
p.write_text(s)
print("Patched ModelInstaller with longer timeouts, 8 retries, safe Range resume, identity encoding, exact length and SHA-1 validation.")
