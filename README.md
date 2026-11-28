# Thali Talk

Speak tonight’s dinner request in one chat. Thali Talk suggests Indian vegetarian dishes, then opens a measured recipe when you say an option number.

## Start the app

With Docker and the Docker Compose plugin running, use this from the repository root:

```sh
docker compose up
```

Open [http://localhost:3000](http://localhost:3000) on the computer running Docker when the terminal displays that link. The same command picks up code changes on later runs and reuses Docker’s cached model and dependency layers when available.

The first build needs internet access to fetch Python dependencies and the bundled speech recognition and read-aloud models. Build time depends on your connection. After the image is built, the app transcribes on the container’s CPU without a cloud inference call. The default startup uses no API keys, accounts, app environment variables, or `.env` file. On Apple Silicon, use a native ARM Docker profile. Running an emulated x86 Docker VM can make transcription slow enough to time out.

## Try dinner by voice

1. Press the microphone, allow access, say **“Dinner for two. We have paneer and palak. No onion or garlic.”** and press the microphone again to stop.
2. The app should identify paneer and spinach and exclude onion and garlic. It offers Palak Paneer Bhurji, Palak and Paneer Chilla, and Palak Paneer.
3. Press the microphone and say **“Option two.”** You should get the Palak and Paneer Chilla recipe for two, with measured ingredients and cooking steps.
4. Say **“Start over.”** Try **“Dinner for four. We have potatoes and chickpeas. No garlic.”** Aloo Chana Chaat should rank first.

If the mic is blocked or unavailable, select **Try sample recording**, then **Try sample voice choice**. These prerecorded utterances run through the real speech model and planner. The clips were generated with [Piper’s LJSpeech voice](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD). You can also select **Type instead** or choose a dish by tapping its card. Read-aloud replies use a bundled female Indian English voice. All results also appear as text. Use **Stop reading** to end the full read-aloud at any time.

Browser recording needs localhost or an HTTPS origin. If Firefox blocks the mic, **Reload and retry microphone** starts a fresh chat and asks again. If Firefox saved the block, click the permissions icon beside the address and clear **Use the microphone**, then tap the mic. You can also cancel a pending request or use typed input and samples while waiting. The app records short clips only while listening and discards audio after processing. When hosted, audio goes to that instance for transcription.

If you’ve allowed the microphone on the site but the browser still can’t find it, check your device’s microphone permissions and try **Retry microphone**. On macOS, go to **System Settings → Privacy & Security → Microphone** and check that your browser is enabled. You can check the input device under **System Settings → Sound → Input**.

## What Thali Talk supports

- One dinner for 1–8 people, using a curated catalog of 11 vegetarian Indian dishes. The app ranks dishes by how many pantry ingredients they use and lists extras separately.
- Short English requests with Indian food names. Choose **Hindi / Hinglish** under **Speech** for phrases such as “Aaj dinner ke liye paneer aur palak hai” or “Doosra option.” This mode uses Whisper’s Hindi decoding, which may render mixed speech in Hindi script, Roman script, or English. The recipe catalog and read-aloud replies are in English.
- Editable transcripts. Select **Edit transcript**, fix the wording, and send it again. You can also rerecord. When a request is unclear or outside the catalog, the assistant replies in the chat with an example to try.
- Approximate calories and protein per serving. After choosing a recipe, ask “What will be the total calorie count of this dish?” for both the full recipe and the per-serving estimate.
- Recipe sharing. Select **Copy recipe** to get the cooking time, servings, measured ingredients, and numbered steps in a format you can paste into WhatsApp.
- Explicit ingredient preferences, such as no onion or garlic. An unknown exclusion or request involving an allergy or fast prompts clarification. The demo is for ordinary preferences.
- Audio recognition with [Faster Whisper](https://github.com/SYSTRAN/faster-whisper) and the [multilingual Whisper base model](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66), using CPU integer inference. The recipe catalog and rules live in the repo. The app keeps only the current dinner in the browser tab.

## Model and nutrition credits

- Speech recognition uses the [Faster Whisper base model](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66). Read aloud uses [Indic Tiny TTS: Indian English](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-english) by Sulabh Katiyar, trained on the [IISc SPIRE Lab SYSPIN/LIMMITS corpus](https://ee.iisc.ac.in/limmitsdataset/SYSPIN-Dataset-Terms.pdf). [Model and dependency licenses](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-english/blob/eea5d4a578c0f18173825a037487cf9c47ed4247/LICENSE.md).
- Nutrition scales the catalog quantities against [USDA FoodData Central SR Legacy](https://fdc.nal.usda.gov/download-datasets/) reference values and an [Amul paneer label](https://old.amul.com/products/amul-tinpaneer-info.php). Estimates count the recipe’s oil and use cooked, drained values for chickpeas and dry values for rice and lentils. A serving is one equal portion of the recipe. The app does not infer cooked portion weight or individual dietary needs.

## Project guides

- [Product vision and roadmap](docs/product-vision.md)
- [Hosting options and compatibility](docs/deployment.md)
- [Recording guide](docs/recording-guide.md) · [Walkthrough and captions](output/video/) · [Pitch deck (PDF)](output/pdf/thali-talk-pitch.pdf)

## Verify the build

With the app running, the following optional checks use Python's standard library on your machine:

```sh
python3 -m unittest discover -s tests -v
python3 tests/smoke.py
```

The smoke test sends the same bundled meal and choice recordings through the actual API and checks the result, a second dinner, malformed audio handling, and the bundled read-aloud endpoint. Stop the foreground Compose run with Ctrl+C.
