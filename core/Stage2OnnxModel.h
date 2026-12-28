// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "Types.h"

#include <QString>

#include <cstdint>
#include <expected>
#include <memory>
#include <optional>

namespace moodboost::chatguard {

struct Stage2Options {
    bool enabled = false;
    QString modelPath;
    QString vocabPath;
    int maxSequenceLength = 128;
};

/// Optional Stage 2 INT8 ONNX classifier. Built only when the CMake option
/// CHATGUARD_ENABLE_STAGE2 is ON (default OFF); the default build carries no
/// ONNX Runtime dependency and this class compiles to a tiny disabled stub.
class Stage2OnnxModel {
public:
    explicit Stage2OnnxModel(Stage2Options options = {});
    ~Stage2OnnxModel();

    Stage2OnnxModel(const Stage2OnnxModel&) = delete;
    Stage2OnnxModel& operator=(const Stage2OnnxModel&) = delete;
    Stage2OnnxModel(Stage2OnnxModel&&) noexcept;
    Stage2OnnxModel& operator=(Stage2OnnxModel&&) noexcept;

    [[nodiscard]] static constexpr bool compiledWithStage2() noexcept
    {
#if defined(CHATGUARD_ENABLE_STAGE2) && CHATGUARD_ENABLE_STAGE2
        return true;
#else
        return false;
#endif
    }

    [[nodiscard]] bool isEnabled() const noexcept;
    [[nodiscard]] bool isLoaded() const noexcept;

    /// Loads the ONNX session lazily. Stage 2 is optional, so failures simply
    /// leave the model unloaded and callers fall back to Stage 1.
    [[nodiscard]] std::expected<void, LoadError> load();

    /// Returns P(harmful) from Stage 2, or nullopt if disabled/unavailable.
    [[nodiscard]] std::optional<float> predictProbability(const QString& normalizedText);

    void unload();

private:
    struct Impl;
    std::unique_ptr<Impl> m_impl;
};

} // namespace moodboost::chatguard
