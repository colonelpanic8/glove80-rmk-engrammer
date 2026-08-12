moergo_rmk := "dependencies/moergo-rmk"

default:
  @just --list

# Regenerate keyboard.toml from the vendored sunaku keymap.
generate:
  python3 scripts/generate.py

# Build both firmware halves against this repository's keyboard.toml.
firmware:
  config_dirty=false; \
      if test -n "$(git status --porcelain --untracked-files=normal)"; then \
          config_dirty=true; \
      fi; \
      config_path="$(pwd)/keyboard.toml"; \
      KEYBOARD_TOML_PATH="$config_path" \
      MOERGO_CONFIG_GIT_COMMIT="$(git rev-parse HEAD)" \
      MOERGO_CONFIG_GIT_DIRTY="$config_dirty" \
          bash -c 'cd {{ moergo_rmk }} && nix develop path:. --command just dist'

# Build without packaging, for a quick config check.
check:
  KEYBOARD_TOML_PATH="$(pwd)/keyboard.toml" \
      bash -c 'cd {{ moergo_rmk }}/crates/glove80-rmk && \
          nix develop path:../.. --command cargo build --release --bin glove80_lh'

# Report flash/RAM section sizes of the built halves.
size:
  nix shell nixpkgs#llvm --command llvm-size \
      {{ moergo_rmk }}/dist/*-lh.elf {{ moergo_rmk }}/dist/*-rh.elf
