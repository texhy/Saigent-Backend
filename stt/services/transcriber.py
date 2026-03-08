import logging
import os
import shutil
import subprocess
import tempfile

from django.conf import settings

logger = logging.getLogger(__name__)

_model = None


def _ffmpeg_available() -> bool:
    """Return True if ffmpeg is on PATH (required for reliable audio/video conversion)."""
    return bool(shutil.which("ffmpeg"))


def _get_model():
    """Lazy-load the WhisperModel singleton so startup isn't blocked."""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        model_name = getattr(settings, 'STT_MODEL', 'small')
        device = getattr(settings, 'STT_DEVICE', 'cpu')
        logger.info(f"🎙️ Loading Whisper model: {model_name} on {device}")
        _model = WhisperModel(model_name, device=device)
        logger.info(f"✅ Whisper model loaded")
    return _model


def _convert_to_wav(input_path: str) -> str | None:
    """
    Convert any audio/video file to 16 kHz mono WAV using ffmpeg.
    Returns the path to the temporary WAV file, or None on failure.
    The caller is responsible for deleting the temp file.
    """
    if not _ffmpeg_available():
        logger.error(
            "❌ ffmpeg not found in PATH. Install it for reliable audio transcription "
            "(e.g. Ubuntu/Debian: sudo apt install ffmpeg)"
        )
        return None
    try:
        fd, wav_path = tempfile.mkstemp(suffix='.wav')
        os.close(fd)
        result = subprocess.run(
            [
                'ffmpeg', '-y',
                '-i', input_path,
                '-ar', '16000',
                '-ac', '1',
                '-f', 'wav',
                wav_path,
            ],
            capture_output=True,
            timeout=60,
        )
        if result.returncode != 0:
            logger.error(f"❌ ffmpeg conversion failed: {result.stderr.decode()[:500]}")
            if os.path.exists(wav_path):
                os.unlink(wav_path)
            return None
        return wav_path
    except FileNotFoundError:
        logger.error("❌ ffmpeg not found. Install it (e.g. sudo apt install ffmpeg).")
        return None
    except Exception as e:
        logger.error(f"❌ Audio conversion error: {e}")
        return None


def transcribe_audio(file_path: str) -> str:
    """
    Transcribe an audio file to text using faster-whisper.

    Accepts any format ffmpeg supports (MP4/AAC, OGG, MP3, WAV, etc.).
    Returns the full transcribed text, or an empty string on failure.
    """
    abs_path = file_path
    if not os.path.isabs(file_path):
        abs_path = os.path.join(settings.MEDIA_ROOT, file_path)

    if not os.path.exists(abs_path):
        logger.error(f"❌ Audio file not found: {abs_path}")
        return ""

    logger.info(f"🎙️ Transcribing audio: {abs_path}")

    wav_path = None
    try:
        model = _get_model()

        # Convert to 16 kHz WAV for reliable decoding
        wav_path = _convert_to_wav(abs_path)
        transcribe_path = wav_path or abs_path

        segments, info = model.transcribe(transcribe_path)
        text = " ".join(seg.text.strip() for seg in segments).strip()

        logger.info(f"✅ Transcription complete ({info.language}, "
                     f"{info.duration:.1f}s): '{text[:120]}...'")
        return text

    except Exception as e:
        logger.error(f"❌ Transcription failed for {abs_path}: {e}", exc_info=True)
        return ""
    finally:
        if wav_path and os.path.exists(wav_path):
            os.unlink(wav_path)
