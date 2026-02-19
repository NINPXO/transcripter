"""Output writer for transcription results."""
import json
import logging
from pathlib import Path
from typing import Optional

from transcripter.stt.models import TranscriptionResult

logger = logging.getLogger(__name__)


class TranscriptWriter:
    """Writes transcription results in multiple formats."""

    def __init__(self, output_dir: Path):
        """Initialize writer.

        Args:
            output_dir: Directory to write output files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def write_all(
        self,
        result: TranscriptionResult,
        formats: Optional[list[str]] = None,
        base_name: str = "transcript",
    ) -> dict[str, Path]:
        """Write transcription in multiple formats.

        Args:
            result: Transcription result
            formats: List of formats to write (txt, srt, json, docx)
            base_name: Base name for output files

        Returns:
            Dictionary mapping format to output path
        """
        if formats is None:
            formats = ["txt", "srt"]

        outputs = {}

        for fmt in formats:
            try:
                if fmt == "txt":
                    outputs["txt"] = self.write_txt(result, base_name)
                elif fmt == "srt":
                    outputs["srt"] = self.write_srt(result, base_name)
                elif fmt == "json":
                    outputs["json"] = self.write_json(result, base_name)
                elif fmt == "docx":
                    outputs["docx"] = self.write_docx(result, base_name)
            except Exception as e:
                logger.error(f"Failed to write {fmt}: {e}")

        return outputs

    def write_txt(
        self,
        result: TranscriptionResult,
        base_name: str = "transcript",
    ) -> Path:
        """Write plain text transcript.

        Args:
            result: Transcription result
            base_name: Base filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / f"{base_name}.txt"

        with open(output_file, "w", encoding="utf-8") as f:
            f.write(result.text)

        logger.info(f"Wrote TXT: {output_file}")
        return output_file

    def write_srt(
        self,
        result: TranscriptionResult,
        base_name: str = "transcript",
    ) -> Path:
        """Write SRT subtitle file.

        Args:
            result: Transcription result
            base_name: Base filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / f"{base_name}.srt"

        with open(output_file, "w", encoding="utf-8") as f:
            for segment in result.segments:
                f.write(segment.to_srt_line())
                f.write("\n")

        logger.info(f"Wrote SRT: {output_file}")
        return output_file

    def write_vtt(
        self,
        result: TranscriptionResult,
        base_name: str = "transcript",
    ) -> Path:
        """Write VTT subtitle file.

        Args:
            result: Transcription result
            base_name: Base filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / f"{base_name}.vtt"

        with open(output_file, "w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n")
            for segment in result.segments:
                f.write(segment.to_vtt_line())
                f.write("\n")

        logger.info(f"Wrote VTT: {output_file}")
        return output_file

    def write_json(
        self,
        result: TranscriptionResult,
        base_name: str = "transcript",
    ) -> Path:
        """Write JSON metadata.

        Args:
            result: Transcription result
            base_name: Base filename

        Returns:
            Path to output file
        """
        output_file = self.output_dir / f"{base_name}.json"

        data = {
            "language": result.language,
            "duration": result.duration,
            "text": result.text,
            "segments": [
                {
                    "id": seg.id,
                    "start": seg.start,
                    "end": seg.end,
                    "text": seg.text,
                    "confidence": seg.confidence,
                }
                for seg in result.segments
            ],
        }

        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"Wrote JSON: {output_file}")
        return output_file

    def write_docx(
        self,
        result: TranscriptionResult,
        base_name: str = "transcript",
    ) -> Path:
        """Write DOCX document.

        Args:
            result: Transcription result
            base_name: Base filename

        Returns:
            Path to output file
        """
        try:
            from docx import Document
            from docx.shared import Pt
        except ImportError:
            raise ImportError("python-docx not installed")

        output_file = self.output_dir / f"{base_name}.docx"

        doc = Document()
        doc.add_heading("Transcription", level=1)

        doc.add_paragraph(f"Language: {result.language}")
        doc.add_paragraph(f"Duration: {result.duration:.1f} seconds")
        doc.add_paragraph()

        doc.add_heading("Full Text", level=2)
        doc.add_paragraph(result.text)

        doc.add_heading("Detailed Segments", level=2)
        for segment in result.segments:
            p = doc.add_paragraph()
            p.add_run(f"[{segment.start:.1f}s - {segment.end:.1f}s] ").bold = True
            p.add_run(segment.text)

        doc.save(output_file)
        logger.info(f"Wrote DOCX: {output_file}")
        return output_file
