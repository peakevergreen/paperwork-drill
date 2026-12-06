"""Read made-up pet vaccine records with local models and score what they read."""
import argparse
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, extract, ollama, readers
from .grade import grade_run, load_records, summary

ROOT = Path(__file__).resolve().parent.parent
READERS = ("tesseract", "ocria-nano", "ocria-1", "apple-vision")


def slug(model):
    return re.sub(r"[^a-z0-9.]+", "-", model.lower()).strip("-")


def _machine():
    """What the run was done on. No host name, user name or path is recorded."""
    info = {"platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version()}
    for label, command in (("chip", ["sysctl", "-n", "machdep.cpu.brand_string"]), ("memory_bytes", ["sysctl", "-n", "hw.memsize"])):
        try:
            value = subprocess.run(command, capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            value = ""
        if value:
            info[label] = int(value) if value.isdigit() else value
    return info


def _log_step(run, step):
    path = run / "run.json"
    log = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"kit_version": __version__, "machine": _machine(), "steps": []}
    log["steps"].append(step)
    path.write_text(json.dumps(log, indent=1) + "\n", encoding="utf-8")


def _chosen(args):
    cases, _key = load_records(args.records)
    if args.only:
        cases = [case for case in cases if case["image"] in set(args.only)]
    return cases[:args.limit] if args.limit else cases


def _save_numbers(folder, numbers):
    path = folder / "_numbers.json"
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    kept.update(numbers)
    path.write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _memory(args, measured):
    """Note how much memory Ollama says the model holds, and unload the model when that passes --unload-above.

    Some runners keep more memory with every request. Unloading now and then keeps a long batch inside the machine's memory.
    """
    wanted = {args.model, args.model + ":latest"}
    try:
        held = next((item["memory_bytes"] for item in ollama.loaded(args.host) if item["name"] in wanted), None)
    except ollama.OllamaError:
        held = None
    measured["in_memory_bytes"] = held
    if args.unload_above and held and held > args.unload_above * 1e9:
        ollama.unload(args.host, args.model)
        measured["unloaded_after"] = True


def _progress(done, total, image, note):
    print(f"[{done}/{total}] {image}: {note}", file=sys.stderr, flush=True)


def command_read(args):
    """Photo to text."""
    folder = args.run / "text" / args.reader
    folder.mkdir(parents=True, exist_ok=True)
    cases, numbers, failed = _chosen(args), {}, {}
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    program = readers.build_apple_vision() if args.reader == "apple-vision" else None
    for count, case in enumerate(cases, 1):
        target, image = folder / f"{case['image']}.txt", Path(args.records) / case["file"]
        if target.exists() and not args.redo:
            continue
        try:
            if args.reader == "ocria-1":
                text, measured = readers.read_with_ocria(args.host, args.model, image, args.timeout)
            elif args.reader == "apple-vision":
                text, measured = readers.read_with_apple_vision(program, image, args.timeout)
            else:
                text, measured = readers.read_with_lit(args.lit, image, args.reader, args.tessdata, args.dpi, args.timeout)
        except readers.ReaderError as error:
            failed[case["image"]] = str(error)
            _progress(count, len(cases), case["image"], f"failed: {error}")
            continue
        target.write_text(text, encoding="utf-8")
        if args.reader == "ocria-1":
            _memory(args, measured)
        numbers[case["image"]] = measured
        _save_numbers(folder, {case["image"]: measured})  # after every image, so a stopped step keeps its timings
        _progress(count, len(cases), case["image"], f"{measured['seconds']} s, {len(text)} characters")
    _save_numbers(folder, numbers)
    step = {"step": "read", "reader": args.reader, "started": started, "images_done": len(numbers), "failed": failed}
    if args.reader == "ocria-1":
        step.update(model=ollama.model_card(args.host, args.model), ollama=ollama.version(args.host), in_memory=ollama.loaded(args.host),
                    unload_above_gb=args.unload_above)
        if not args.keep_loaded:
            ollama.unload(args.host, args.model)
    elif args.reader != "apple-vision":
        step.update(liteparse=readers.lit_version(args.lit), dpi=args.dpi or "LiteParse default")
    _log_step(args.run, step)
    return {"reader": args.reader, "read": len(numbers), "failed": len(failed), "folder": str(folder)}


def command_ask(args, source):
    """Text to fields (source is a reader's name) or photo to fields (source is None)."""
    if source and not (args.run / "text" / source).is_dir():
        raise ValueError(f"no text folder for {source!r} in this run; run `read` first or put your own .txt files in text/{source}/")
    name = args.name or f"{source or 'photo'}+{slug(args.model)}" + ("" if args.think == "off" else f"+think-{args.think}")
    folder = args.run / "fields" / name
    (folder / "_raw").mkdir(parents=True, exist_ok=True)
    cases, numbers, failed = _chosen(args), {}, {}
    num_predict = args.num_predict or (1024 if args.think == "off" else 8192)
    num_ctx = args.num_ctx or (8192 if source else 16384)
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    for count, case in enumerate(cases, 1):
        image_id, target = case["image"], folder / f"{case['image']}.json"
        if target.exists() and not args.redo:
            continue
        try:
            if source:
                text_path = args.run / "text" / source / f"{image_id}.txt"
                if not text_path.exists():
                    raise ollama.OllamaError(f"no text from {source} for this image; run `read {source}` first")
                prompt, image = extract.PROMPT_FOR_TEXT.format(text=text_path.read_text(encoding="utf-8").strip()), None
            else:
                prompt, image = extract.PROMPT_FOR_PHOTO, Path(args.records) / case["file"]
            fields, raw, thinking, measured = extract.ask(args.host, args.model, prompt, image, args.think, args.answer_format,
                                                           num_ctx, num_predict, args.timeout)
        except ollama.OllamaError as error:
            failed[image_id] = str(error)
            _progress(count, len(cases), image_id, f"failed: {error}")
            continue
        (folder / "_raw" / f"{image_id}.txt").write_text(raw, encoding="utf-8")
        if thinking:
            (folder / "_raw" / f"{image_id}.thinking.txt").write_text(thinking, encoding="utf-8")
        measured["usable_answer"] = fields is not None
        _memory(args, measured)
        numbers[image_id] = measured
        _save_numbers(folder, {image_id: measured})
        # An answer with no usable JSON is saved as null: the grader counts it as five empty fields.
        target.write_text(json.dumps(fields, indent=1) + "\n", encoding="utf-8")
        _progress(count, len(cases), image_id, f"{measured['seconds']} s" + ("" if fields else ", no usable JSON"))
    _save_numbers(folder, numbers)
    _log_step(args.run, {"step": "extract" if source else "look", "pipeline": name, "source": source or "photo", "started": started,
                         "model": ollama.model_card(args.host, args.model), "ollama": ollama.version(args.host), "think": args.think,
                         "answer_format": args.answer_format, "options": {"temperature": 0, "seed": 0, "num_ctx": num_ctx, "num_predict": num_predict},
                         "images_done": len(numbers), "failed": failed, "in_memory": ollama.loaded(args.host),
                         "unload_above_gb": args.unload_above})
    if not args.keep_loaded:
        ollama.unload(args.host, args.model)
    return {"pipeline": name, "answered": len(numbers), "failed": len(failed), "folder": str(folder)}


def _shared(parser, model=None):
    parser.add_argument("--run", type=Path, required=True, help="Folder for this run's outputs")
    parser.add_argument("--records", type=Path, default=ROOT / "records", help="Folder with cases.json and photos/")
    parser.add_argument("--only", nargs="+", metavar="IMAGE", help="Only these image IDs")
    parser.add_argument("--limit", type=int, help="Only the first N images")
    parser.add_argument("--redo", action="store_true", help="Redo images that already have an output")
    parser.add_argument("--timeout", type=float, default=600.0, help="Seconds allowed per image")
    parser.add_argument("--host", default="http://127.0.0.1:11434", help="Ollama address")
    parser.add_argument("--keep-loaded", action="store_true", help="Leave the model in memory when the step ends")
    parser.add_argument("--unload-above", type=float, metavar="GB",
                        help="Unload the model whenever Ollama reports it holding more than this many GB (it reloads on the next image)")
    if model is not False:
        parser.add_argument("--model", required=model is None, default=model, help="Ollama model name")


def _asking(parser):
    parser.add_argument("--think", default="off", help="off, on, default, or a level the model accepts such as low or high")
    parser.add_argument("--answer-format", choices=("schema", "json", "none"), default="schema",
                        help="How Ollama is asked to shape the reply: a JSON schema, any JSON, or no constraint")
    parser.add_argument("--num-ctx", type=int, help="Context length (default 8192 for text, 16384 for photos)")
    parser.add_argument("--num-predict", type=int, help="Reply length limit (default 1024, or 8192 with thinking)")
    parser.add_argument("--name", help="Pipeline name, when the default is not wanted")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="paperworkdrill", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List the test images")
    commands.add_parser("prompts", help="Print the two prompts the models are given")
    read = commands.add_parser("read", help="Photo to text with an OCR reader")
    read.add_argument("reader", choices=READERS)
    _shared(read, model="llamaindex/ocria-1")
    read.add_argument("--lit", default="lit", help="Path to the LiteParse command")
    read.add_argument("--tessdata", help="Tesseract language data folder, when LiteParse should not fetch its own")
    read.add_argument("--dpi", type=int, help="Rendering DPI for LiteParse (its default differs by engine)")
    pull = commands.add_parser("extract", help="Reader text to the five fields with a local model")
    pull.add_argument("source", help="Which reader's text to use: a folder under <run>/text/, your own included")
    _shared(pull)
    _asking(pull)
    look = commands.add_parser("look", help="Photo straight to the five fields with a local vision model")
    _shared(look)
    _asking(look)
    grade = commands.add_parser("grade", help="Grade every reader and pipeline in a run folder")
    grade.add_argument("run", type=Path)
    grade.add_argument("--records", type=Path, default=ROOT / "records")
    grade.add_argument("--json", action="store_true", help="Print the full graded report as JSON")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            cases, key = load_records(ROOT / "records")
            for case in cases:
                entry = key[case["image"]]
                blocked = f" ({entry['blocked_by']})" if entry["blocked_by"] else ""
                print(f"{case['image']:<12} {entry['kind']:<17} {entry['condition']}{blocked}")
            return 0
        if args.command == "prompts":
            print(extract.PROMPT_FOR_TEXT.format(text="<the reader's text goes here>"), "\n" + "-" * 60 + "\n", extract.PROMPT_FOR_PHOTO, sep="")
            return 0
        if args.command == "grade":
            if not args.run.is_dir():
                raise ValueError("no such run folder")
            report = grade_run(args.run, args.records)
            (args.run / "graded.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
            print(json.dumps(report, indent=1) if args.json else summary(report))
            return 0
        args.run.mkdir(parents=True, exist_ok=True)
        if args.command == "read":
            result = command_read(args)
        else:
            result = command_ask(args, args.source if args.command == "extract" else None)
    except BrokenPipeError:
        return 0
    except (OSError, ValueError, ollama.OllamaError, readers.ReaderError) as error:
        print(f"paperworkdrill: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=1))
    return 0
