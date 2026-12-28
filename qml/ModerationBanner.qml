pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

/// Soft, non-alarming notice used for moderation outcomes and support nudges.
AppCard {
    id: root

    property string message: ""
    property int moderationAction: 0
    property real score: 0
    property int stageUsed: 0
    property string reason: ""
    readonly property bool hasMessage: root.message.length > 0

    signal dismissRequested()

    visible: root.hasMessage
    implicitHeight: noticeRow.implicitHeight + root.padding * 2
    Accessible.role: Accessible.AlertMessage
    Accessible.name: root.message

    RowLayout {
        id: noticeRow
        anchors.fill: parent
        anchors.margins: root.padding
        spacing: Theme.spaceM

        AppIcon {
            source: "qrc:/icons/help.svg"
            color: Theme.accent
            Layout.preferredWidth: 20
            Layout.preferredHeight: 20
            Layout.alignment: Qt.AlignTop
            Accessible.ignored: true
        }

        Text {
            objectName: "moderationBannerText"
            Layout.fillWidth: true
            text: root.message
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: Theme.bodySize
            wrapMode: Text.WordWrap
        }

        AppButton {
            objectName: "moderationBannerDismiss"
            text: qsTranslate("TorChatWidget", "Dismiss")
            quiet: true
            accessibleText: qsTranslate("TorChatWidget", "Dismiss moderation notice")
            onClicked: root.dismissRequested()
        }
    }
}
