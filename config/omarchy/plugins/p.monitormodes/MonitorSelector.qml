import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland
import qs.Commons

Item {
  id: root
  property bool opened: false
  property string activeMode: ""
  property string selectedMode: ""
  property string status: ""
  property string action: ""
  property int pendingSteps: 0
  property color accent: "#CC6A18"
  property var modeOrder: ["main", "extended", "second"]
  readonly property var labels: ({main: "Main Only", extended: "Extended", second: "Second Only"})
  function open(payload) {
    if (root.opened) { root.step(1); return; }
    root.opened = true;
    root.pendingSteps = 0;
    root.selectedMode = "";
    root.request("status");
  }
  function summon(payload) { open(payload); }
  function toggle(payload) { open(payload); }
  function close() { root.opened = false; }
  function step(delta) {
    if (worker.running) { if (root.action === "status") root.pendingSteps += delta; return; }
    const i = root.modeOrder.indexOf(root.selectedMode);
    root.selectedMode = root.modeOrder[(Math.max(0,i) + delta + root.modeOrder.length) % root.modeOrder.length];
  }
  function request(action) {
    if (worker.running) return;
    root.action = action;
    root.status = action === "status" ? "Reading displays…" : "Applying display mode…";
    worker.command = ["python3", Qt.resolvedUrl("cycle.py").toString().replace("file://", ""), action];
    worker.running = true;
  }
  Process {
    id: worker
    stdout: StdioCollector {
      onStreamFinished: {
        try {
          const data = JSON.parse(text);
          if (data.error) { root.status = data.error; }
          else {
            root.activeMode = data.mode;
            root.modeOrder = data.order;
            root.accent = data.accent;
            const i = Math.max(0, root.modeOrder.indexOf(data.mode));
            const n = root.modeOrder.length;
            root.selectedMode = root.modeOrder[((i + root.pendingSteps) % n + n) % n];
            root.pendingSteps = 0;
            root.status = "P / arrows: select   ·   Enter: apply   ·   Esc: cancel";
            if (root.action !== "status") root.close();
          }
        } catch (e) { root.status = "Could not read display status"; }
      }
    }
  }
  PanelWindow {
    id: panel
    visible: root.opened
    implicitWidth: optionsRow.implicitWidth + 32
    implicitHeight: contentColumn.implicitHeight + 32
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "p-monitormodes"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    Item {
      anchors.fill: parent
      focus: true
      Keys.onPressed: function(event) {
        if (event.key === Qt.Key_P || event.key === Qt.Key_Right || event.key === Qt.Key_Down) {
          if (!event.isAutoRepeat) root.step(1);
        } else if (event.key === Qt.Key_Left || event.key === Qt.Key_Up) {
          root.step(-1);
        } else if (event.key === Qt.Key_Escape) {
          root.close();
        } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
          if (!worker.running && root.selectedMode) root.request(root.selectedMode);
        } else { return; }
        event.accepted = true;
      }
    }
    Rectangle {
      anchors.fill: parent
      radius: Style.cornerRadius
      color: Color.menu.background
      border.color: Color.menu.border
      border.width: 1
      Column {
        id: contentColumn
        anchors.centerIn: parent
        spacing: 12
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Display mode"; color: Color.menu.text; font.family: Style.font.menuFamily; font.pixelSize: 16; font.bold: true }
        Row {
          id: optionsRow
          anchors.horizontalCenter: parent.horizontalCenter
          spacing: 8
          Repeater {
            model: root.modeOrder
            Rectangle {
              required property string modelData
              width: 138; height: 76; radius: Style.cornerRadius
              color: root.selectedMode === modelData ? Qt.tint(Color.menu.background, Qt.rgba(root.accent.r, root.accent.g, root.accent.b, .18)) : "transparent"
              border.width: root.selectedMode === modelData ? 2 : 1
              border.color: root.selectedMode === modelData ? root.accent : Color.menu.border
              Column {
                anchors.centerIn: parent; spacing: 7
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: modelData === "main" ? "▣  ·" : modelData === "second" ? "·  ▣" : modelData === "mirror" ? "▣ = ▣" : "▣ + ▣"; color: root.selectedMode === modelData ? root.accent : Color.menu.text; font.pixelSize: 22 }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: root.labels[modelData]; color: Color.menu.text; font.family: Style.font.menuFamily; font.pixelSize: 14 }
              }
            }
          }
        }
        Text { text: root.status; width: optionsRow.implicitWidth; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; color: Color.menu.text; opacity: .65; font.family: Style.font.menuFamily; font.pixelSize: 12 }
      }
    }
  }
}
