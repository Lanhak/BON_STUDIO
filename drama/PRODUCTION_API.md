# BON AI Drama Studio — Production API

## What is included

- `/drama/production.html`: mobile-first production console. Imports V1/V2 project JSON or local browser project data, saves locally, generates one episode per request, and submits scene prompts to PixVerse.
- `/api/drama`: server-side API gateway. Gemini writes episode JSON; PixVerse creates video tasks and returns asynchronous task status/results.
- API keys are read only from server environment variables. They are never requested in the browser and must never be committed to Git.

## Vercel environment variables

Set these in Vercel → Project → Settings → Environment Variables, then redeploy:

- `GEMINI_API_KEY`: Google AI Studio API key.
- `GEMINI_MODEL`: model ID enabled for your key/account. The code default is `gemini-3.8-flash`; override if that model is not enabled for the account.
- `PIXVERSE_API_KEY`: PixVerse Platform API key.

The app's health check shows whether each secret exists; it does not validate the key until a generation request is made.

## Workflow

1. Open `/drama/`, then choose **Production API**.
2. Import an existing V1/V2 JSON or use the project fields.
3. Set total episodes (1–500), write one episode at a time, and review it.
4. Select a scene prompt and send it to PixVerse. Store the returned video ID; query status until completed and open the MP4 URL.
5. Export JSON regularly. Project data is browser-local and does not sync across devices.

## Costs and limitations

- Gemini API access is subject to the account's model availability, quotas, and pricing. No unlimited free usage is promised.
- PixVerse API is a credit-metered service. Video generation can consume credits; review account pricing/balance before creating tasks.
- PixVerse task creation/status is asynchronous. The API gateway uses the official text-to-video and query-result endpoints.
- This first integration does not yet automate Dreamina website UI, image generation, TTS/lip-sync, or final CapCut/FFmpeg assembly. Character reference images and voice/audio finishing remain manual steps. These are separate integrations, not simulated buttons.
- The serverless API does not persist video IDs across browser reloads yet. Keep the returned ID while checking the task; export project data as backup.

## Official references

- Gemini API: https://ai.google.dev/gemini-api/docs
- PixVerse API: https://docs.platform.pixverse.ai/
- PixVerse text-to-video: https://docs.platform.pixverse.ai/text-to-video-generation-13016634e0
- PixVerse task status: https://docs.platform.pixverse.ai/query-task-status-43051212e0
