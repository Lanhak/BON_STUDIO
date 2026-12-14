module.exports = function handler(_req, res) {
  res.setHeader("Allow", "GET");
  return res.status(410).json({
    error: "cloud_translation_disabled",
    service: "BON STUDIO",
    mode: "offline-only",
    message: "Cloud translation has been disabled. Use the on-device translation engine in the Android app."
  });
};
