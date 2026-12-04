/*
 * Presenter: the watch's buttons move the laptop's slides over BLE.
 *
 * Upper button or a tap on the right half: next slide. Lower button or a tap
 * on the left half: previous slide. Each press calls Next / Previous on
 * asteroid-btsyncd's MPRIS player, which notifies the media-command
 * characteristic to the connected laptop, where presenter-remote turns it
 * into Page_Down / Page_Up. The display stays on while the app is open.
 */
import QtQuick
import QtQuick.Window
import org.asteroid.controls
import org.asteroid.utils
import Nemo.DBus 2.0
import Nemo.KeepAlive

Window {
    visible: true
    visibility: Window.FullScreen

    Application {
        id: app
        anchors.fill: parent
        centerColor: "#1E2A3A"
        outerColor: "#05080D"

        property int sent: 0
        property string lastSent: ""
        property string errorText: ""

        DisplayBlanking { preventBlanking: true }

        DBusInterface {
            id: player
            service: "org.mpris.MediaPlayer2.asteroid-btsyncd"
            path: "/org/mpris/MediaPlayer2"
            iface: "org.mpris.MediaPlayer2.Player"
            bus: DBus.SessionBus
        }

        // org.asteroid.utils, as the quick panel's Bluetooth toggle. BlueZ's
        // own properties come back as an opaque QDBusArgument in Nemo.DBus here.
        BluetoothStatus { id: btStatus }

        function send(next) {
            var method = next ? "Next" : "Previous"
            player.call(method, undefined,
                function() {
                    app.sent += 1
                    app.lastSent = next ? "NEXT" : "BACK"
                    app.errorText = ""
                    flash.restart()
                },
                function(error, message) {
                    app.errorText = message || "btsyncd unreachable"
                    console.warn("presenter:", method, error, message)
                })
        }

        Item {
            anchors.fill: parent
            focus: true
            Keys.onPressed: (event) => {
                if (event.isAutoRepeat)
                    return
                if (event.key === Qt.Key_PowerOff) {
                    app.send(true)
                    event.accepted = true
                } else if (event.key === Qt.Key_Open) {
                    app.send(false)
                    event.accepted = true
                }
            }
        }

        Icon {
            id: arrow
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -Dims.h(10)
            width: Dims.w(35)
            height: width
            name: app.lastSent === "BACK" ? "ios-arrow-back" : "ios-arrow-forward"
            opacity: 0.25
            SequentialAnimation on opacity {
                id: flash
                running: false
                NumberAnimation { to: 1.0; duration: 60 }
                NumberAnimation { to: 0.25; duration: 400 }
            }
        }

        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: arrow.bottom
            text: app.sent + " sent"
            font.pixelSize: Dims.l(8)
        }

        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Dims.h(12)
            width: Dims.w(70)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            font.pixelSize: Dims.l(6)
            color: (app.errorText || !btStatus.powered || !btStatus.connected) ? "#FF8A80" : "white"
            text: !btStatus.powered ? "Bluetooth is off"
                : !btStatus.connected ? "No laptop connected"
                : app.errorText ? app.errorText
                : "top: next · bottom: back"
        }

        // Taps: right half next, left half back. After the visuals (qml.md
        // gotcha 13), and never gated on remote state.
        MouseArea {
            anchors.fill: parent
            onClicked: (mouse) => app.send(mouse.x >= width / 2)
        }
    }
}
