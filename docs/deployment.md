# Deployment and compatibility

## Run from a clone

Install Docker Desktop or Docker Engine with the Compose plugin. Run `docker compose up` from the repository root, then open http://localhost:3000 after Uvicorn reports it is running. Python, Node.js, a GPU, accounts, tokens and a local environment file are unnecessary on the host. On the first build, Docker needs access to public ECR, Debian, PyPI and Hugging Face. This is a single container with architecture-specific dependencies selected by Docker. Prefer native arm64 on Apple Silicon and native x86-64 on Intel or AMD machines. No application architecture override is needed.

| Risk | What to check |
| --- | --- |
| The first build cannot fetch downloads | Confirm the Docker VM can access the registries and package/model hosts. Once built, the container can run with internet access disabled. |
| Speech is slow or times out | Use Docker’s native architecture. The emulated x86 profile on an Apple Silicon Mac exceeded the speech deadline. Allow Docker at least 2 GB of memory and avoid running CPU-intensive work during the demo. |
| The browser cannot use the mic | Open localhost on the Docker host or an HTTPS URL when remote. Allow the mic, or use **Try sample recording** and **Try sample voice choice**. In Firefox, **Reload and retry microphone** starts a new chat and asks again. If a saved block persists, use the permissions icon beside the URL and click × next to **Use the microphone**, then tap the mic. **Type instead** also works. |
| Speech mishears mixed wording | Pick the appropriate speech mode. Use **Edit transcript** or repeat the request. Check the exclusions shown above the recipe choices. |
| Something else is on port 3000 | Stop the other service or change the left-hand port in `docker-compose.yml` and use the new localhost URL. |
| Browser or host is unfamiliar | Try a cold build from a fresh clone, then run both built-in samples and play the reply on the exact machine. Mobile layout checks are distinct from device microphone tests. |

For a same-network phone, the machine’s plain HTTP LAN address can open the UI, but most browsers require HTTPS to use its microphone.

## Tested here

| Environment | Verified |
| --- | --- |
| Chrome and Brave on macOS | Recording pipeline with a prerecorded microphone feed, recipe selection, nutrition follow-up, transcript editing, mic-denial fallback, and 390 px viewport. |
| Safari and Firefox on macOS | The two built-in audio samples transcribe and open the matching recipe. |
| Native arm64 Docker | Full API smoke test, including both speech models with container networking disabled. |
| x86-64 Docker | Image builds. The x86 VM on this Mac is emulated, so it does not establish performance on a native Intel or AMD host. |

## Public hosting

- [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) serves static files. It can host a landing page linking to the app. This build’s speech and recipe endpoints require the Docker server.
- [OCI Always Free ARM](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) is a candidate for a stable public link with zero compute charges under the published limits. It needs an eligible account, regional capacity, Docker and an HTTPS front end. Idle instances may be reclaimed. Use a dedicated demo instance and test from a phone before sharing.
- [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) can provide a temporary public HTTPS URL for an already-running local app. The app and tunnel must stay running. The URL can change and carries no uptime guarantee. Use this for a supervised preview. With the app running and `cloudflared` installed, the command is `cloudflared tunnel --url http://localhost:3000`.
- [Render Free](https://render.com/docs/free) and [Koyeb Free](https://www.koyeb.com/docs) accept containers but their 512 MB and 0.1 vCPU free instances are too tight to rely on for two speech models without a successful cold-start and memory test. [Hugging Face Docker Spaces](https://huggingface.co/docs/hub/en/spaces-overview) has a free CPU hardware tier, but Hugging Face currently says creating a Docker Space requires a paid plan.

Before sharing a public link, test it in a logged-out browser, play the female voice, retry after idle, and try two visitors at once. Keep the local Compose path available when a free preview is asleep.
