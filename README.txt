WHAT THIS IS
────────────
Kawaii Content Breakdown Tool is a local web app that helps you study
successful Instagram Reels. Paste a Reel link or a transcript, and the tool
transcribes the audio (when using a URL), then uses AI to produce a full
psychological breakdown of the original, a rewritten script for the Kawaii
brand, and a ready-to-use content card with caption and hashtags. Everything
runs on your Mac. Nothing is uploaded to a third-party server except the
transcript sent to Google's Gemini API for analysis.


BEFORE YOU START
────────────────
You need all of the following on your Mac:

  • macOS with Terminal (built in)
  • Python 3.8 or higher (python3)
  • pip3 (usually comes with Python)
  • Homebrew (recommended) — https://brew.sh
  • ffmpeg (required for audio extraction)

Install Homebrew (if you do not have it yet):
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

Install ffmpeg:
  brew install ffmpeg

Check that ffmpeg is available:
  ffmpeg -version

You also need a free Gemini API key from Google AI Studio:
  https://aistudio.google.com/apikey

Note: macOS often uses port 5000 for AirPlay Receiver. This tool runs on
port 5002 instead. If AirPlay is on, you can leave it as is.


SETUP
─────
1. Open Terminal (Applications → Utilities → Terminal)

2. Go to the project folder:
     cd ~/Desktop/Kawaii\ Tool

3. Install Python dependencies:
     pip3 install -r requirements.txt

   Note: The first run downloads the Whisper "base" model (~150 MB).
   This happens automatically when you start the server.

4. Create a file called .env in the project folder (same level as server.py)

5. Open .env in TextEdit or any editor and add exactly one line:
     GEMINI_API_KEY=your_key_here
   Replace your_key_here with your actual Gemini API key. No quotes needed.

6. Start the server:
     python3 server.py

   Wait until you see "Server running at http://localhost:5002"

7. Open Safari or Chrome and go to:
     http://localhost:5002


USING THE TOOL
──────────────
URL Mode is the default. Paste a public Instagram Reel URL into the input field
and click Analyse. The tool downloads the audio, transcribes it with Whisper,
sends the text to Gemini, and displays the full breakdown. Processing can take
one to three minutes depending on video length and your Mac.

Manual Mode is the fallback when URL download fails. Click the MANUAL MODE tab,
paste the spoken words or transcript from the video into the large text box,
and click Analyse Transcript. This skips download and transcription and sends
your text directly to Gemini. Use this for private Reels, blocked downloads,
or when Instagram prevents the tool from fetching the video.

To stop the server: click inside the Terminal window and press Control+C.


IF IT BREAKS
────────────
1. "ffmpeg is not installed"
   Install it with Homebrew:
     brew install ffmpeg
   Quit and reopen Terminal, then run python3 server.py again.

2. ".env file not found" or "GEMINI_API_KEY not found"
   In Terminal, from the project folder:
     touch .env
     open -e .env
   Add: GEMINI_API_KEY=your_key_here (no spaces around the equals sign)

3. "Instagram URL could not be downloaded"
   The Reel may be private, age-restricted, or Instagram blocked the request.
   Switch to Manual Mode, watch the Reel, copy what is said, and paste the
   transcript into the text box instead.

4. "Could not reach the server" or the page will not load
   Make sure the server is still running in Terminal (python3 server.py).
   Use http://localhost:5002 — not port 5000 (often used by AirPlay on Mac).

5. "command not found: python3" or "command not found: pip3"
   Install Python from https://www.python.org/downloads/macos/
   Or with Homebrew: brew install python
