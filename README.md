# glove80-rmk-engrammer

[Glorious Engrammer v52a — No-Code Edition][engrammer] for the
[MoErgo Glove80][glove80], running on [RMK][rmk] firmware.

RMK can now import a MoErgo Layout Editor JSON backup directly into the
keyboard's persistent runtime state. This repository therefore carries the
editor export itself instead of translating hundreds of bindings into a
generated firmware configuration.

[engrammer]: https://github.com/sunaku/glove80-keymaps
[glove80]: https://www.moergo.com/
[rmk]: https://github.com/HaoboGu/rmk

## Layout

```text
vendor/sunaku-keymap.json  # Glorious Engrammer v52a No-Code editor export
dependencies/moergo-rmk   # stock firmware and the moergo-control importer
```

There is intentionally no repository-local `keyboard.toml` or keymap
generator. Hardware, topology, and runtime table capacities come from the
pinned stock MoErgo RMK firmware. The keymap and its behavior tables are
applied afterward through Rynk, so ordinary layout updates do not require a
firmware rebuild or flash.

## Usage

```bash
git submodule update --init --recursive

just validate       # validate the JSON and its RMK translation offline
just diff           # compare it with a connected keyboard
just apply          # write only differences and verify by read-back
just show           # print the keyboard's current runtime state as TOML

just check          # validate the layout and stock board configuration
just firmware       # optionally build stock UF2s for both halves
just size           # inspect the built firmware's flash/RAM sections
```

`just apply` is the normal installation and update path. It changes persistent
runtime state, not firmware. Flash the firmware bundle only when installing a
compatible RMK build for the first time or when the firmware itself changes;
after flashing, run `just apply` because a firmware update does not reliably
replace stored runtime state.

`moergo-control` selects USB with BLE fallback. For explicit device selection
or lower-level commands, use the generic wrapper, for example:

```bash
just -- control --usb config diff ../../vendor/sunaku-keymap.json
just -- control --usb config apply ../../vendor/sunaku-keymap.json
```

## What RMK imports

The source export has 21 editor layers. Eight per-finger layers exist only to
implement bilateral home-row mods in ZMK; RMK recovers their intent as native
unilateral morse behaviors and drops that scaffolding. The resulting runtime
configuration has 13 layers, 17 morses, 21 position-scoped combos, two forks,
and six macros.

The importer has regression coverage for this exact export. In particular it
preserves every combo, the mod+Tab switchers, smart parentheses, sticky-key
hold-taps, and the display-brightness keys. Validation reports no dropped
bindings.

There are two known model differences:

- The MouseSlow, MouseFast, and MouseWarp input-processor scales are
  compile-time settings and are not imported. Directional mouse actions still
  work, but the three layers do not rescale them.
- Two thumb-scroll bindings request a fixed step of 33; RMK preserves their
  direction but uses its configured mouse step.

The No-Code Edition itself is intentionally smaller than sunaku's full
code-generated v52 layout: it has one alpha base and does not include the
code-generated World/Emoji machinery. Keeping the editor export as the source
of truth is what makes this repository work without a custom translation
pipeline.

## License

ISC, matching the original. See `LICENSE`.

The keymap is derived from [sunaku/glove80-keymaps][engrammer], Copyright 2023
Suraj N. Kurapati. The carried No-Code export credits `moosy` as its creator.
If you find the keymap useful, sunaku asks that you
[spare a life](https://sunaku.github.io/vegan-for-life.html) as thanks.
