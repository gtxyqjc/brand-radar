"""Offline Argos model inference for English titles; the archive is the translation cache."""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import tempfile
from zipfile import ZipFile

MODEL_ID = "argos-en-zh-1.9"
PACKAGE_SHA = "433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab"
HAN = re.compile(r"[\u3400-\u9fff]")
WORD = re.compile(r"[A-Za-z]{2,}")
PROPER_NAMES = ("iPhone", "iPad", "MacBook", "Apple Watch", "AirPods", "PlayStation", "App Store", "Apple Music", "Apple TV", "Mophie", "Juice Pack Extreme", "Star Wars", "Harry Potter", "Pokémon", "Snoopy")


def mostly_chinese(title):
    return len(HAN.findall(title)) >= 3 and len(HAN.findall(title)) * 2 >= len(WORD.findall(title))


def protected_segments(title, glossary, translate):
    terms = sorted({term for term in glossary if term.isascii() and len(term) >= 3}, key=lambda term: (-len(term), term))
    if not terms:
        return translate(title)
    pattern = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(map(re.escape, terms)) + r")(?![A-Za-z0-9])", re.I)
    parts = pattern.split(title)
    result = [part if index % 2 else (translate(part.strip()) if WORD.search(part) else part)
              for index, part in enumerate(parts) if part]
    return re.sub(r" {2,}", " ", " ".join(result)).strip()


def pending(item):
    return not item.get("titleZh") and item.get("translationModel") != MODEL_ID and bool(WORD.search(item["title"])) and not mostly_chinese(item["title"])


def translate_snapshot(snapshot, translate, glossary):
    translated = 0
    for item in snapshot["articles"]:
        title = item["title"]
        if not pending(item):
            continue
        try:
            candidate = protected_segments(title, glossary, translate)
            if not HAN.search(candidate):
                continue
            item["titleZh"] = candidate
            item["translationModel"] = MODEL_ID
            translated += 1
        except (RuntimeError, ValueError) as error:
            logging.warning("%s: translation failed (%s); keeping original", item["id"], type(error).__name__)
    return translated


def backend(package, directory):
    import ctranslate2
    import sentencepiece as spm

    with package.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != PACKAGE_SHA:
        raise ValueError("Argos model checksum mismatch")
    with ZipFile(package) as archive:
        for file in archive.infolist():
            if Path(file.filename).is_absolute() or ".." in Path(file.filename).parts:
                raise ValueError("unsafe path in model archive")
        archive.extractall(directory)
    model = next(directory.glob("*/model/model.bin")).parent
    root = model.parent
    tokenizer = root / "sentencepiece.model"
    if tokenizer.exists():
        source_processor = target_processor = spm.SentencePieceProcessor(model_file=str(tokenizer))
    else:
        source_processor = spm.SentencePieceProcessor(model_file=str(root / "source.spm"))
        target_processor = spm.SentencePieceProcessor(model_file=str(root / "target.spm"))
    engine = ctranslate2.Translator(str(model), device="cpu", inter_threads=1, intra_threads=2)

    def translate(text):
        tokens = source_processor.encode(text, out_type=str)
        result = engine.translate_batch([tokens], beam_size=3, max_decoding_length=160)
        return target_processor.decode(result[0].hypotheses[0])

    return translate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--pending", action="store_true")
    parser.add_argument("--snapshot", default=Path("public/data/snapshot.json"), type=Path)
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text())
    if args.pending:
        print(sum(pending(item) for item in snapshot["articles"]))
        return
    if not args.model:
        parser.error("--model is required for translation")
    brands = json.loads(Path("config/brand-radar-selected.json").read_text())["brands"]
    brands += json.loads(Path("config/partner-brands.json").read_text())
    glossary = {*PROPER_NAMES, *(term for brand in brands for term in [brand["name"], *brand["aliases"]])}
    with tempfile.TemporaryDirectory() as directory:
        translated = translate_snapshot(snapshot, backend(args.model, Path(directory)), glossary)
    if translated:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.snapshot.parent, delete=False) as file:
            json.dump(snapshot, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(file.name, args.snapshot)
    print(f"Translated {translated} new headlines locally.")


if __name__ == "__main__":
    main()
