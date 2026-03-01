from pathlib import Path
from tempfile import NamedTemporaryFile


def transcribe_media_bytes(media_bytes: bytes, model_size: str = "base") -> tuple[bool, str]:
    if not media_bytes:
        return False, "No media bytes received."

    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception as exc:
        return (
            False,
            f"faster-whisper is not installed in this environment: {exc}",
        )

    model_name = (model_size or "base").strip().lower()
    if model_name not in {"tiny", "base", "small"}:
        model_name = "base"

    try:
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
    except Exception as exc:
        return False, f"Failed to load Whisper model '{model_name}': {exc}"

    try:
        with NamedTemporaryFile(delete=False, suffix=".webm") as tmp_file:
            tmp_file.write(media_bytes)
            tmp_path = Path(tmp_file.name)

        segments, _ = model.transcribe(str(tmp_path), vad_filter=True, beam_size=2)
        text = " ".join((seg.text or "").strip() for seg in segments).strip()
        tmp_path.unlink(missing_ok=True)
    except Exception as exc:
        return False, f"Transcription failed: {exc}"

    if not text:
        return False, "No transcription text produced from media."
    return True, text
