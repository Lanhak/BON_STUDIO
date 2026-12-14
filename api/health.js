module.exports = function handler(_req, res) {
  const configured = Boolean(
    process.env.BON_API_KEY &&
    process.env.RUNPOD_API_KEY &&
    process.env.RUNPOD_ENDPOINT_ID
  );
  res.status(configured ? 200 : 503).json({
    service: "BON AI Translation Gateway",
    configured,
    provider: "RunPod Serverless",
    model: "Tencent Hy-MT2 1.8B 2-bit GGUF",
    target_language: "vi"
  });
};
