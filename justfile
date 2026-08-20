moergo_rmk := "dependencies/moergo-rmk"
layout := "../../vendor/sunaku-keymap.json"

default:
  @just --list

# Run any moergo-control command from the firmware development shell.
control *args:
  cd {{ moergo_rmk }} && nix develop path:. --command cargo run --locked --quiet -p moergo-control -- {{ args }}

# Validate the editor export and its complete RMK translation without a keyboard.
validate:
  cd {{ moergo_rmk }} && nix develop path:. --command cargo run --locked --quiet -p moergo-control -- config validate {{ layout }}

# Compare the runtime layout with a connected keyboard.
diff *args:
  cd {{ moergo_rmk }} && nix develop path:. --command cargo run --locked --quiet -p moergo-control -- config diff {{ layout }} {{ args }}

# Apply only runtime differences and verify them by reading the keyboard back.
apply *args:
  cd {{ moergo_rmk }} && nix develop path:. --command cargo run --locked --quiet -p moergo-control -- config apply {{ layout }} {{ args }}

# Print the connected keyboard's managed runtime state as TOML.
show:
  cd {{ moergo_rmk }} && nix develop path:. --command cargo run --locked --quiet -p moergo-control -- config show

# Validate both the runtime layout and the stock compiled board configuration.
check: validate
  cd {{ moergo_rmk }} && nix develop path:. --command just check

# Build and package stock RMK firmware for both Glove80 halves.
firmware:
  cd {{ moergo_rmk }} && env -u CARGO_BUILD_BUILD_DIR -u CARGO_TARGET_DIR nix develop path:. --command just dist

# Report flash/RAM section sizes of the built halves.
size:
  nix shell nixpkgs#llvm --command llvm-size \
      {{ moergo_rmk }}/dist/*-lh.elf {{ moergo_rmk }}/dist/*-rh.elf
