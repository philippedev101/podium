# VM Integration Test Scenarios

Three tiers, ordered by reliability and infrastructure needs.

## Tier 1: Headless (CLI + D-Bus, no GNOME session needed)

These run in a plain terminal session. Most reliable, fastest to execute.

### T1.1 — CLI Scene Lifecycle

```
1. `podium-cli play create "test-play"` → exit 0, play exists
2. `podium-cli scene create "web-dev" --play "test-play" --image ubuntu:24.04` → exit 0
3. `podium-cli scene list --json` → JSON contains "web-dev" with state "stopped"
4. `podium-cli scene status "web-dev" --json` → JSON has name, image, state fields
5. `podium-cli scene clone "web-dev" "web-dev-copy"` → exit 0, two scenes exist
6. `podium-cli scene add-app "web-dev" --name firefox` → exit 0
7. `podium-cli scene set-env "web-dev" --key DISPLAY --value ":0"` → exit 0
8. `podium-cli scene status "web-dev" --json` → apps list includes firefox, env includes DISPLAY
9. `podium-cli scene delete "web-dev-copy" --yes` → exit 0, only web-dev remains
10. `podium-cli scene delete "web-dev" --yes` → exit 0
11. `podium-cli play delete "test-play" --yes` → exit 0
```

**Asserts**: exit codes, JSON field presence, counts.

### T1.2 — CLI Import/Export Roundtrip

```
1. Create scene "export-test" with 2 apps, env vars, volumes, init hooks
2. `podium-cli scene export "export-test" --output /tmp/export-test.yml`
3. `podium-cli scene delete "export-test" --yes`
4. `podium-cli scene import /tmp/export-test.yml`
5. `podium-cli scene status "export-test" --json` → all original apps, env, volumes, hooks present
6. Clean up
```

**Asserts**: YAML file created, reimported scene matches original config field-by-field.

### T1.3 — D-Bus Service Registration

```
1. Start dashboard in background: `python -m dashboard.main &`
2. Wait for D-Bus name `io.github.philippedev101.Podium` to appear
3. Call GetPlays → returns (possibly empty) array
4. Call GetActiveScene → returns ("", "")
5. Read property Version → returns non-empty string
6. Kill dashboard
```

**Asserts**: service claimed bus name, methods return valid types, property readable.

### T1.4 — D-Bus ↔ CLI Coherence

```
1. Start dashboard in background
2. Wait for D-Bus
3. Via CLI: create play "dbus-test", create scene "dbus-scene" in play
4. Via D-Bus: GetPlays → includes "dbus-test"
5. Via D-Bus: GetScenesForPlay("dbus-test") → includes "dbus-scene" with state stopped
6. Via D-Bus: GetSceneStatus("dbus-scene") → state is "stopped", image is "ubuntu:24.04"
7. Clean up via CLI
8. Kill dashboard
```

**Asserts**: D-Bus reflects CLI changes in real time (via event bus).

### T1.5 — Container Lifecycle (requires Podman)

```
1. Create scene "container-test" with image ubuntu:24.04
2. `podium-cli scene start "container-test"` → exit 0
3. Poll `scene status --json` until state="running" (timeout 60s)
4. `podman ps --filter name=container-test --format '{{.Names}}'` → name present
5. `podium-cli scene exec "container-test" -- echo hello` → stdout contains "hello"
6. `podium-cli scene stop "container-test"` → exit 0
7. Poll until state="stopped"
8. `podman ps --filter name=container-test` → empty (container stopped)
9. Clean up
```

**Asserts**: Podman container created/destroyed, exec works, state machine correct.

### T1.6 — Error Handling

```
1. `podium-cli scene status "nonexistent"` → exit 1, error message
2. `podium-cli scene start "nonexistent"` → exit 1
3. Create scene, try to create another with same name → error
4. `podium-cli scene exec "stopped-scene" -- date` → exit 1 (scene not running)
5. `podium-cli scene unset-env "some-scene" --key MISSING` → exit 1
```

**Asserts**: proper error codes, no crashes, useful error messages.

---

## Tier 2: Dashboard UI (needs GNOME session + xdotool)

These verify the GTK application renders correctly and responds to input.
Verification is primarily via **D-Bus state checks** and **screenshots** (not pixel matching).

### T2.1 — Dashboard Window Lifecycle

```
1. Launch dashboard: DISPLAY=:0 python -m dashboard.main &
2. xdotool: wait for window titled "Podium" (timeout 15s)
3. Screenshot: "dashboard_initial" → welcome page visible
4. xdotool: get window geometry → width >= 800, height >= 600
5. Close window: xdotool key alt+F4
6. Confirm process exited
```

