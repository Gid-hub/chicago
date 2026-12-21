# Semantic Versioning (SemVer) & LAN Compatibility Rule

All releases and changes to `src/chicago_1925.py` must maintain `GAME_VERSION = "vMAJOR.MINOR.PATCH"` using Semantic Versioning:

1. **MAJOR (`X.0.0`) — Breaking changes:**
   - Bump **MAJOR** whenever a change breaks LAN protocol compatibility or gameplay parity between peers (e.g., removing/renaming required UDP packet fields, changing level map dimensions/layouts in a way that desynchronizes clients, or changing core collision/rules so older clients cannot play fairly with newer hosts).
   - Different `MAJOR` versions **must not** be allowed to play together over LAN (shown as disabled/incompatible in the lobby and rejected on `JOIN` with `VERSION_MISMATCH`).

2. **MINOR (`x.Y.0`) — Backwards-compatible features:**
   - Bump **MINOR** when adding new features that remain compatible within the same `MAJOR` version (e.g., optional `STATE` packet fields read with `.get()` defaults, new UI/menu options, or new operator settings).
   - Sessions with the same `MAJOR` version (e.g. `v2.1.0` and `v2.0.0`) are compatible over LAN.

3. **PATCH (`x.y.Z`) — Backwards-compatible fixes:**
   - Bump **PATCH** for bugfixes, visual polish, balance tweaks, or documentation updates that do not alter the LAN protocol.
