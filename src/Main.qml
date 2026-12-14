import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtMultimedia

ApplicationWindow {
    id: win
    width: 1000
    height: 680
    minimumWidth: 640
    minimumHeight: 460
    visible: true
    title: "OmRadio"
    color: theme.background
    font.family: nerdFont.name !== "" ? nerdFont.name : "monospace"

    FontLoader {
        id: nerdFont
        source: "file:///usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf"
    }

    Material.theme: theme.light ? Material.Light : Material.Dark
    Material.accent: theme.accent
    Material.background: theme.background
    Material.foreground: theme.foreground

    readonly property bool rightToLeft: Qt.application.layoutDirection === Qt.RightToLeft
    property string selectedFolder: "Medellín"
    readonly property string favoritesFolder: "__favorites__"
    property bool playWhenReady: false
    property var player: playerLoader.item
    readonly property var folders: {
        var result = []
        for (let i = 0; i < backend.stations.length; i++) {
            const city = backend.stations[i].folder
            if (result.indexOf(city) < 0)
                result.push(city)
        }
        return result
    }

    Shortcut { sequence: "?"; onActivated: help.opened ? help.close() : help.open() }
    Shortcut { sequence: "Q"; onActivated: Qt.quit() }
    Shortcut { sequence: "Space"; onActivated: player && player.playbackState === MediaPlayer.PlayingState ? player.pause() : win.playStation() }
    Shortcut { sequence: "Down"; onActivated: stationList.incrementCurrentIndex() }
    Shortcut { sequence: "Up"; onActivated: stationList.decrementCurrentIndex() }
    Shortcut { sequence: "Return"; onActivated: if (stationList.currentIndex >= 0 && stationList.model.length > 0) { backend.selectStation(stationList.model[stationList.currentIndex].originalIndex); win.playStation() } }
    Shortcut { sequence: "N"; onActivated: addDialog.open() }

    function playStation() {
        playWhenReady = true
        playerLoader.active = true
        if (player)
            player.play()
    }

    Loader {
        id: playerLoader
        active: false
        sourceComponent: Component {
            MediaPlayer {
                source: backend.streamUrl
                audioOutput: AudioOutput { volume: volumeSlider.value }
                Component.onCompleted: if (win.playWhenReady) play()
            }
        }
    }

    // Right-to-left languages mirror the window; the Translator sets the
    // application's layout direction.
    Item {
        anchors.fill: parent
        LayoutMirroring.enabled: win.rightToLeft
        LayoutMirroring.childrenInherit: true

        RowLayout {
            anchors.fill: parent
            spacing: 0

            Rectangle {
                Layout.preferredWidth: 330
                Layout.fillHeight: true
                color: theme.colors.lighter_background || theme.background

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 12
                    RowLayout {
                        Layout.fillWidth: true
                        Label { text: qsTr("Stations"); font.pixelSize: 24; font.bold: true }
                        Item { Layout.fillWidth: true }
                        BusyIndicator { running: backend.loading; visible: running; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
                    }
                    TextField {
                        id: search
                        Layout.fillWidth: true
                        placeholderText: qsTr("Search stations")
                        selectByMouse: true
                    }
                    Button {
                        Layout.fillWidth: true
                        text: qsTr("Favorites")
                        highlighted: win.selectedFolder === win.favoritesFolder
                        Material.roundedScale: theme.radius
                        onClicked: win.selectedFolder = win.favoritesFolder
                    }
                    Label { text: qsTr("Folders"); color: theme.accent; font.bold: true }
                    ComboBox {
                        id: folderPicker
                        Layout.fillWidth: true
                        model: win.folders
                        currentIndex: Math.max(0, win.folders.indexOf(win.selectedFolder))
                        onActivated: win.selectedFolder = currentText
                        Material.roundedScale: theme.radius
                    }
                    ListView {
                        id: stationList
                        objectName: "stationList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 4
                        currentIndex: search.text === "" ? backend.selectedIndex : 0
                        model: backend.stations.map(function(station, index) {
                            return { name: station.name, tag: station.tag, city: station.city, folder: station.folder, favorite: station.favorite, originalIndex: index }
                        }).filter(function(station) {
                            var needle = search.text.trim().toLowerCase()
                            var inFolder = win.selectedFolder === win.favoritesFolder ? station.favorite : station.folder === win.selectedFolder
                            return inFolder && (needle === "" || station.name.toLowerCase().indexOf(needle) >= 0 || station.tag.toLowerCase().indexOf(needle) >= 0)
                        }).sort(function(left, right) {
                            var needle = search.text.trim().toLowerCase()
                            function rank(station) {
                                if (needle === "") return 0
                                var name = station.name.toLowerCase()
                                if (name === needle) return 0
                                if (name.indexOf(needle) === 0) return 1
                                if (name.indexOf(needle) >= 0) return 2
                                return 3
                            }
                            var difference = rank(left) - rank(right)
                            return difference !== 0 ? difference : left.name.localeCompare(right.name)
                        })
                        delegate: Rectangle {
                            required property int index
                            required property var modelData
                            width: stationList.width
                            height: 62
                            radius: Math.min(4, theme.radius)
                            color: modelData.originalIndex === backend.selectedIndex ? theme.colors.selection : "transparent"
                            Column {
                                anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 8
                                anchors.topMargin: 9; spacing: 3
                                Label { text: modelData.name; font.bold: true; elide: Text.ElideRight; width: parent.width }
                                Label { text: modelData.tag; color: theme.colors.muted || theme.foreground; font.pixelSize: 12; elide: Text.ElideRight; width: parent.width }
                            }
                            MouseArea { anchors.fill: parent; onClicked: { stationList.currentIndex = index; backend.selectStation(modelData.originalIndex); win.playStation() } }
                            ToolButton {
                                z: 2
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.favorite ? "★" : "☆"
                                font.pixelSize: 20
                                padding: 4
                                focusPolicy: Qt.NoFocus
                                onClicked: backend.toggleFavorite(modelData.originalIndex)
                            }
                        }
                    }
                    Button {
                        Layout.fillWidth: true
                        text: qsTr("Add stream")
                        Material.roundedScale: theme.radius
                        onClicked: addDialog.open()
                    }
                }
            }

            Item {
                Layout.fillWidth: true; Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 44; spacing: 18
                    Item { Layout.fillHeight: true }
                    Label { Layout.alignment: Qt.AlignHCenter; text: "◉"; color: theme.accent; font.pixelSize: 72 }
                    Label { Layout.fillWidth: true; text: backend.stationName; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 34; font.bold: true; elide: Text.ElideRight }
                    Label { Layout.fillWidth: true; text: !player ? qsTr("Ready to play") : (player.error !== MediaPlayer.NoError ? qsTr("Could not connect to this stream") : (player.playbackState === MediaPlayer.PlayingState ? qsTr("Now playing") : qsTr("Ready to play"))); horizontalAlignment: Text.AlignHCenter; color: theme.colors.muted || theme.foreground }
                    Button {
                        id: playButton
                        Layout.alignment: Qt.AlignHCenter
                        highlighted: true
                        text: player && player.playbackState === MediaPlayer.PlayingState ? qsTr("Pause") : qsTr("Play")
                        Material.roundedScale: theme.radius
                        onClicked: player && player.playbackState === MediaPlayer.PlayingState ? player.pause() : win.playStation()
                        contentItem: Label { text: playButton.text; font: playButton.font; color: theme.accentForeground; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        Label { text: qsTr("Volume") }
                        Slider { id: volumeSlider; implicitWidth: 180; from: 0; to: 1; value: 0.75 }
                    }
                    Item { Layout.fillHeight: true }
                }
            }
        }
    }

    Popup {
        id: help
        objectName: "help"
        anchors.centerIn: Overlay.overlay
        modal: true
        focus: true
        padding: 24
        background: Rectangle {
            color: theme.background
            border.color: theme.colors.selection
            radius: theme.radius
        }

        ColumnLayout {
            spacing: 8
            // A popup is not an Item and doesn't inherit the window's
            // mirroring, so its content opts in.
            LayoutMirroring.enabled: win.rightToLeft
            LayoutMirroring.childrenInherit: true

            Repeater {
                model: [
                    { keys: "Space", action: qsTr("Play or pause") },
                    { keys: "↑ ↓", action: qsTr("Choose a station") },
                    { keys: "Enter", action: qsTr("Play selected station") },
                    { keys: "N", action: qsTr("Add a stream") },
                    { keys: "?", action: qsTr("Show or hide the shortcuts") },
                    { keys: "Q", action: qsTr("Quit") }
                ]
                delegate: RowLayout {
                    required property var modelData
                    spacing: 24

                    Label {
                        Layout.preferredWidth: 64
                        text: modelData.keys
                        color: theme.accent
                        font.bold: true
                    }
                    Label { text: modelData.action }
                }
            }
        }
    }

    Dialog {
        id: addDialog
        title: qsTr("Add stream")
        anchors.centerIn: Overlay.overlay
        modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel
        Material.roundedScale: theme.radius
        background: Rectangle { color: theme.background; border.color: theme.colors.selection; radius: theme.radius }
        onOpened: { streamName.text = ""; streamUrl.text = ""; streamName.forceActiveFocus() }
        onAccepted: { backend.addStation(streamName.text, Qt.resolvedUrl(streamUrl.text)); stationList.currentIndex = backend.stations.length - 1 }
        ColumnLayout {
            implicitWidth: 360
            TextField { id: streamName; Layout.fillWidth: true; placeholderText: qsTr("Station name") }
            TextField { id: streamUrl; Layout.fillWidth: true; placeholderText: qsTr("Stream URL (https://…)"); onAccepted: addDialog.accept() }
        }
    }
}
