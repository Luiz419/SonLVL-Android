# v0.8.0 editor patch set

## ApplyZoomControls.py
Adds four controls to the editor toolbar:
- Zoom + and Zoom − change magnification in 25% steps.
- 100% restores native zoom.
- Ajustar calculates a fit zoom for the active layout/art/chunk/block/tile view.

Zoom changes preserve the world point at the center of the canvas. The workspace's existing zoom clamp (0.25×–8×), pan implementation, pinch gesture, rendering cache, and original project files remain in place.

The patch is applied after ApplyEditorLayout.py by the Android workflow. It is idempotent: repeated runs do not duplicate controls or methods.

## Validation status
The patch was applied to a local extraction of the v0.7.1 source archive and its expected controls/methods were confirmed in MainPage.cs. The Android CI build is the authoritative compile/test check; do not call the feature release-ready until that run succeeds.


## Sprite loading and rendering from game decompilations
- `GenesisClassicSpriteMappingCodec.cs` reads native Sonic 1 five-byte mapping records and Sonic 2 `spriteHeader/spritePiece` mappings.
- `GenesisSpriteMappingCodec.cs` reads Sonic 3 & Knuckles six-byte mappings and frame-table indirection.
- `ObjectSpriteLoader.cs` searches the selected game's decompilation tree directly. It does not use SonLVL XML to choose sprite art or mappings.
- Sonic 1 uses `_maps/objXX.asm` and the `artnem/artunc/artkos` folders; Sonic 2 follows object mapping includes and `ArtTile_ArtNem_*` references in `s2.asm`; S3K resolves object names from its pointer tables and searches the corresponding sprite folders.
- Nemesis/Kosinski compression is selected from the decompilation folder/extension, including Sonic 1 Nemesis files whose extension is `.bin`.
- Object sprites are cached per object ID and drawn using native Genesis pixel size with horizontal run batching. The Sonic player sprite is also loaded from each game's decompilation and drawn at available start-position markers.
- Regression fixtures cover the native Sonic 1/Sonic 2 mapping readers and S3K frame mapping decoder.

## Remaining release checks
A successful Android CI build proves compilation and the automated Core tests only. It does not prove correct art/mapping pairing for every object or device rendering. Validate Sonic 1, Sonic 2, and S3K projects with their full decompilation folders, confirm object editing/save/reopen, and benchmark on a physical Android device before claiming 60 FPS. Sonic CD is not yet supported by this patch set.
