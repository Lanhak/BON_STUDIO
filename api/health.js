module.exports = function handler(_req, res) {
  res.status(200).json({
    service: "BON STUDIO",
    mode: "offline-only",
    translation_provider: "on-device",
    configured: true,
    paid_inference_apis: false,
    message: "Translation is intended to run locally in the Android app. This endpoint does not run or bill for model inference."
  });
};
