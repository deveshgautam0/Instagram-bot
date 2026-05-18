import glob
import os
import shutil
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout

import requests
import whisper
import yt_dlp
from flask import Flask, jsonify, make_response, render_template, request
from flask_cors import CORS

from prompt import SYSTEM_PROMPT

DOWNLOADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.5-flash:generateContent"
)
DOWNLOAD_TIMEOUT = 60

app = Flask(__name__)
CORS(app)
whisper_model = None
gemini_api_key = None


def load_env_key():
    if not os.path.isfile(ENV_PATH):
        print("ERROR: .env file not found.")
        print("Create a .env file in the project root with:")
        print("  GEMINI_API_KEY=your_key_here")
        sys.exit(1)

    key = None
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                key = line.split("=", 1)[1].strip()
                break

    if not key:
        print("ERROR: GEMINI_API_KEY not found in .env file.")
        print("Add this line to your .env file:")
        print("  GEMINI_API_KEY=your_key_here")
        sys.exit(1)

    return key


def check_ffmpeg():
    if shutil.which("ffmpeg") is None:
        print("ERROR: ffmpeg is not installed or not on your PATH.")
        print()
        print("On Mac, install ffmpeg with Homebrew:")
        print("  brew install ffmpeg")
        print()
        print("If you do not have Homebrew yet:")
        print("  /bin/bash -c \"$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\"")
        sys.exit(1)


def ensure_downloads_dir():
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)


def cleanup_downloads():
    for path in glob.glob(os.path.join(DOWNLOADS_DIR, "*")):
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass


def _run_ytdlp(url, file_id):
    outtmpl = os.path.join(DOWNLOADS_DIR, f"{file_id}.%(ext)s")
    ydl_opts = {
        "format": "bestaudio",
        "outtmpl": outtmpl,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
            }
        ],
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])


def download_audio(url):
    file_id = str(uuid.uuid4())
    mp3_path = os.path.join(DOWNLOADS_DIR, f"{file_id}.mp3")

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_run_ytdlp, url, file_id)
        try:
            future.result(timeout=DOWNLOAD_TIMEOUT)
        except FuturesTimeout:
            raise RuntimeError(
                "Instagram URL could not be downloaded. The download timed out "
                "after 60 seconds. Try Manual Mode and paste the transcript directly."
            )
        except Exception as exc:
            raise RuntimeError(
                "Instagram URL could not be downloaded. This can happen with "
                "private reels or when Instagram blocks the request. "
                "Switch to Manual Mode and paste the transcript directly."
            ) from exc

    if not os.path.isfile(mp3_path):
        matches = glob.glob(os.path.join(DOWNLOADS_DIR, f"{file_id}.*"))
        for match in matches:
            if match.endswith(".mp3"):
                mp3_path = match
                break
        else:
            raise RuntimeError(
                "Instagram URL could not be downloaded. No audio file was produced. "
                "Switch to Manual Mode and paste the transcript directly."
            )

    return mp3_path


def transcribe_audio(mp3_path):
    result = whisper_model.transcribe(mp3_path)
    text = (result.get("text") or "").strip()
    if not text:
        raise RuntimeError(
            "Could not extract speech from this video. "
            "The video may have no spoken audio."
        )
    return text


def call_gemini(transcript):
    user_message = (
        "Here is the transcript. Analyse it completely and rewrite it for Kawaii.\n\n"
    f"{transcript}"
    )

    payload = {
        "system_instruction": {
            "parts": [{"text": SYSTEM_PROMPT}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_message}],
            }
        ],
        "generationConfig": {
            "temperature": 0.85,
            "maxOutputTokens": 8192,
        },
    }

    response = requests.post(
        GEMINI_URL,
        headers={
            "Content-Type": "application/json",
            "X-goog-api-key": gemini_api_key,
        },
        json=payload,
        timeout=120,
    )

    if not response.ok:
        raise RuntimeError(
            f"Gemini API request failed ({response.status_code}). "
            "Check your API key and try again."
        )

    data = response.json()
    try:
        analysis = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise RuntimeError(
            "Gemini returned no output. Check your API key and try again."
        )

    if not analysis or not analysis.strip():
        raise RuntimeError(
            "Gemini returned no output. Check your API key and try again."
        )

    return analysis.strip()


def delete_file(path):
    if path and os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyse", methods=["POST"])
def analyse():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "No URL provided."}), 400

    mp3_path = None
    try:
        mp3_path = download_audio(url)
        transcript = transcribe_audio(mp3_path)
        analysis = call_gemini(transcript)
        return jsonify({"transcript": transcript, "analysis": analysis})
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify(
            {"error": "An unexpected error occurred during analysis."}
        ), 500
    finally:
        delete_file(mp3_path)
        cleanup_downloads()


@app.route("/manual", methods=["POST"])
def manual():
    data = request.get_json(silent=True) or {}
    transcript = (data.get("transcript") or "").strip()
    if not transcript:
        return jsonify({"error": "No transcript provided."}), 400

    try:
        analysis = call_gemini(transcript)
        return jsonify({"transcript": transcript, "analysis": analysis})
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify(
            {"error": "An unexpected error occurred during analysis."}
        ), 500


if __name__ == "__main__":
    print()
    print("  Kawaii Content Framework")
    print("  ─────────────────────────")

    gemini_api_key = load_env_key()
    print("  Gemini key loaded")

    check_ffmpeg()
    print("  ffmpeg detected")

    ensure_downloads_dir()
    cleanup_downloads()

    print("  Loading Whisper model (base)...")
    whisper_model = whisper.load_model("base")
    print("  Whisper model loaded")

    print("  Server running at http://localhost:5002")
    print()

    app.run(host="127.0.0.1", port=5002, debug=False)