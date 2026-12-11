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


## ApplySpriteMappingFoundation.py
Installs `GenesisSpriteMappingCodec.cs` into the extracted Core project and adds a regression fixture based on the uploaded Sonic 3K Elephant Block mapping. It supports explicit S3K six-byte mapping records and frame-table label indirection. It does not yet load XML object definitions or render the decoded pieces in the mobile canvas; Sonic 1/2 macro mappings are not yet supported. The Android workflow runs this patch after the zoom controls and before Core regression tests.
