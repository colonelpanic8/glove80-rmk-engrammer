{
  description = "sunaku's Glorious Engrammer keymap for the Glove80, on RMK firmware";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs = {nixpkgs, ...}: let
    systems = ["x86_64-linux" "aarch64-linux"];
    forAllSystems = function:
      nixpkgs.lib.genAttrs systems (system: function (import nixpkgs {inherit system;}));
  in {
    # Enough to regenerate keyboard.toml and read the built firmware's size.
    # Cross-compiling the firmware itself needs the toolchain pinned by the
    # glove80-rmk submodule, so `just firmware` shells into that flake rather
    # than duplicating the pin here.
    devShells = forAllSystems (pkgs: {
      default = pkgs.mkShell {
        packages = [pkgs.python3 pkgs.just pkgs.llvm];
      };
    });
  };
}
