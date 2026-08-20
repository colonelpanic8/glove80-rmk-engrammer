{
  description = "sunaku's Glorious Engrammer keymap for the Glove80, on RMK firmware";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs = {nixpkgs, ...}: let
    systems = ["x86_64-linux" "aarch64-linux"];
    forAllSystems = function:
      nixpkgs.lib.genAttrs systems (system: function (import nixpkgs {inherit system;}));
  in {
    # Convenience tools for the repository wrappers. Firmware and
    # moergo-control use the toolchain pinned by the submodule's flake.
    # Cross-compiling the firmware itself needs the toolchain pinned by the
    # moergo-rmk submodule, so `just firmware` shells into that flake rather
    # than duplicating the pin here.
    devShells = forAllSystems (pkgs: {
      default = pkgs.mkShell {
        packages = [pkgs.just pkgs.llvm];
      };
    });
  };
}
