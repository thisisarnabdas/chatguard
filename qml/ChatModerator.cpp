// SPDX-License-Identifier: GPL-3.0-or-later
#include "ChatModerator.h"

#include "core/ModerationEngine.h"
#include "core/Stage2OnnxModel.h"

#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QMetaObject>
#include <QStandardPaths>

#include <optional>
#include <utility>

namespace moodboost::chatguard {

class ModerationWorker : public QObject {
    Q_OBJECT

public:
    ModerationWorker(QString assetPath, std::atomic<quint64>* generation, QObject* parent = nullptr)
        : QObject(parent)
        , m_assetPath(std::move(assetPath))
        , m_generation(generation)
    {
    }

public slots:
    void initialize()
    {
        if (m_engine.has_value()) {
            emit initialized(true);
            return;
        }

        QFile file(m_assetPath);
        if (!file.open(QIODevice::ReadOnly)) {
            emit initialized(false);
            return;
        }
        const QByteArray bytes = file.readAll();
        if (bytes.isEmpty()) {
            emit initialized(false);
            return;
        }

        ModerationEngineOptions options;
        options.useDefaultBlocklist = true;
        options.stage2.enabled = Stage2OnnxModel::compiledWithStage2();
        if (options.stage2.enabled) {
            const QString base = QStandardPaths::writableLocation(QStandardPaths::AppDataLocation);
            options.stage2.modelPath = QDir(base).filePath(QStringLiteral("chatguard_stage2.onnx"));
            options.stage2.vocabPath =
                QDir(base).filePath(QStringLiteral("chatguard_stage2.vocab.txt"));
        }
        const auto* raw = reinterpret_cast<const std::byte*>(bytes.constData());
        auto loaded = ModerationEngine::loadFromBytes(
            std::span<const std::byte>(raw, static_cast<std::size_t>(bytes.size())), options);
        if (!loaded.has_value()) {
            emit initialized(false);
            return;
        }
        m_engine.emplace(std::move(*loaded));
        emit initialized(true);
    }

    void moderate(quint64 requestId, quint64 generation, const QString& text)
    {
        if (m_generation != nullptr && m_generation->load() != generation) {
            emit cancelled(requestId);
            return;
        }
        if (!m_engine.has_value()) {
            emit failed(requestId, QStringLiteral("model_unavailable"));
            return;
        }
        QElapsedTimer timer;
        timer.start();
        const ModerationResult result = m_engine->moderate(text);
        const qint64 elapsedMicros = timer.nsecsElapsed() / 1000;
        if (m_generation != nullptr && m_generation->load() != generation) {
            emit cancelled(requestId);
            return;
        }
        emit finished(requestId,
                      static_cast<int>(result.action),
                      result.score,
                      static_cast<int>(result.stageUsed),
                      result.reason,
                      elapsedMicros);
    }

    void releaseScratch()
    {
        if (m_engine.has_value()) {
            m_engine->releaseScratch();
        }
    }

signals:
    void initialized(bool ok);
    void finished(quint64 requestId,
                  int action,
                  float score,
                  int stageUsed,
                  const QString& reason,
                  qint64 elapsedMicros);
    void failed(quint64 requestId, const QString& errorCode);
    void cancelled(quint64 requestId);

private:
    QString m_assetPath;
    std::atomic<quint64>* m_generation = nullptr;
    std::optional<ModerationEngine> m_engine;
};

ChatModerator::ChatModerator(QObject* parent)
    : ChatModerator(QStringLiteral(":/moderation/chatguard_stage1.bin"), parent)
{
}

ChatModerator::ChatModerator(const QString& assetPath, QObject* parent)
    : QObject(parent)
    , m_assetPath(assetPath)
{
    m_worker = new ModerationWorker(assetPath, &m_generation);
    m_worker->moveToThread(&m_thread);
    connect(&m_thread, &QThread::finished, m_worker, &QObject::deleteLater);
    connect(m_worker, &ModerationWorker::initialized, this, &ChatModerator::onInitialized);
    connect(m_worker, &ModerationWorker::finished, this, &ChatModerator::onFinished);
    connect(m_worker, &ModerationWorker::failed, this, &ChatModerator::onFailed);
    connect(m_worker, &ModerationWorker::cancelled, this, &ChatModerator::onCancelled);
    m_thread.start();
    QMetaObject::invokeMethod(m_worker, &ModerationWorker::initialize, Qt::QueuedConnection);
}

ChatModerator::~ChatModerator()
{
    ++m_generation;
    if (m_worker != nullptr) {
        QMetaObject::invokeMethod(m_worker, &ModerationWorker::releaseScratch, Qt::QueuedConnection);
    }
    m_thread.quit();
    m_thread.wait();
    m_worker = nullptr;
}

quint64 ChatModerator::moderate(const QString& text)
{
    const quint64 requestId = m_nextRequestId++;
    const quint64 generation = m_generation.load();
    ++m_pendingCount;
    if (m_pendingCount == 1) {
        emit busyChanged();
    }
    QMetaObject::invokeMethod(
        m_worker,
        [worker = m_worker, requestId, generation, text]() {
            worker->moderate(requestId, generation, text);
        },
        Qt::QueuedConnection);
    return requestId;
}

void ChatModerator::cancelPending()
{
    ++m_generation;
}

void ChatModerator::releaseForLock()
{
    cancelPending();
    if (m_worker != nullptr) {
        QMetaObject::invokeMethod(m_worker, &ModerationWorker::releaseScratch, Qt::QueuedConnection);
    }
}

void ChatModerator::onInitialized(bool ok)
{
    if (m_ready.exchange(ok, std::memory_order_relaxed) == ok) {
        return;
    }
    emit readyChanged();
}

void ChatModerator::onFinished(quint64 requestId,
                               int action,
                               float score,
                               int stageUsed,
                               const QString& reason,
                               qint64 elapsedMicros)
{
    decrementPending();
    emit moderationFinished(requestId, action, score, stageUsed, reason, elapsedMicros);
}

void ChatModerator::onFailed(quint64 requestId, const QString& errorCode)
{
    decrementPending();
    emit moderationFailed(requestId, errorCode);
}

void ChatModerator::onCancelled(quint64 requestId)
{
    decrementPending();
    emit moderationCancelled(requestId);
}

void ChatModerator::decrementPending()
{
    if (m_pendingCount > 0) {
        --m_pendingCount;
    }
    if (m_pendingCount == 0) {
        emit busyChanged();
    }
}

} // namespace moodboost::chatguard

#include "ChatModerator.moc"
