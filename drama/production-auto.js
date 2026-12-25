(() => {
  const byId = (id) => document.getElementById(id);
  const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));
  const parent = byId("createVideo")?.parentElement;
  if (!parent || byId("autoScenes")) return;
  const button = document.createElement("button");
  button.id = "autoScenes";
  button.className = "btn";
  button.textContent = "Tự động tạo toàn bộ cảnh tập này";
  parent.appendChild(button);
  const status = (text) => { byId("videoStatus").textContent = text; };
  const poll = async (videoId) => {
    for (let n = 0; n < 90; n++) {
      await sleep(4000);
      const result = await api({ action: "video-status", videoId });
      if (Number(result.status) === 1 && result.url) return result;
      if ([7, 8].includes(Number(result.status))) throw new Error("PixVerse báo tạo video thất bại (status " + result.status + ").");
    }
    throw new Error("Đợi PixVerse quá lâu. Video ID " + videoId + " vẫn được giữ để kiểm tra lại.");
  };
  button.addEventListener("click", async () => {
    if (!byId("pixverseKey").value.trim()) { status("Hãy nhập PixVerse API Key ở mục 02 trước."); byId("pixverseKey").focus(); return; }
    const duration = Number(byId("videoSeconds").value) || 6;
    const epIndex = Number(byId("videoEp").value) || 0;
    const episode = project.episodes[epIndex];
    if (!episode || !Array.isArray(episode.scenes) || !episode.scenes.length) {
      status("Tập này chưa có kịch bản/cảnh. Hãy tạo kịch bản trước.");
      return;
    }
    const missing = episode.scenes.filter(scene => !scene.videoUrl);
    if (!missing.length) {
      status("Tất cả cảnh của tập này đã có video.");
      return;
    }
    const estimate = missing.length + " cảnh × " + duration + " giây/cảnh ở PixVerse V7 720p.";
    if (!confirm("Sẽ tạo " + estimate + "\nCredits thực tế phụ thuộc model/chất lượng và sẽ do PixVerse tính. Tiếp tục?")) return;
    button.disabled = true;
    byId("createVideo").disabled = true;
    try {
      let done = episode.scenes.length - missing.length;
      for (let i = 0; i < episode.scenes.length; i++) {
        const scene = episode.scenes[i];
        if (scene.videoUrl) continue;
        const prompt = String(scene.videoPrompt || scene.prompt || "").trim();
        if (prompt.length < 8) throw new Error("Cảnh " + (scene.sceneNumber || i + 1) + " thiếu prompt video.");
        status("Đang gửi cảnh " + (i + 1) + "/" + episode.scenes.length + " lên PixVerse V7…");
        const created = await api({
          action: "video-create", prompt,
          ratio: project.ratio || "9:16", duration,
          model: "v7", quality: "720p", generateAudio: true
        });
        scene.videoId = String(created.videoId);
        scene.videoCredits = created.credits ?? null;
        save();
        status("Đang tạo cảnh " + (i + 1) + "/" + episode.scenes.length + " · Video ID " + scene.videoId);
        const finished = await poll(scene.videoId);
        scene.videoUrl = finished.url;
        scene.videoStatus = "completed";
        done++;
        save();
        renderEpisodes();
        status("Đã xong " + done + "/" + episode.scenes.length + " cảnh. Đang tiếp tục…");
      }
      status("Hoàn tất tạo video cho tập " + (episode.episodeNumber || epIndex + 1) + ". Các link video đã lưu trong dự án.");
      const links = episode.scenes.map((scene,i) => scene.videoUrl ? '<p><a target="_blank" rel="noopener" href="' + esc(scene.videoUrl) + '">Mở video cảnh ' + (i + 1) + '</a></p>' : "").join("");
      byId("videoResult").innerHTML = links;
    } catch (error) {
      status("Tạm dừng: " + error.message + " Những cảnh đã hoàn tất vẫn được lưu; bấm lại để tiếp tục.");
    } finally {
      button.disabled = false;
      byId("createVideo").disabled = false;
    }
  });
})();