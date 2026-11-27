# Thali Talk walkthrough

The local MP4 under `output/video/` shows the working browser application, the Compose file in IntelliJ, and prerecorded microphone input. It opens on a family voice note and closes with the planned household flow in WhatsApp. Its narration and read-aloud excerpt use the female Indian English speaker from [Indic Tiny TTS](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-english), trained on the [IISc SPIRE Lab SYSPIN/LIMMITS corpus](https://ee.iisc.ac.in/limmitsdataset/SYSPIN-Dataset-Terms.pdf). The companion SRT contains captions.

## Record a live version

- Open `docker-compose.yml` in IntelliJ IDEA and keep the project terminal ready. Run `docker compose up`, then open `http://localhost:3000` once Uvicorn reports that it is running.
- Record the project and browser windows at 1080p. Hide personal tabs and notifications. Capture the microphone and system audio where supported. The transcript and chat replies should remain readable even with audio muted.
- To show your own dictation workflow, trigger Wispr Flow in a scratch editor or the app's **Type instead** field and keep its real on-screen indicator visible. Use Thali Talk’s own mic to show its end-to-end voice flow.
- If the mic cannot record, use the built-in sample buttons and label the audio as prerecorded.

| Approximate time | Show and say |
| --- | --- |
| 0:00–0:33 | Set up the family dinner problem and why the product is designed for WhatsApp voice notes. Introduce the working browser flow. |
| 0:33–0:47 | Show the Compose file in IntelliJ and the single startup command. Explain that the speech models run without API keys. |
| 0:47–1:09 | Speak the pantry request. Show the transcript, exclusions and three recipe options with per-serving estimates. Say “Option two.” |
| 1:09–1:29 | Let the app say the dish name, time and calories. Start the full read-aloud and use **Stop reading**. |
| 1:29–1:48 | Ask about calories for the whole dish. Use an ingredient outside the catalog to show how the app replies in chat. |
| 1:48–2:46 | Show the planned WhatsApp flow. Set up the household by voice, work through a family meal decision, forward instructions to the cook, and log what was eaten. Close on a pilot in real kitchens. |

Check playback in a logged-out browser if publishing. Keep the clip under three minutes and verify that its browser shots show the current app.
