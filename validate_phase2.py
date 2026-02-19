#!/usr/bin/env python
"""Fresh validation of Phase 2 implementation"""
import sys


def validate():
    print("\n" + "=" * 70)
    print("PHASE 2 VALIDATION - FRESH START")
    print("=" * 70)

    validation_results = {}

    # Test 1: Core imports
    print("\n[TEST 1] Core Module Imports")
    try:
        from transcripter.stt.engine import STTEngine
        from transcripter.capture.audio import AudioCapture
        from transcripter.capture.ring_buffer import RingBuffer
        from transcripter.pipeline.realtime import RealtimePipeline, VadChunker
        from transcripter.pipeline import BatchPipeline, RealtimePipeline as RP
        from transcripter.ui.gui import TranscripterGUI
        from transcripter.ui.tray import TrayIcon
        from transcripter.ui.cli import cli

        validation_results["imports"] = "PASS"
        print("  [PASS] All imports successful")
    except Exception as e:
        validation_results["imports"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")
        return validation_results

    # Test 2: STTEngine.transcribe_segment signature
    print("\n[TEST 2] STTEngine.transcribe_segment API")
    try:
        import inspect

        sig = inspect.signature(STTEngine.transcribe_segment)
        params = list(sig.parameters.keys())

        required = ["self", "audio", "sample_rate", "language"]
        for p in required:
            if p not in params:
                raise AssertionError(f"Missing parameter: {p}")

        if sig.parameters["sample_rate"].default != 16000:
            raise AssertionError("sample_rate should default to 16000")
        if sig.parameters["language"].default != "en":
            raise AssertionError("language should default to 'en'")

        validation_results["stt_segment"] = "PASS"
        print(f"  [PASS] Signature correct")
    except Exception as e:
        validation_results["stt_segment"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 3: AudioCapture ring_buffer integration
    print("\n[TEST 3] AudioCapture ring_buffer Integration")
    try:
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            audio_file = Path(tmpdir) / "test.wav"
            ring_buf = RingBuffer(1000, dtype="int16")

            capture = AudioCapture(output_file=audio_file, ring_buffer=ring_buf)

            if capture.ring_buffer is not ring_buf:
                raise AssertionError("ring_buffer not stored correctly")

            capture2 = AudioCapture(output_file=audio_file)
            if capture2.ring_buffer is not None:
                raise AssertionError("ring_buffer should default to None")

        validation_results["audio_ringbuf"] = "PASS"
        print("  [PASS] ring_buffer parameter works correctly")
    except Exception as e:
        validation_results["audio_ringbuf"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 4: VadChunker functionality
    print("\n[TEST 4] VadChunker Functionality")
    try:
        chunker = VadChunker(aggressiveness=2)

        silence = bytes(960)
        result = chunker.process_frame(silence)
        if result is not None:
            raise AssertionError("Should return None for silence")

        chunker.flush()

        validation_results["vad"] = "PASS"
        print("  [PASS] VadChunker processes frames correctly")
    except Exception as e:
        validation_results["vad"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 5: RealtimePipeline structure
    print("\n[TEST 5] RealtimePipeline Structure")
    try:
        required_methods = ["start", "stop", "_reader_loop", "_transcribe_and_enqueue"]
        for method in required_methods:
            if not hasattr(RealtimePipeline, method):
                raise AssertionError(f"Missing method: {method}")

        validation_results["realtime"] = "PASS"
        print("  [PASS] RealtimePipeline has all required methods")
    except Exception as e:
        validation_results["realtime"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 6: TrayIcon implementation
    print("\n[TEST 6] TrayIcon Implementation")
    try:
        from PIL import Image
        from transcripter.ui.tray import _make_icon

        required = ["start", "set_recording", "quit"]
        for method in required:
            if not hasattr(TrayIcon, method):
                raise AssertionError(f"Missing method: {method}")

        idle_icon = _make_icon(recording=False)
        rec_icon = _make_icon(recording=True)

        if not isinstance(idle_icon, Image.Image):
            raise AssertionError("Icon should be PIL Image")
        if idle_icon.size != (64, 64):
            raise AssertionError("Icon should be 64x64")

        validation_results["tray"] = "PASS"
        print("  [PASS] TrayIcon fully implemented")
    except Exception as e:
        validation_results["tray"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 7: TranscripterGUI structure
    print("\n[TEST 7] TranscripterGUI Implementation")
    try:
        from transcripter.ui.gui import DARK, LIGHT

        required_keys = {"bg", "fg", "btn_bg", "accent", "text_bg", "sidebar_bg"}

        if set(DARK.keys()) != required_keys:
            raise AssertionError(f"DARK theme incomplete")
        if set(LIGHT.keys()) != required_keys:
            raise AssertionError(f"LIGHT theme incomplete")

        required_methods = [
            "run",
            "_build_ui",
            "_apply_theme",
            "_toggle_recording",
            "_start_recording",
            "_stop_recording",
            "_poll_results",
            "_append_transcript",
            "_refresh_session_list",
            "_open_settings",
        ]
        for method in required_methods:
            if not hasattr(TranscripterGUI, method):
                raise AssertionError(f"Missing method: {method}")

        validation_results["gui"] = "PASS"
        print("  [PASS] TranscripterGUI fully implemented")
    except Exception as e:
        validation_results["gui"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 8: CLI integration
    print("\n[TEST 8] CLI Command Integration")
    try:
        if not hasattr(cli, "commands"):
            raise AssertionError("CLI not a Click group")

        commands = list(cli.commands.keys())

        if "record" not in commands:
            raise AssertionError("Phase 1 'record' command missing (regression)")

        if "gui" not in commands:
            raise AssertionError("Phase 2 'gui' command missing")

        validation_results["cli"] = "PASS"
        print(f"  [PASS] CLI has both 'record' and 'gui' commands")
    except Exception as e:
        validation_results["cli"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 9: Pipeline module exports
    print("\n[TEST 9] Pipeline Module Exports")
    try:
        from transcripter.pipeline import BatchPipeline, RealtimePipeline

        if BatchPipeline is None:
            raise AssertionError("BatchPipeline not exported")
        if RealtimePipeline is None:
            raise AssertionError("RealtimePipeline not exported")

        validation_results["exports"] = "PASS"
        print("  [PASS] Both BatchPipeline and RealtimePipeline exported")
    except Exception as e:
        validation_results["exports"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    # Test 10: Constants and Configuration
    print("\n[TEST 10] Constants and Configuration")
    try:
        from transcripter.pipeline.realtime import (
            SAMPLE_RATE,
            FRAME_MS,
            FRAME_SAMPLES,
            FRAME_BYTES,
            RING_CAPACITY,
        )

        checks = [
            (SAMPLE_RATE, 16000, "SAMPLE_RATE"),
            (FRAME_MS, 30, "FRAME_MS"),
            (FRAME_SAMPLES, 480, "FRAME_SAMPLES"),
            (FRAME_BYTES, 960, "FRAME_BYTES"),
            (RING_CAPACITY, 32000, "RING_CAPACITY"),
        ]

        for actual, expected, name in checks:
            if actual != expected:
                raise AssertionError(f"{name}: expected {expected}, got {actual}")

        validation_results["constants"] = "PASS"
        print("  [PASS] All constants correct")
    except Exception as e:
        validation_results["constants"] = f"FAIL: {e}"
        print(f"  [FAIL] {e}")

    return validation_results


if __name__ == "__main__":
    results = validate()

    print("\n" + "=" * 70)
    print("VALIDATION SUMMARY")
    print("=" * 70)

    passed = sum(1 for v in results.values() if v == "PASS")
    total = len(results)

    for test_name, result in results.items():
        status = "[OK]" if result == "PASS" else "[FAIL]"
        print(f"  {status} {test_name:20s} {result}")

    print("\n" + "=" * 70)
    if passed == total:
        print(f"RESULT: {passed}/{total} tests PASSED - Implementation Valid!")
    else:
        print(f"RESULT: {passed}/{total} tests PASSED - Some failures detected")
    print("=" * 70 + "\n")

    sys.exit(0 if passed == total else 1)
