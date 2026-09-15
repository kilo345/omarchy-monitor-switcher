# Omarchy monitor switcher

Snapshot of the working user-owned configuration for this machine (Hyprland 0.56.2, Omarchy 4.0.3).

## Controls

Super+Shift+Ctrl+P opens a compact centered selector showing the current mode. Repeated P presses or arrow keys move the orange highlight. Enter applies; Escape cancels.

- Main Only: laptop eDP-1.
- Extended: eDP-1 at 0x0, DP-1 to its right using scaled dimensions.
- Second Only: DP-1, with the laptop disabled.

Duplicate was removed after visible text instability on the external display. It is not an available mode.

## Files

`config/` mirrors the relevant paths under `~/.config/`. `hypr/monitor-mode-binding.lua` is an integration snippet for the existing bindings file, not a replacement. Enable `p.monitormodes` in the existing Omarchy shell plugin list.

The supplied settings describe this machine's connectors and touchscreen. Review them before use on another machine. Merge `monitors.lua` with existing settings rather than overwriting another setup. The controller generates `layout.lua` and `state.json`; those runtime files are intentionally not tracked.

After restoring these files, apply Main Only with:

```sh
python3 ~/.config/omarchy/plugins/p.monitormodes/cycle.py main
systemctl --user daemon-reload
systemctl --user enable --now monitor-mode-recovery.service
hyprctl reload
hyprctl configerrors
omarchy restart shell
```

The shell restart loads QML changes that may otherwise remain cached. No system-owned Omarchy files are modified.

## Recovery and crash workaround

The recovery service checks once per second. It consults physical DRM connector status and handles Hyprland's empty/FALLBACK monitor state. An unplugged external display restores Main Only and saves that safe state; reconnecting leaves the laptop on until the user selects another mode. A lock prevents recovery from interrupting an in-progress mode change.

Hyprland crashes were traced to the touchscreen path accessing a missing monitor. The controller disables this laptop's touchscreen before output transitions and leaves it disabled in Second Only. It restores touchscreen input when the laptop display is active, respecting Omarchy's explicit touchscreen-off toggle. This is a workaround, not a compositor patch or a guarantee against unrelated crashes.

`patches/dock-follow-active-display.patch` is the separate change to the existing `p.dock/Dock.qml`: bind the dock to an available screen when a previous output disappears. Apply only to that existing plugin; the dock itself is not bundled here.

## Verification performed

- Live mode transitions and reloads; no overlap/configuration errors in the retained modes.
- Selector open/select/apply/cancel behavior and compact layout visually checked.
- Repeated transitions kept the same compositor process and dock surface.
- Simulated failed transition preserved the saved layout and rolled back outputs.
- Recovery cases: missing external, both outputs disabled, empty monitor list, FALLBACK-only list, stale external entry.
- Real no-display state recovered automatically in 0.79 seconds before the independent rescue timer fired.
- User confirmed successful physical disconnect recovery after the FALLBACK fix.
