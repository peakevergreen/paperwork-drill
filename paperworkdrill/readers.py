"""Readers that turn a photo into text: two OCR engines through LiteParse, OCRia-1 through Ollama, and the one built into macOS."""
import platform
import re
import subprocess
import tempfile
import time
from pathlib import Path

from . import ollama

SWIFT_SOURCE = Path(__file__).with_name("apple_vision.swift")


class ReaderError(RuntimeError):
    pass


def lit_version(lit):
    try:
        return subprocess.run([lit, "--version"], capture_output=True, text=True, timeout=20).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def read_with_lit(lit, image, backend, tessdata=None, dpi=None, timeout=300):
    """Run `lit parse` on one image. `backend` is tesseract or ocria-nano. Returns (text, numbers)."""
    command = [lit, "parse", "--ocr-backend", backend, "--format", "text", "-q"]
    if tessdata:
        command += ["--tessdata-path", str(tessdata)]
    if dpi:
        command += ["--dpi", str(dpi)]
    started = time.perf_counter()
    try:
        done = subprocess.run(command + [str(image)], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        raise ReaderError(f"{type(error).__name__}: {error}") from None
    seconds = time.perf_counter() - started
    if done.returncode != 0:
        raise ReaderError((done.stderr or done.stdout).strip()[-400:])
    return done.stdout, {"seconds": round(seconds, 3)}


def strip_fence(text):
    """OCRia-1 wraps its Markdown in a code fence. Take the fence off."""
    text = text.strip()
    match = re.fullmatch(r"```[a-zA-Z]*\s*\n(.*?)\n?```", text, flags=re.S)
    return match.group(1) if match else text


def read_with_ocria(host, model, image, timeout=600):
    """Ask OCRia-1 for the page as Markdown. The model takes one page image and no instructions."""
    started = time.perf_counter()
    try:
        text, _thinking, numbers = ollama.chat(host, model, "", image=image, think="off", options={"temperature": 0, "seed": 0},
                                               timeout=timeout)
    except ollama.OllamaError as error:
        raise ReaderError(str(error)) from None
    numbers["seconds"] = round(time.perf_counter() - started, 3)
    return strip_fence(text) + "\n", numbers


def build_apple_vision():
    """Compile the small Swift program that calls the text recognizer built into macOS. Returns the program's path."""
    if platform.system() != "Darwin":
        raise ReaderError("the apple-vision reader needs macOS")
    program = Path(tempfile.gettempdir()) / "paperworkdrill-apple-vision"
    if not program.exists() or program.stat().st_mtime < SWIFT_SOURCE.stat().st_mtime:
        try:
            done = subprocess.run(["swiftc", "-O", str(SWIFT_SOURCE), "-o", str(program)], capture_output=True, text=True, timeout=900)
        except (OSError, subprocess.SubprocessError) as error:
            raise ReaderError(f"could not run the Swift compiler: {error}") from None
        if done.returncode != 0:
            raise ReaderError("could not compile apple_vision.swift: " + done.stderr.strip()[-400:])
    return program


def read_with_apple_vision(program, image, timeout=300):
    started = time.perf_counter()
    try:
        done = subprocess.run([str(program), str(image)], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        raise ReaderError(f"{type(error).__name__}: {error}") from None
    seconds = time.perf_counter() - started
    if done.returncode != 0:
        raise ReaderError(done.stderr.strip()[-400:])
    return done.stdout, {"seconds": round(seconds, 3)}
