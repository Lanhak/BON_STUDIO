(() => {
  const byId = (id) => document.getElementById(id);
  const parent = byId("createVideo")?.parentElement;
  if (!parent || byId("autoScenes")) return;

  const button = document.createElement("button");
  button.id = "autoScenes";
  button.className = "btn alt";
  button.textContent = "Chuẩn bị cảnh tiếp theo";
  parent.appendChild(button);

  const status = (text) => { byId("videoStatus").textContent = text; };

  button.addEventListener("click", async () => {
    const epIndex = Number(byId("videoEp").value) || 0;
    const episode = project.episodes[epIndex];
    if (!episode || !Array.isArray(episode.scenes) || !episode.scenes.length) {
      status("Tập này chưa có kịch bản/cảnh. Hãy tạo kịch bản trước.");
      return;
    }

    const nextIndex = episode.scenes.findIndex(scene => !scene.videoUrl);
    if (nextIndex < 0) {
      status("Tất cả " + episode.scenes.length + " cảnh của tập này đã có link video.");
      return;
    }

    byId("videoScene").value = String(nextIndex);
    updateScenes();
    const scene = episode.scenes[nextIndex];
    const prompt = String(scene.videoPrompt || scene.prompt || "").trim();
    if (prompt.length < 8) {
      status("Cảnh " + (scene.sceneNumber || nextIndex + 1) + " chưa có mô tả video.");
      return;
    }

    button.disabled = true;
    try {
      await navigator.clipboard.writeText(prompt);
    } catch (e) {
      byId("videoPrompt").focus();
      byId("videoPrompt").select();
      try { document.execCommand("copy"); } catch (_) {}
    }
    window.open("https://app.pixverse.ai/", "_blank", "noopener");
    status("Đã chuẩn bị cảnh " + (nextIndex + 1) + "/" + episode.scenes.length + " và sao chép prompt. Tạo video trên PixVerse bằng credit App/Web, sau đó dán link MP4 và bấm Lưu link video. Bấm nút này để chuyển sang cảnh kế tiếp.");
    button.disabled = false;
  });
})();