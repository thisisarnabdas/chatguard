<div align="center">

# ChatGuard

### A small, offline text moderation engine for English, Bengali, and Banglish.

[![GPL-3.0-or-later](https://img.shields.io/badge/License-GPLv3-2EA043?style=for-the-badge&logo=gnu)](LICENSE)
[![Model](https://img.shields.io/badge/Model-1.28_MB_CGM1-0F766E?style=for-the-badge)](assets/chatguard_stage1.bin)
[![Features](https://img.shields.io/badge/Features-80%2C000-1F6FEB?style=for-the-badge)](#model-format)
[![Qt](https://img.shields.io/badge/Qt-6.12-41CD52?style=for-the-badge&logo=qt&logoColor=white)](#standalone-build)
[![Moodboost](https://img.shields.io/badge/Used_by-Moodboost-7D4698?style=for-the-badge)](https://github.com/thisisarnabdas/Moodboost)

ChatGuard scores short chat messages locally on the CPU. It runs inside [Moodboost](https://github.com/thisisarnabdas/Moodboost) for Anonymous Tor Chat, and it also builds as a standalone C++ library.

</div>

## What it does

ChatGuard answers one question: should this message be allowed, nudged, or blocked? It works on normalized text in English, Bengali script, and Romanized Bangla (Banglish).

The pipeline runs in this order:

1. **ContactInfoGuard** checks for links, phone numbers, and email addresses before any scoring. A match returns `Block` with `contact_link`, `contact_phone`, or `contact_email`, which callers can show as a notice without applying an abuse penalty.
2. **Normalizer** applies Unicode NFKC, strips hidden control characters and joiners, folds Bengali digits, replaces URLs/emails/phones with placeholders, and collapses whitespace.
3. **FastRules** handles an optional blocklist file plus URL and repeated-token floods.
4. **Stage1LinearModel** scores the message with a hashed TF-IDF + logistic regression model using word 1-2 grams and character 3-6 grams.
5. Anti-evasion views and a Banglish spelling-fold view are scored when the base score is in the gray zone or evasion markers are present.
6. **Stage2OnnxModel** is optional and disabled in the default build.

| Score | Action | Typical use |
| ---: | :--- | :--- |
| below 0.45 | `Allow` | Send or display the message |
| 0.45 to 0.84 | `Nudge` | Ask the sender to rephrase; hide or stop the message |
| 0.85 and above | `Block` | Stop the message; the host app may apply its own lock policy |

Contact-info blocks are separate from this table. In Moodboost they show a notice and never trigger the seven-day chat lock.

## Model format

`assets/chatguard_stage1.bin` is a single CGM1 file:

- **Size:** 1,280,056 bytes
- **Features:** 80,000
- **Format:** CGM1 v1 with FNV-1a 64-bit feature hashes and an FNV checksum
- **Model:** float32 IDF weights and logistic regression coefficients
- **SHA-256:** `1f0d0e75bcaa57f569d25a2edbf1ff90c2ac81149f3efae08771a8ec431d9177`
- **Thresholds:** nudge 0.45, block 0.85

The C++ loader validates magic, version, header size, feature count, feature ordering, finite weights, and checksum before accepting a model.

The runtime needs only Qt 6 Core for scoring. The QML adapter in `qml/` uses `ChatModerator` to run scoring on a worker thread.

## Inputs and limits

- **Languages:** English, Bengali script, and Banglish.
- **Text length:** intended for chat messages from a handful of words up to a few sentences.
- **Contact blockers:** links, phone numbers, and email addresses are handled before classification and never lock the user.
- **Evasion handling:** leetspeak, spaced letters, punctuation between letters, common Cyrillic/Greek homoglyphs, and Banglish spelling variants are normalized or scored as secondary views.
- **No runtime slur list:** the shipped model learns abuse patterns from examples. The optional blocklist file is separate from the model.
- **Not a truth or safety guarantee:** review scores and write tests for your own use case.

## Standalone build

Requirements: Qt 6.12.0 (`Core`, `Qml`, `Quick`, `Test`), CMake 3.21 or newer, a C++23 compiler, and Ninja.

```sh
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
QT_QPA_PLATFORM=offscreen ctest --test-dir build --output-on-failure
```

To enable the optional Stage 2 ONNX classifier, install ONNX Runtime and configure with:

```sh
cmake -S . -B build -G Ninja -DCHATGUARD_ENABLE_STAGE2=ON
```

## Use from C++

```cpp
#include "core/ModerationEngine.h"

moodboost::chatguard::ModerationEngineOptions options;
options.useDefaultBlocklist = false;

auto engine = moodboost::chatguard::ModerationEngine::loadFromFile(
    "assets/chatguard_stage1.bin", options);
if (engine) {
    const auto result = engine->moderate("hello, how are you?");
    // result.action: Allow / Nudge / Block
}
```

## Use in Moodboost

Moodboost adds this directory with `add_subdirectory(moderation)` and links `Moodboost::ChatGuard`. The QML adapter exposes `ChatModerator` with asynchronous `moderate(text)` requests, cancellation, and model readiness, and `ModerationBanner.qml` renders the current notice.

In the Tor room, `TorChatBridge` turns contact blocks into a notice with no lock, turns severe abuse into a seven-day device lock, and keeps per-sender mute and block lists in encrypted settings. The full app lives at https://github.com/thisisarnabdas/Moodboost.

## Training the model

Requirements are listed in `python/requirements.txt`. The layout expects this repository root to contain `assets/`, `tests/`, `resources/ai/chat_moderation.json`, and `python/`.

```sh
pip install -r python/requirements.txt
```

### 1. Prepare the external corpora

```sh
python python/prepare_external_datasets.py \
  --raw-dir ~/.cache/moodboost-chatguard \
  --output ~/.cache/moodboost-chatguard/external_corpus.jsonl
```

The script downloads three CC BY 4.0 datasets and filters them to abuse, harassment, and vulgarity categories. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for attribution.

### 2. Train and export the CGM1 model

The hard-label retrain path skips the optional teacher model (`--lambda-soft 0`) and uses the synthetic corpus plus transfer examples (hard negatives, evasions, code-switching) and the external corpus.

```sh
cp assets/chatguard_stage1.bin /tmp/chatguard_stage1.previous.bin

python python/distill_stage2_to_stage1.py \
  --lambda-soft 0 \
  --corpus resources/ai/chat_moderation.json \
  --external-corpus ~/.cache/moodboost-chatguard/external_corpus.jsonl \
  --extra-weight 4.2 \
  --out assets/chatguard_stage1.bin \
  --shipped /tmp/chatguard_stage1.previous.bin \
  --tests-dir tests \
  --workdir /tmp/chatguard_distill_work
```

### 3. Regenerate the golden vectors

```sh
python python/export_golden_tests.py
```

The Python feature extraction mirrors the C++ analyzer, including hashing, TF-IDF normalization, and the adaptive anti-evasion and Banglish-fold score path.

For a plain synthetic-only baseline without transfer examples, use `python python/train_stage1.py`.

## Tests

The Qt Test suite checks:

- Exact parity with Python normalization golden vectors
- Exact parity with Stage 1 golden scores within `0.0001`
- Loader rejection of malformed, truncated, and checksum-mismatched models
- Generic fast rules for empty messages, URL floods, and repeated-token floods
- Custom blocklist file loading and word-boundary behavior
- Contact-guard cases for links, phones, emails, and benign numbers or dates
- Evasion, adversarial, distress, and benign hard-negative cases
- Banglish fold and anti-evasion views

`tests/adversarial_cases.json` currently contains 80 cases, including 23 Bengali and Banglish slur regression cases. One historical false positive is marked `known_fail` so the test suite verifies it stays documented until it is fixed.

Run:

```sh
QT_QPA_PLATFORM=offscreen ctest --test-dir build --output-on-failure
```

## Layout

```text
assets/chatguard_stage1.bin    Shipped Stage 1 model
core/                          C++ engine, normalizer, guards, model loaders
python/                        Training, conversion, normalization reference
qml/ChatModerator.*            QML worker-thread adapter
qml/ModerationBanner.qml       Notice card used by Moodboost
resources/ai/                  Synthetic seed phrase corpus
tests/                         Qt Test suite and JSON fixtures
CMakeLists.txt                 Standalone and add_subdirectory build
```

## License and attribution

Copyright (C) 2026 Arnab Das.

ChatGuard is licensed under **GPL-3.0-or-later**. The model was trained with synthetic examples plus the CC BY 4.0 datasets listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The model and documentation include dataset attribution and modification notes as required by CC BY 4.0.

<div align="center">

Copyright &copy; 2026 **Arnab Das**. Licensed under GPL-3.0-or-later.

</div>
