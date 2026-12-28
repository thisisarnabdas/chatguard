// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "FastRules.h"
#include "Stage1LinearModel.h"
#include "Stage2OnnxModel.h"
#include "Types.h"

#include <QString>

#include <cstddef>
#include <cstdint>
#include <expected>
#include <span>

namespace moodboost::chatguard {

struct ModerationEngineOptions {
    /// Optional emergency blocklist. When `useDefaultBlocklist` is true and
    /// this path is empty, `<AppDataLocation>/chatguard_blocklist.txt` is used.
    QString blocklistPath;
    bool useDefaultBlocklist = true;
    Stage2Options stage2;
};

/// Layer 0 + Layer 1 (+ optional Stage 2) moderation pipeline.
/// Not thread-safe: use it from one dedicated worker thread (see ChatModerator).
class ModerationEngine {
public:
    [[nodiscard]] static std::expected<ModerationEngine, LoadError>
    loadFromFile(const QString& stage1FilePath,
                 ModerationEngineOptions options = {});

    [[nodiscard]] static std::expected<ModerationEngine, LoadError>
    loadFromBytes(std::span<const std::byte> stage1Bytes,
                  ModerationEngineOptions options = {});

    [[nodiscard]] ModerationResult moderate(const QString& rawText);

    [[nodiscard]] const Stage1Config& config() const noexcept { return m_stage1.config(); }
    [[nodiscard]] bool stage2Active() const noexcept { return m_stage2.isEnabled(); }
    [[nodiscard]] bool blocklistLoaded() const noexcept { return m_rules.hasBlocklistTerms(); }

    void reloadBlocklist(const QString& path) { (void)m_rules.loadBlocklist(path); }
    void releaseScratch() { m_stage1.releaseScratch(); }

private:
    ModerationEngine(Stage1LinearModel stage1, FastRules rules, Stage2OnnxModel stage2);

    Stage1LinearModel m_stage1;
    FastRules m_rules;
    Stage2OnnxModel m_stage2;
};

} // namespace moodboost::chatguard
