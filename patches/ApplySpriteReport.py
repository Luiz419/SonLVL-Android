"""Sprites de objetos C# (aproximado), relatório de falhas na tela e anéis S3K."""
from pathlib import Path
import shutil

def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def edit_optional(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) == 1:
        path.write_text(text.replace(old, new), encoding="utf-8")
        return True
    print(f"  (opcional) {path.name}: trecho '{old[:50]}' encontrado {text.count(old)} vezes — pulado")
    return False

def _removed(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def one(name):
    found = list(Path("source").rglob(name))
    if len(found) != 1:
        raise SystemExit(f"Esperava um {name}; encontrei {len(found)}")
    return found[0]

main = one("MainPage.cs")
renderer = one("SpriteProjectRenderer.cs")
shutil.copy("patches/SpriteCodeDefinitionReader.cs", renderer.parent)

edit(renderer, ".Concat(SpriteIniDefinitionReader.Read(project)))",
     ".Concat(SpriteIniDefinitionReader.Read(project)).Concat(SpriteCodeDefinitionReader.Read(project)))")
# Um objeto com defeito não pode derrubar os sprites de todos os outros.
edit(renderer, "catch (Exception ex) when (ex is IOException or InvalidDataException or NotSupportedException or ArgumentException or FormatException or OverflowException)",
     "catch (Exception ex) when (ex is not OperationCanceledException)")

edit(main, "    private async Task LoadObjectSpritesAsync(",
     "    private readonly Dictionary<byte, string> _spriteIssues = new();\n    private string? _spriteError;\n\n    private async Task LoadObjectSpritesAsync(")
edit(main, "        // Prefer real binary Mapping/DPLC sprites",
     "        _spriteIssues.Clear();\n        _spriteError = null;\n        // Prefer real binary Mapping/DPLC sprites")
edit(main, 'System.Diagnostics.Debug.WriteLine($"Sprite binário {issue.ObjectId}: {issue.Message}");',
     '{\n                    if (byte.TryParse(issue.ObjectId, System.Globalization.NumberStyles.HexNumber, null, out byte failed))\n                        _spriteIssues[failed] = issue.Message;\n                }')
edit(main, 'System.Diagnostics.Debug.WriteLine("Carregamento de sprites Mapping/DPLC: " + ex.Message);',
     '_spriteError = $"{ex.GetType().Name}: {ex.Message}";')

edit(main, "        var lines = level.Assets.Select(",
'''        var used = _workspace.Objects.Select(o => o.Id).Distinct().OrderBy(id => id).ToList();
        var missing = used.Where(id => _workspace.GetObjectSprite(id) is null).ToList();
        status.Add($"SPRITES: {used.Count - missing.Count} de {used.Count} tipos de objeto da fase com imagem.");
        if (_spriteError is not null) status.Add("Erro geral nos sprites: " + _spriteError);
        foreach (byte id in missing.Take(12))
            status.Add($"{id:X2} {_workspace.GetObjectName(id)}: {_spriteIssues.GetValueOrDefault(id, "sem definição de imagem legível")}");

        var lines = level.Assets.Select(''')

# Anéis S3K: 4 bytes zero no início e FFFF no fim.
edit_optional(main, "else ringMarkers.AddRange(LevelMarkerCodec.ReadSonic3K(rb,byteOrder));",
'''else
                {
                    if (rb.Length >= 6 && rb.Length % 4 == 2 && rb[^1] == 0xFF && rb[^2] == 0xFF) rb = rb[..^2];
                    if (rb.Length >= 4 && rb.Take(4).All(b => b == 0)) rb = rb[4..];
                    ringMarkers.AddRange(LevelMarkerCodec.ReadSonic3K(rb,byteOrder));
                }''')
print("Sprites C#, relatório e anéis aplicados.")
