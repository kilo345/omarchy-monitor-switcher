import QtQuick
import Quickshell.Io

Item {
  id: root

  property var bar
  property string moduleName
  property var settings

  property bool hovered: false
  property string rateText: "--"

  implicitWidth: Math.max(30, label.implicitWidth + 12)
  implicitHeight: bar ? bar.barSize : 26

  readonly property string script: Qt.resolvedUrl("refreshrate.py").toString().replace("file://", "")

  function refresh() {
    if (reader.running) return
    reader.command = ["python3", root.script]
    reader.running = true
  }

  function toggle() {
    if (reader.running) return
    reader.command = ["python3", root.script, "toggle"]
    reader.running = true
  }

  Process {
    id: reader
    stdout: StdioCollector {
      onStreamFinished: {
        try {
          var data = JSON.parse(text)
          if (data && data.rate) root.rateText = data.rate
        } catch (e) {}
      }
    }
  }

  Rectangle {
    anchors.fill: parent
    radius: 6
    color: root.hovered ? Qt.rgba(1, 1, 1, 0.12) : "transparent"
  }

  Text {
    id: label
    anchors.centerIn: parent
    text: root.rateText + "Hz"
    color: root.hovered ? bar.foreground : Qt.rgba(1, 1, 1, 0.85)
    font.family: bar ? bar.fontFamily : "monospace"
    font.pixelSize: 12
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
  }

  MouseArea {
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    onEntered: {
      root.hovered = true
      if (bar) bar.showTooltip(root, "Refresh rate: click to toggle 180 / 60 Hz")
    }
    onExited: {
      root.hovered = false
      if (bar) bar.hideTooltip(root)
    }
    onClicked: root.toggle()
  }

  Component.onCompleted: root.refresh()
}