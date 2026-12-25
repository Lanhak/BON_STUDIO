const { randomUUID } = require("node:crypto");

const json = (res, status, body) => {
  res.status(status);
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.json(body);
};
const trace = () => randomUUID();
const geminiApiKey = () => process.env.GEMINI_API_KEY || process.env.gemini_api_key;

module.exports = async function handler(req, res) {
  if (req.method === "GET") {
    return json(res, 200, {
      ok: true,
      services: {
        gemini: Boolean(geminiApiKey()),
        pixverse: Boolean(process.env.PIXVERSE_API_KEY),
        pixverseUserKeySupported: true
      },
      model: process.env.GEMINI_MODEL || "gemini-3.8-flash",
      videoProvider: "PixVerse", videoModel: "v7"
    });
  }
  if (req.method !== "POST") {
    res.setHeader("Allow", "GET, POST");
    return json(res, 405, { error: "Method not allowed" });
  }

  const { action } = req.body || {};

  try {
    if (action === "script") {
      if (!geminiApiKey()) return json(res, 503, { error: "Chưa cấu hình gemini_api_key hoặc GEMINI_API_KEY trong Vercel Environment Variables." });
      const { project, episodeNumber = 1 } = req.body || {};
      if (!project || !project.story) return json(res, 400, { error: "Thiếu dữ liệu dự án hoặc ý tưởng truyện." });
      const primaryModel = process.env.GEMINI_MODEL || "gemini-3.8-flash";
      const fallbackModels = (process.env.GEMINI_FALLBACK_MODELS || "gemini-3.5-flash-lite,gemini-3.1-flash-lite")
        .split(",").map(x => x.trim()).filter(Boolean);
      const modelsToTry = [...new Set([primaryModel, ...fallbackModels])];
      const storyTopic = String(project.story || "").trim();
      const previousEpisodes = (Array.isArray(project.episodes) ? project.episodes : [])
        .filter(ep => Number(ep.episodeNumber || ep.number || 0) > 0 && Number(ep.episodeNumber || ep.number || 0) < Number(episodeNumber))
        .sort((a, b) => Number(a.episodeNumber || a.number) - Number(b.episodeNumber || b.number))
        .slice(-4)
        .map(ep => ({
          episodeNumber: ep.episodeNumber || ep.number,
          title: ep.title || "",
          summary: ep.summary || "",
          cliffhanger: ep.cliffhanger || "",
          keyEvents: (ep.scenes || []).slice(-5).map(scene => scene.action || scene.videoPrompt || "").filter(Boolean)
        }));
      const prompt = `VAI TRÒ: Bạn là biên kịch trưởng, phải sáng tạo một series riêng biệt dựa CHÍNH XÁC trên chủ đề người dùng nhập. Không được dùng một cốt truyện mẫu chung cho mọi yêu cầu.

CHỦ ĐỀ GỐC CỦA NGƯỜI DÙNG (ưu tiên cao nhất, không được thay bằng ý tưởng khác):
<USER_TOPIC>
${storyTopic}
</USER_TOPIC>

YÊU CẦU BẮT BUỘC:
1. Trước khi viết, xác định thể loại, bối cảnh, nhân vật chính, mục tiêu, xung đột trung tâm và bí mật/điểm ngoặt phù hợp RIÊNG với chủ đề trên. Không tự động biến mọi chủ đề thành tổng tài, tình yêu, trả thù, xuyên không hoặc gia đình giàu nghèo nếu chủ đề không yêu cầu.
2. Tập ${episodeNumber} phải có sự kiện cụ thể gắn trực tiếp với chủ đề gốc. Tên tập, tóm tắt, hook, hành động và lời thoại đều phải phản ánh đúng chủ đề. Không viết một kịch bản chung chung có thể dùng cho chủ đề khác.
3. Nếu chủ đề là một câu chuyện khoa học, lịch sử, hành động, hài, kinh dị, đời thường hoặc thể loại khác thì phải giữ đúng bản chất đó; không tự ý chuyển thành ngôn tình.
4. Nếu là tập 1: mở đầu bằng một tình huống độc đáo lấy từ chủ đề, giới thiệu nhân vật và xung đột chính; không dùng lời mở đầu sáo rỗng.
5. Nếu là tập tiếp theo: tiếp nối các sự kiện đã xảy ra, phát triển tình tiết mới, không kể lại hoặc lặp lại các cảnh/tình huống của tập trước. Không reset nhân vật hay mâu thuẫn.
6. Mỗi tập phải có ít nhất 3 diễn biến mới, nguyên nhân-kết quả rõ ràng, nhịp phim tăng dần và cliffhanger mới; không lặp hook hoặc kết tập cũ.
7. Giữ nhất quán tên, vai trò và ngoại hình nhân vật. Nếu chưa có hồ sơ nhân vật thì tự tạo hồ sơ phù hợp với chủ đề và duy trì xuyên suốt.
8. Viết cảnh có thể quay được, hành động cụ thể, lời thoại tự nhiên; tránh mô tả chung chung kiểu "họ nói chuyện", "có chuyện bất ngờ xảy ra".

THÔNG TIN SERIES:
- Số tập cần viết: ${episodeNumber}/${project.totalEpisodes || 1}
- Thể loại do người dùng chọn (nếu có): ${project.genre || "AI tự chọn theo chủ đề"}
- Tên phim (nếu có): ${project.title || "Tự đặt tên phù hợp với chủ đề"}
- Hồ sơ nhân vật đã có: ${JSON.stringify(project.characters || [])}
- Các tập trước để nối mạch, tuyệt đối không lặp lại: ${JSON.stringify(previousEpisodes)}
- Thời lượng mục tiêu: ${project.duration || "3-5 phút"}
- Phong cách hình ảnh: ${project.look || "Photorealistic cinematic drama"}
- Khung hình: ${project.ratio || "9:16"}
- Âm thanh: lời thoại tiếng Trung phổ thông, phân vai nam/nữ theo nhân vật; kèm bản dịch tiếng Việt.

TẠO 12-24 CẢNH NGẮN. Chỉ trả JSON hợp lệ, không markdown, theo schema:
{"episodeNumber":number,"title":string,"summary":string,"hook":string,"cliffhanger":string,"scenes":[{"sceneNumber":number,"duration":number,"location":string,"shot":string,"action":string,"videoPrompt":string,"dialogue":[{"character":string,"gender":"male|female|unknown","zh":"...","vi":"..."}]}]}.
Mỗi videoPrompt viết tiếng Anh, mô tả đúng hành động của cảnh, nhân vật, shot/camera/acting/lighting; tránh chữ trên hình. Nội dung phải thể hiện rõ chủ đề gốc, không chèn cốt truyện mẫu không liên quan.`;
      const requestBody = JSON.stringify({
        contents: [{ role: "user", parts: [{ text: prompt }] }],
        generationConfig: { responseMimeType: "application/json", temperature: 1.0, maxOutputTokens: 9000 }
      });
      let upstream, raw = {}, model = primaryModel, lastError = "";
      const isTemporary = (status, message) =>
        [408, 409, 425, 429, 500, 502, 503, 504].includes(status) ||
        /high demand|overload|temporarily unavailable|resource exhausted|try again later|capacity/i.test(String(message || ""));
      for (const candidateModel of modelsToTry) {
        model = candidateModel;
        for (let attempt = 0; attempt < 2; attempt++) {
          const controller = new AbortController();
          const timeout = setTimeout(() => controller.abort(), 35000);
          try {
            upstream = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(candidateModel)}:generateContent`, {
              method: "POST",
              headers: { "Content-Type": "application/json", "x-goog-api-key": geminiApiKey() },
              body: requestBody,
              signal: controller.signal
            });
            raw = await upstream.json().catch(() => ({}));
            if (upstream.ok) break;
            lastError = raw.error?.message || `Gemini HTTP ${upstream.status}`;
            if (!isTemporary(upstream.status, lastError)) break;
          } catch (err) {
            lastError = err?.name === "AbortError" ? "Gemini response timed out after 35 seconds" : (err?.message || "Gemini network error");
            upstream = null;
          } finally {
            clearTimeout(timeout);
          }
          if (attempt === 0) await new Promise(resolve => setTimeout(resolve, 700));
        }
        if (upstream?.ok) break;
        if (upstream && !isTemporary(upstream.status, lastError)) break;
      }
      if (!upstream?.ok) {
        const overloaded = isTemporary(upstream?.status, lastError);
        return json(res, upstream?.status || 503, {
          error: overloaded
            ? "Các model AI đều đang bận hoặc phản hồi quá chậm. BON STUDIO đã tự thử model dự phòng; vui lòng thử lại sau ít phút."
            : (lastError || "Gemini request failed"),
          provider: "gemini", attemptedModels: modelsToTry, lastAttemptError: lastError
        });
      }
      const text = raw.candidates?.[0]?.content?.parts?.map(p => p.text || "").join("") || "";
      if (!text) return json(res, 502, { error: "Gemini trả về nội dung rỗng." });
      let episode;
      try { episode = JSON.parse(text.replace(/^```(?:json)?/i, "").replace(/```$/i, "").trim()); }
      catch { return json(res, 502, { error: "AI trả về JSON không hợp lệ.", raw: text.slice(0, 4000) }); }
      return json(res, 200, { ok: true, episode, model, fallbackUsed: model !== primaryModel });
    }

    if (action === "video-create") {
      const pixverseKey = String(req.body?.apiKey || process.env.PIXVERSE_API_KEY || "").trim();
      if (!pixverseKey) return json(res, 400, { error: "Hãy nhập PixVerse API Key trong giao diện trước khi tạo video." });
      const { prompt, ratio = "9:16", duration = 6, model = "v7", quality = "720p", generateAudio = true } = req.body || {};
      const seconds = Number(duration);
      if (typeof prompt !== "string" || prompt.trim().length < 3) return json(res, 400, { error: "Hãy nhập chủ đề hoặc mô tả video (ít nhất 3 ký tự)." });
      const validDuration = model === "v7" ? Number.isInteger(seconds) && seconds >= 3 && seconds <= 60
        : ["v6", "v6-max"].includes(model) ? Number.isInteger(seconds) && seconds >= 1 && seconds <= 15 : false;
      if (!validDuration) return json(res, 400, { error: "Thời lượng không hợp lệ với model đã chọn." });
      const upstream = await fetch("https://app-api.pixverse.ai/openapi/v2/video/text/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json", "API-KEY": pixverseKey, "Ai-trace-id": trace() },
        body: JSON.stringify({ prompt: prompt.trim(), aspect_ratio: ratio, duration: seconds, model, quality, seed: 0, ...(model === "v7" ? { generate_audio_switch: Boolean(generateAudio) } : {}) })
      });
      const raw = await upstream.json().catch(() => ({}));
      if (!upstream.ok || raw.ErrCode !== 0) return json(res, upstream.status || 502, { error: raw.ErrMsg || "PixVerse request failed", code: raw.ErrCode });
      return json(res, 200, { ok: true, videoId: raw.Resp?.video_id, credits: raw.Resp?.credits ?? null, provider: "PixVerse" });
    }

    if (action === "video-status") {
      const pixverseKey = String(req.body?.apiKey || process.env.PIXVERSE_API_KEY || "").trim();
      if (!pixverseKey) return json(res, 400, { error: "Hãy nhập PixVerse API Key để kiểm tra video." });
      const id = String(req.body?.videoId || "").trim();
      if (!/^\d+$/.test(id)) return json(res, 400, { error: "videoId không hợp lệ." });
      const upstream = await fetch(`https://app-api.pixverse.ai/openapi/v2/video/result/${encodeURIComponent(id)}`, {
        headers: { "API-KEY": pixverseKey, "Ai-trace-id": trace() }
      });
      const raw = await upstream.json().catch(() => ({}));
      if (!upstream.ok || raw.ErrCode !== 0) return json(res, upstream.status || 502, { error: raw.ErrMsg || "Không lấy được trạng thái PixVerse." });
      const r = raw.Resp || {};
      return json(res, 200, { ok: true, status: r.status, url: r.url || null, duration: r.duration || null, credits: r.credits ?? null });
    }

    return json(res, 400, { error: "Action không được hỗ trợ." });
  } catch (error) {
    return json(res, 500, { error: error?.message || "Internal server error" });
  }
}
