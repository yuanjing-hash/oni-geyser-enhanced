# Sources and notices

## Customize Geyser

Original author: **Truinto**.

- [Project source](https://github.com/Truinto/ONI-Modloader-SimpleMods)
- [Customize Geyser source directory](https://github.com/Truinto/ONI-Modloader-SimpleMods/tree/master/Mods/CustomizeGeysers)
- [Steam Workshop item](https://steamcommunity.com/sharedfiles/filedetails/?id=1861107947)
- [Upstream license](https://github.com/Truinto/ONI-Modloader-SimpleMods/blob/master/LICENSE), checked on 2026-12-04 and retained in [docs/licenses/CustomizeGeyser.LICENSE](docs/licenses/CustomizeGeyser.LICENSE).

The build patches the original 1.0.36.0 assembly only when its SHA-256 matches `6E8F5B81A9878668FECC86883B17BBD6502C456B07CEBE3E5E3A419116C4E5BB`. Modified upstream behavior includes Chinese morph-target labels, restored selection normalization, immediate target refresh and an optional Mod Manager UI-lifetime compatibility hook. The original assembly and component identities are retained for existing saves.

The seven text/translation resources under `config/upstream/` originate from that mod. Their hashes are recorded in `config/upstream/provenance.json`. Generated translation output includes an empty-tooltip repair and labels for configured geyser IDs. Upstream copyright and license notices are copied into every built runtime payload.

## More Geysers

The existing colony used internal types from Workshop item `3829424242`. These IDs and functional configuration values are retained for save compatibility. Imported display descriptions have been rewritten. The new build requires original artwork and motion for all twenty imported types and does not copy or distribute that mod's DLL, textures or animation data. An older personal migration archive may still contain those resources; it is excluded from this repository and is not the public-release artifact.

## Original additions and generated art

The helper code, reproducible assembly patch, packaging and installer logic, new motion timelines and original raster asset sources are maintained in this repository. Raster art is AI-assisted; the corresponding prompts, inputs and selected source hashes belong in the asset provenance records. Record the human maintainer and intended contribution license before a public release. This document does not assert exclusive copyright in generated output.

## Build tools and game runtime

The Kanim authoring pipeline uses [kanimal-SE](https://github.com/skairunner/kanimal-SE) under its own MIT license; tool binaries are build dependencies and are kept out of the gameplay payload. Its pinned version and license are documented with the animation toolchain.

Mono.Cecil, Harmony and the installed game's managed assemblies are build/runtime dependencies under their respective licenses. This source repository and portable mod payload do not redistribute the game's assemblies or Harmony DLL. Mod Manager is an optional runtime target of a narrow compatibility patch, not a copied dependency.

The remaining 26 geyser animations are references to resources already supplied by the user's game and DLC. This project does not distribute those native images or motion data.
