# Tinig Studio

Your own voice studio that runs on your PC: text to speech, voice design, voice cloning, transcription and dubbing, in Tagalog, English and 28 other languages. It's free, works without an internet connection after setup, and keeps your recordings and voices on your PC.

## What you need

- Windows 10 or 11
- An NVIDIA graphics card with **8 GB of graphics memory or more** (RTX 3060 12 GB, 3070, 4060 Ti, 4070 and up). With less, it still runs, but slowly.
- About 20 GB of free disk space
- Internet for the first setup and the first run (to download the AI models)

Not sure which graphics card you have? Press Ctrl + Shift + Esc, open the **Performance** tab, and click **GPU**. The name and "Dedicated GPU memory" are shown at the top right.

## Install (once)

1. Unzip this folder somewhere simple, like `C:\Tinig`. Avoid folders with spaces or OneDrive.
2. Double-click **install.bat**. It installs its own copy of Python and the AI libraries into this folder. This takes 10 to 30 minutes.
3. When it says "Done", close the window.

## Use it

Double-click **start.bat**. Your browser opens Tinig Studio at `http://127.0.0.1:7860`. Keep the black window open while you work, and close it when you're done.

The first time you use each feature, its AI model downloads into the `models` folder: about 5 GB for speech, 1.6 GB for transcription and 2.5 GB for translation. After that, it starts in seconds.

**Check that it works on your PC:** after installing, double-click **test.bat**. It speaks a Tagalog and an English sentence with the real AI models, designs a voice, clones a voice, then listens to the speech with the transcription model and checks the words match what was written. It ends with "9 of 9 checks passed" and saves the test audio in `data\selftest` so you can hear the quality. If anything fails, send `data\selftest\report.txt` to Claude.

**Just want to look around?** **start-test-mode.bat** opens the app with fake beeping audio and no AI models.

## Unlimited

There are no credits, no character limits and no monthly caps. Everything runs on your graphics card, so the only limits are your PC's speed and disk space. Scripts of any length are split into natural parts and joined back together, so a full audiobook chapter works. Press **Stop** under any running job to cancel it. Jobs run one at a time, and any you start while one is running wait their turn.

### Features

| Screen | What it does |
|---|---|
| Text to speech | Write a script, pick a voice, set the delivery ("excited, a little fast"), speed and quality. Long scripts are split into natural sentences automatically. Write `[pause 1s]` for a pause. Press Ctrl + Enter to generate. |
| Voice library | All your voices. On first open, click **Create starter voices** for six ready-made voices: three Filipino and three English. |
| Design a voice | Describe a voice that doesn't exist ("an old Filipino fisherman, slow and husky") and pick the best of three takes. |
| Clone a voice | Record yourself in the browser or upload a clip of 10 to 30 seconds. Tinig cleans it, writes down what was said, and saves the voice. |
| Transcribe | Audio or video to text, with SRT and VTT subtitles to download. |
| Dub | Upload a video and choose a language. Check and edit the translation line by line, then render. You get the dubbed video, the audio and subtitles. |
| History | Everything you've made, ready to replay or download as MP3 or WAV. |

All files are saved in the `data` folder.

## Getting the best quality

- **Cloning:** use a quiet room and a phone held about a hand's width from your mouth. Talk the way you want the voice to sound. 20 seconds of expressive speech beats 60 seconds of flat reading.
- **Quality setting:** "Best" uses twice the steps of "Balanced". Use it for final exports.
- **Delivery notes** work best when short and concrete: "whispering, slow", "laughing, excited", "serious news anchor".
- **If a take sounds off**, generate it again. Each take is slightly different, just like ElevenLabs.
- **Taglish** works. Write it the way you'd say it.

## How close is it to ElevenLabs?

| Feature | Compared with ElevenLabs |
|---|---|
| Transcription (Whisper) | About the same |
| Text to speech, English | Very close |
| Text to speech, Tagalog | Good. ElevenLabs is a bit more natural with Filipino rhythm. |
| Voice design | Good. Generate a few takes and keep the best. |
| Voice cloning | Good from a clean sample. ElevenLabs' paid "Professional" clones (trained on hours of audio) are still better. |
| Dubbing | Works. ElevenLabs separates background music from the voice. Tinig keeps a quiet copy of the original audio underneath instead. |

Not included: sound effects, music generation, live voice changing and phone agents.

## Models and licenses

- **VoxCPM2** by OpenBMB (speech, design, cloning): Apache 2.0, free for any use
- **Whisper large-v3-turbo** by OpenAI (transcription): MIT, free for any use
- **NLLB-200** by Meta (translation for dubbing): CC-BY-NC 4.0, **non-commercial only**. For paid client work, check and rewrite the translations yourself, or ask Claude to swap in a commercial-friendly translator.

Only clone voices you own or have permission to use, and don't use the app to impersonate anyone.

## Problems

- **"No NVIDIA graphics card found"**: update your NVIDIA driver from nvidia.com, restart the PC, then run install.bat again.
- **"CUDA out of memory"**: close games, browsers with many tabs and other GPU apps. Tinig already unloads one model before loading another when graphics memory is under 14 GB.
- **The page won't open**: make sure the start.bat window is still open, then go to `http://127.0.0.1:7860`.
- **Install failed**: run install.bat again. It retries with a lighter setup automatically. If it still fails, copy the red error text and send it to Claude.
- **Start over**: delete the `.venv` folder and run install.bat again. Your voices and files in `data` are kept.
