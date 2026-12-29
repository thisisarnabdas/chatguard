// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QObject>
#include <QString>
#include <QThread>
#include <QtQml/qqmlregistration.h>

#include <atomic>
#include <cstdint>

#if defined(moodboost_qml_module_EXPORTS)
#define CHATMODERATOR_API Q_DECL_EXPORT
#else
#define CHATMODERATOR_API Q_DECL_IMPORT
#endif

namespace moodboost::chatguard {

enum class ModerationAction : std::uint8_t {
    Allow = 0,
    Nudge = 1,
    Block = 2
};

class ModerationWorker;

/// QML-facing asynchronous moderation coordinator. All model loading and
/// inference run on one dedicated QThread; callers receive request ids and
/// ignore stale results after cancellation/lock.
class CHATMODERATOR_API ChatModerator : public QObject {
    Q_OBJECT
    QML_ELEMENT
    QML_UNCREATABLE("Provided by MainBridge")

    Q_PROPERTY(bool ready READ isReady NOTIFY readyChanged)
    Q_PROPERTY(bool busy READ isBusy NOTIFY busyChanged)

public:
    explicit ChatModerator(QObject* parent = nullptr);
    explicit ChatModerator(const QString& assetPath, QObject* parent = nullptr);
    ~ChatModerator() override;

    [[nodiscard]] bool isReady() const noexcept
    {
        return m_ready.load(std::memory_order_relaxed);
    }
    [[nodiscard]] bool isBusy() const noexcept { return m_pendingCount > 0; }

    quint64 moderate(const QString& text);
    void cancelPending();
    void releaseForLock();

signals:
    void readyChanged();
    void busyChanged();
    void moderationFinished(quint64 requestId,
                            int action,
                            float score,
                            int stageUsed,
                            const QString& reason,
                            qint64 elapsedMicros);
    void moderationFailed(quint64 requestId, const QString& errorCode);
    void moderationCancelled(quint64 requestId);

private:
    void onInitialized(bool ok);
    void onFinished(quint64 requestId,
                    int action,
                    float score,
                    int stageUsed,
                    const QString& reason,
                    qint64 elapsedMicros);
    void onFailed(quint64 requestId, const QString& errorCode);
    void onCancelled(quint64 requestId);
    void decrementPending();

    ModerationWorker* m_worker = nullptr;
    QThread m_thread;
    std::atomic<quint64> m_generation{1};
    QString m_assetPath;
    quint64 m_nextRequestId = 1;
    int m_pendingCount = 0;
    std::atomic<bool> m_ready{false};
};

} // namespace moodboost::chatguard
