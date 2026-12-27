"""Integrate the partial editing tools and expose image-to-tile import in the UI."""
from pathlib import Path

projects = list(Path("source").rglob("SonLVL.Mobile.csproj"))
if len(projects) != 1:
    raise SystemExit(f"Expected one MAUI project; found {len(projects)}")
root = projects[0].parent
source = Path("patches/MainPage.Editing.cs")
target = root / "MainPage.Editing.cs"
if not source.exists():
    raise SystemExit("MainPage.Editing.cs tool source is missing")
target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

main = root / "MainPage.cs"
s = main.read_text(encoding="utf-8-sig")
needle = 'modes.Add(MakeButton("Pixels (paleta)", EditPixels));'
addition = needle + '\n        modes.Add(MakeButton("Importar tiles (imagem)", ImportTilesImage));'
if s.count(needle) == 1:
    s = s.replace(needle, addition, 1)
elif s.count('MakeButton("Importar tiles (imagem)", ImportTilesImage)') == 1:
    print("Image-to-tile import button already present")
else:
    raise SystemExit("Could not find unique tile-pixel editor button anchor")

method = '''\n    private async Task ImportTilesImage()\n    {\n        try\n        {\n            var result = await FilePicker.Default.PickAsync(new PickOptions\n            {\n                PickerTitle = "Importar imagem para tiles 4bpp",\n                FileTypes = new FilePickerFileType(new Dictionary<DevicePlatform, IEnumerable<string>>\n                {\n                    { DevicePlatform.Android, new[] { "image/png", "image/jpeg", "image/webp", "image/bmp" } },\n                    { DevicePlatform.WinUI, new[] { ".png", ".jpg", ".jpeg", ".webp", ".bmp" } }\n                })\n            });\n            if (result is null) return;\n            await using var stream = await result.OpenReadAsync();\n            using var memory = new MemoryStream();\n            await stream.CopyToAsync(memory);\n            await ImportImageTexture(memory.ToArray(), result.FileName);\n            await DisplayAlert("Importar tiles", "Imagem convertida para pixels 4bpp usando a paleta atual. Revise o resultado e salve o projeto.", "OK");\n        }\n        catch (Exception ex) { await DisplayAlert("Importar tiles", ex.Message, "OK"); }\n    }\n'''
if 'private async Task ImportTilesImage()' in s:
    print("Import method already present")
else:
    # ImportImageTexture belongs to the copied MainPage.Editing.cs partial,
    # so inject the picker handler into MainPage.cs at the class closing brace.
    class_end = s.rfind("\\n}")
    if class_end < 0:
        raise SystemExit("Could not locate MainPage class closing brace")
    s = s[:class_end] + method + s[class_end:]
main.write_text(s, encoding="utf-8")
print("Partial editor tools copied and image import wired.")
