// SPDX-License-Identifier: GPL-3.0-or-later
#include "Stage2OnnxModel.h"

#if defined(CHATGUARD_ENABLE_STAGE2) && CHATGUARD_ENABLE_STAGE2

#include <QFile>

#include <onnxruntime_cxx_api.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cctype>
#include <cstdint>
#include <limits>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace moodboost::chatguard {

namespace {

constexpr std::size_t kMaxVocab = 40000;
constexpr std::size_t kMaxInputTokens = 256;

bool isAsciiPunct(unsigned char ch) noexcept
{
    return (ch >= 33 && ch <= 47) || (ch >= 58 && ch <= 64) || (ch >= 91 && ch <= 96)
           || (ch >= 123 && ch <= 126);
}

void appendUtf8(char32_t cp, std::string& out)
{
    if (cp <= 0x7F) {
        out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FF) {
        out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
        out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else {
        out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
}

float sigmoid(float value) noexcept
{
    if (value >= 0.0F) {
        return 1.0F / (1.0F + std::exp(-value));
    }
    const float z = std::exp(value);
    return z / (1.0F + z);
}

} // namespace

struct Stage2OnnxModel::Impl {
    Stage2Options options;
    bool sessionLoaded = false;
    bool loadAttempted = false;
    Ort::Env env{ORT_LOGGING_LEVEL_WARNING, "chatguard-stage2"};
    Ort::SessionOptions sessionOptions;
    std::unique_ptr<Ort::Session> session;
    std::vector<std::string> inputNameStorage;
    std::vector<const char*> inputNames;
    std::vector<std::string> outputNameStorage;
    std::vector<const char*> outputNames;
    std::vector<std::string> vocabTokens;
    std::unordered_map<std::string, std::int64_t> vocab;
    std::int64_t clsId = 101;
    std::int64_t sepId = 102;
    std::int64_t padId = 0;
    std::int64_t unkId = 100;
    bool hasTokenTypeIds = true;
};

Stage2OnnxModel::Stage2OnnxModel(Stage2Options options)
    : m_impl(std::make_unique<Impl>())
{
    m_impl->options = std::move(options);
    m_impl->sessionOptions.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
}

Stage2OnnxModel::~Stage2OnnxModel() = default;
Stage2OnnxModel::Stage2OnnxModel(Stage2OnnxModel&&) noexcept = default;
Stage2OnnxModel& Stage2OnnxModel::operator=(Stage2OnnxModel&&) noexcept = default;

bool Stage2OnnxModel::isEnabled() const noexcept
{
    return m_impl && m_impl->options.enabled;
}

bool Stage2OnnxModel::isLoaded() const noexcept
{
    return m_impl && m_impl->sessionLoaded;
}

std::expected<void, LoadError> Stage2OnnxModel::load()
{
    if (!isEnabled()) {
        return std::unexpected(LoadError::FileOpenFailed);
    }
    if (m_impl->sessionLoaded) {
        return {};
    }
    if (m_impl->loadAttempted) {
        return std::unexpected(LoadError::FileOpenFailed);
    }
    m_impl->loadAttempted = true;

    if (m_impl->options.modelPath.isEmpty() || m_impl->options.maxSequenceLength < 8
        || m_impl->options.maxSequenceLength > static_cast<int>(kMaxInputTokens)) {
        return std::unexpected(LoadError::FileOpenFailed);
    }

    const QString vocabPath = m_impl->options.vocabPath.isEmpty()
                                  ? (m_impl->options.modelPath + QStringLiteral(".vocab.txt"))
                                  : m_impl->options.vocabPath;
    QFile vocabFile(vocabPath);
    if (!vocabFile.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return std::unexpected(LoadError::FileOpenFailed);
    }
    std::int64_t id = 0;
    while (!vocabFile.atEnd() && m_impl->vocabTokens.size() < kMaxVocab) {
        QByteArray line = vocabFile.readLine();
        while (line.endsWith('\n') || line.endsWith('\r')) {
            line.chop(1);
        }
        const std::string token = line.toStdString();
        m_impl->vocabTokens.push_back(token);
        m_impl->vocab.emplace(token, id);
        ++id;
    }
    if (m_impl->vocab.empty()) {
        return std::unexpected(LoadError::TruncatedFile);
    }
    auto lookup = [&](const char* token, std::int64_t fallback) {
        const auto it = m_impl->vocab.find(token);
        return it == m_impl->vocab.end() ? fallback : it->second;
    };
    m_impl->clsId = lookup("[CLS]", 101);
    m_impl->sepId = lookup("[SEP]", 102);
    m_impl->padId = lookup("[PAD]", 0);
    m_impl->unkId = lookup("[UNK]", 100);

    try {
        m_impl->session = std::make_unique<Ort::Session>(
            m_impl->env, m_impl->options.modelPath.toUtf8().constData(), m_impl->sessionOptions);
        Ort::AllocatorWithDefaultOptions allocator;
        const std::size_t inputCount = m_impl->session->GetInputCount();
        for (std::size_t i = 0; i < inputCount; ++i) {
            Ort::AllocatedStringPtr name = m_impl->session->GetInputNameAllocated(i, allocator);
            m_impl->inputNameStorage.emplace_back(name.get());
        }
        for (const std::string& name : m_impl->inputNameStorage) {
            m_impl->inputNames.push_back(name.c_str());
        }
        m_impl->hasTokenTypeIds = std::ranges::any_of(
            m_impl->inputNameStorage, [](const std::string& name) { return name == "token_type_ids"; });

        const std::size_t outputCount = m_impl->session->GetOutputCount();
        for (std::size_t i = 0; i < outputCount; ++i) {
            Ort::AllocatedStringPtr name = m_impl->session->GetOutputNameAllocated(i, allocator);
            m_impl->outputNameStorage.emplace_back(name.get());
        }
        for (const std::string& name : m_impl->outputNameStorage) {
            m_impl->outputNames.push_back(name.c_str());
        }
    } catch (const Ort::Exception&) {
        m_impl->session.reset();
        return std::unexpected(LoadError::FileOpenFailed);
    }

    m_impl->sessionLoaded = !m_impl->inputNames.empty() && !m_impl->outputNames.empty();
    return m_impl->sessionLoaded ? std::expected<void, LoadError>{}
                                 : std::unexpected(LoadError::TruncatedFile);
}

void Stage2OnnxModel::unload()
{
    if (!m_impl) {
        return;
    }
    m_impl->session.reset();
    m_impl->sessionLoaded = false;
    m_impl->loadAttempted = false;
    m_impl->inputNames.clear();
    m_impl->inputNameStorage.clear();
    m_impl->outputNames.clear();
    m_impl->outputNameStorage.clear();
    m_impl->vocab.clear();
    m_impl->vocabTokens.clear();
}

std::optional<float> Stage2OnnxModel::predictProbability(const QString& normalizedText)
{
    if (!isLoaded()) {
        return std::nullopt;
    }

    try {
        std::vector<std::string> pieces;
        pieces.emplace_back("[CLS]");
        QString current;
        auto flush = [&]() {
            if (current.isEmpty()) {
                return;
            }
            const QByteArray utf8 = current.toUtf8();
            // Basic Unicode-aware WordPiece: lowercase Latin, then longest match.
            std::vector<std::string> chars;
            for (const QChar ch : QString::fromUtf8(utf8).toLower()) {
                chars.emplace_back(QString(ch).toUtf8().constData());
            }
            std::size_t start = 0;
            while (start < chars.size()) {
                std::size_t end = chars.size();
                std::string found;
                while (start < end) {
                    std::string candidate;
                    if (start > 0) {
                        candidate = "##";
                    }
                    for (std::size_t k = start; k < end; ++k) {
                        candidate += chars[k];
                    }
                    if (m_impl->vocab.contains(candidate)) {
                        found = candidate;
                        break;
                    }
                    --end;
                }
                if (found.empty()) {
                    pieces.emplace_back("[UNK]");
                    ++start;
                } else {
                    pieces.push_back(found);
                    start = end;
                }
            }
            current.clear();
        };
        for (const QChar ch : normalizedText) {
            const bool space = ch.isSpace();
            const bool punct = ch.isLetterOrNumber() ? false : true;
            if (space) {
                flush();
            } else if (punct) {
                flush();
                pieces.emplace_back(QString(ch).toUtf8().constData());
            } else {
                current.append(ch);
            }
        }
        flush();
        pieces.emplace_back("[SEP]");

        const std::size_t limit = std::min<std::size_t>(
            pieces.size(), static_cast<std::size_t>(m_impl->options.maxSequenceLength) - 2);
        std::vector<std::int64_t> ids;
        ids.reserve(static_cast<std::size_t>(m_impl->options.maxSequenceLength));
        ids.push_back(m_impl->clsId);
        for (std::size_t i = 1; i < std::min(pieces.size(), limit + 1); ++i) {
            if (i >= pieces.size() - 1) {
                break;
            }
            const auto it = m_impl->vocab.find(pieces[i]);
            ids.push_back(it == m_impl->vocab.end() ? m_impl->unkId : it->second);
        }
        ids.push_back(m_impl->sepId);
        const std::size_t seq = ids.size();
        std::vector<std::int64_t> mask(seq, 1);
        std::vector<std::int64_t> types(seq, 0);

        const auto int64Info = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);
        const std::array<std::int64_t, 2> shape{1, static_cast<std::int64_t>(seq)};
        std::vector<Ort::Value> inputs;
        inputs.reserve(m_impl->inputNameStorage.size());
        for (const std::string& name : m_impl->inputNameStorage) {
            if (name == "input_ids") {
                inputs.push_back(Ort::Value::CreateTensor<std::int64_t>(
                    int64Info, ids.data(), ids.size(), shape.data(), shape.size()));
            } else if (name == "attention_mask") {
                inputs.push_back(Ort::Value::CreateTensor<std::int64_t>(
                    int64Info, mask.data(), mask.size(), shape.data(), shape.size()));
            } else if (name == "token_type_ids") {
                inputs.push_back(Ort::Value::CreateTensor<std::int64_t>(
                    int64Info, types.data(), types.size(), shape.data(), shape.size()));
            } else {
                return std::nullopt;
            }
        }

        std::vector<Ort::Value> outputs = m_impl->session->Run(
            Ort::RunOptions{nullptr},
            m_impl->inputNames.data(),
            inputs.data(),
            inputs.size(),
            m_impl->outputNames.data(),
            m_impl->outputNames.size());
        if (outputs.empty() || !outputs.front().IsTensor()) {
            return std::nullopt;
        }
        const auto info = outputs.front().GetTensorTypeAndShapeInfo();
        const std::size_t elementCount = info.GetElementCount();
        const float* logits = outputs.front().GetTensorData<float>();
        if (logits == nullptr || elementCount < 2) {
            return std::nullopt;
        }
        // Convention: class 0 = benign, class 1 = harmful.
        return sigmoid(logits[1] - logits[0]);
    } catch (const Ort::Exception&) {
        return std::nullopt;
    }
}

} // namespace moodboost::chatguard

#else // !CHATGUARD_ENABLE_STAGE2

namespace moodboost::chatguard {

struct Stage2OnnxModel::Impl {
    Stage2Options options;
};

Stage2OnnxModel::Stage2OnnxModel(Stage2Options options)
{
    Q_UNUSED(options);
}

Stage2OnnxModel::~Stage2OnnxModel() = default;
Stage2OnnxModel::Stage2OnnxModel(Stage2OnnxModel&&) noexcept = default;
Stage2OnnxModel& Stage2OnnxModel::operator=(Stage2OnnxModel&&) noexcept = default;
bool Stage2OnnxModel::isEnabled() const noexcept { return false; }
bool Stage2OnnxModel::isLoaded() const noexcept { return false; }

std::expected<void, LoadError> Stage2OnnxModel::load()
{
    return std::unexpected(LoadError::FileOpenFailed);
}

std::optional<float> Stage2OnnxModel::predictProbability(const QString& normalizedText)
{
    Q_UNUSED(normalizedText);
    return std::nullopt;
}

void Stage2OnnxModel::unload() {}

} // namespace moodboost::chatguard

#endif