**Asserts**: window appears, has reasonable size, closes cleanly.

### T2.2 — Create Scene via UI

```
1. Launch dashboard, wait for window
2. xdotool: search for "Create Scene" button by accessibility or window focus
3. xdotool: key ctrl+n (if shortcut exists) or click known button area
4. Wait for dialog window (title contains "New Scene" or second window appears)
5. Screenshot: "create_dialog_empty"
6. xdotool: type "ui-test-scene" into name field
7. xdotool: key Return (submit) or Tab to Save + Enter
8. Wait for dialog to close
9. Via D-Bus: GetScenesForPlay("") → includes "ui-test-scene"
10. Screenshot: "dashboard_with_scene"
11. Clean up
```

**Asserts**: dialog opened, scene created, visible in D-Bus.

### T2.3 — All Scenes Grid View

```
1. Launch dashboard
2. Via CLI: create 3 scenes in different plays
3. xdotool: click sidebar "All Scenes" row (first row in sidebar tree)
4. Screenshot: "all_scenes_grid" → should show 3 cards
5. Via D-Bus: verify 3 scenes exist
6. Clean up
```

**Asserts**: grid view rendered (screenshot for visual review), D-Bus confirms data.

### T2.4 — App Catalog Dialog

```
1. Launch dashboard
2. Via CLI: create a scene "catalog-test"
3. Open edit dialog for the scene (via UI or via creating a new one)
4. Find and click "Browse Catalog" button
5. Wait for catalog dialog (second window)
6. Screenshot: "catalog_open" → should show app list
7. xdotool: type "fire" in search
8. Wait 500ms for filter
9. Screenshot: "catalog_filtered" → should show fewer results
10. Close dialogs
11. Clean up
```

**Asserts**: catalog dialog appeared (screenshot), search filtered (screenshot).

### T2.5 — Scene Detail Panel

```
1. Launch dashboard
2. Via CLI: create scene "detail-test" with 2 apps and env vars
3. Via sidebar: click the scene
4. Screenshot: "detail_panel" → should show scene name, image, apps list, workspace mode
5. D-Bus: GetSceneStatus("detail-test") → matches what UI should show
6. Clean up
```

**Asserts**: detail panel rendered (screenshot), data matches D-Bus.

---

## Tier 3: GNOME Shell Extension (needs full GNOME Shell)

Most fragile tier. Extension must be installed and enabled.

### T3.1 — Extension Loads

```
1. gnome-extensions info podium@philippedev101 → State: ACTIVE (or ENABLED)
2. No errors in extension state
3. journalctl --user -u org.gnome.Shell -b | grep -i "podium" → no critical errors
4. Screenshot: "gnome_panel" → for manual visual check of indicator
```

**Asserts**: extension state is active, no error logs.

### T3.2 — Extension ↔ Dashboard Connection

```
1. Launch dashboard, wait for D-Bus
2. Wait 5s for extension to detect and connect
3. Check journalctl for "Podium: connected" or similar log
4. Via D-Bus: GetMonitorLayout → returns non-empty (extension pushed layout)
5. Screenshot: "extension_connected"
```

**Asserts**: extension connected, monitor layout pushed.

### T3.3 — Quick Switcher Hotkey

```
1. Ensure dashboard running and extension connected
2. xdotool: key super+p
3. Wait 2s
4. Screenshot: "quick_switcher" → for manual review
5. xdotool: key Escape
6. Wait 1s
7. Screenshot: "after_dismiss"
```

**Asserts**: primarily screenshot-based (manual review), no crash.

---

## Verification Strategy

| Method | Reliability | Speed | Used For |
|--------|------------|-------|----------|
| CLI exit codes + JSON output | Very high | Fast | Tier 1 core logic |
| D-Bus method calls | High | Fast | State coherence |
| `podman ps/inspect` | High | Fast | Container lifecycle |
| File system checks | High | Fast | Config persistence |
| xdotool window search | Medium | Medium | Window appeared/closed |
| xdotool geometry | Medium | Fast | Window rendered correctly |
| Screenshots (manual review) | Low (human) | Slow | Visual correctness |
| journalctl grep | Medium | Fast | Extension error detection |

## Priority for First Run

Run Tier 1 first — it validates all core logic without needing a desktop session.
If Tier 1 passes, the UI is very likely correct (since it's a thin wrapper).
Tier 2 and 3 add visual confidence but are slower and more fragile.
