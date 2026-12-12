from pathlib import Path

files = list(Path("source").rglob("SpriteProjectRenderer.cs"))
if len(files) != 1:
    raise SystemExit(f"Esperava um SpriteProjectRenderer.cs; encontrei {len(files)}")

path = files[0]
content = path.read_text(encoding="utf-8")
old = '            string compression = string.IsNullOrWhiteSpace(source.Compression) ? (defaultCompression ?? "Uncompressed") : source.Compression;'
new = '''            // SonLVL PC uses GameInfo.ObjectArtCompression when an ArtFile does
            // not override it. GameInfo's documented default is Nemesis.
            string compression = !string.IsNullOrWhiteSpace(source.Compression)
                ? source.Compression
                : !string.IsNullOrWhiteSpace(defaultCompression) ? defaultCompression : "Nemesis";'''
if new in content:
    print("Fallback de compressão padrão dos sprites já aplicado.")
elif content.count(old) == 1:
    path.write_text(content.replace(old, new, 1), encoding="utf-8")
    print("Fallback de compressão SonLVL (Nemesis) aplicado:", path)
else:
    raise SystemExit("Linha de seleção da compressão de ArtFile não encontrada de forma única.")

main_files = [p for p in Path("source").rglob("MainPage.cs") if p.parent.name == "SonLVL.Mobile"]
if len(main_files) != 1:
    raise SystemExit(f"Esperava um MainPage.cs; encontrei {len(main_files)}")
main = main_files[0]
text = main.read_text(encoding="utf-8")
old = '''                string? artCompression = project.Settings.GetValueOrDefault("objartcmp")
                    ?? project.Settings.GetValueOrDefault("artcmp");'''
new = '''                string? artCompression = project.Settings.GetValueOrDefault("objartcmp");
                if (string.IsNullOrWhiteSpace(artCompression))
                    artCompression = project.Settings.GetValueOrDefault("artcmp");'''
if new in text:
    print("Leitura do override objartcmp já normalizada.")
elif text.count(old) == 1:
    main.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("Override objartcmp/artcmp normalizado:", main)
else:
    raise SystemExit("Bloco de configuração artCompression não encontrado de forma única.")

# Apply the Sonic CD PC tile-compression default used by SonLVL PC.
loader_files = list(Path("source").rglob("LevelGraphicsLoader.cs"))
if len(loader_files) != 1:
    raise SystemExit(f"Esperava um LevelGraphicsLoader.cs; encontrei {len(loader_files)}")
loader = loader_files[0]
loader_text = loader.read_text(encoding="utf-8")
old_default = '''            "S1" or "SCD" or "S2NA" => GenesisCompression.Nemesis,
            "S2" => GenesisCompression.Kosinski,
            "S3K" or "SKC" => GenesisCompression.KosinskiM,
            _ => GenesisCompression.Uncompressed'''
new_default = '''            "S1" or "SCD" or "S2NA" => GenesisCompression.Nemesis,
            "S2" => GenesisCompression.Kosinski,
            "S3K" or "SKC" => GenesisCompression.KosinskiM,
            "SCDPC" => GenesisCompression.Szdd,
            _ => GenesisCompression.Uncompressed'''
if new_default in loader_text:
    print("Padrão SZDD do Sonic CD PC já aplicado.")
elif loader_text.count(old_default) == 1:
    loader.write_text(loader_text.replace(old_default, new_default, 1), encoding="utf-8")
    print("Padrão de tiles SCDPC/SZDD aplicado.")
else:
    raise SystemExit("Tabela de compressão padrão de tiles não encontrada.")

# Surface sprite-loading failures in the level report instead of hiding them
# exclusively in Android's debug log.
main_files = [p for p in Path("source").rglob("MainPage.cs") if p.parent.name == "SonLVL.Mobile"]
if len(main_files) != 1:
    raise SystemExit(f"Esperava um MainPage.cs; encontrei {len(main_files)}")
main = main_files[0]
text = main.read_text(encoding="utf-8")
# Connect sprite diagnostics to the visible level-load report. Earlier workflow
# patches may move RefreshLayoutPalette, so anchor on the status list instead
# of assuming a fixed sequence of statements.
import re
method_start = text.find("    private async Task LoadProjectLevelAsync(")
method_end = text.find("\n    private ", method_start + 1)
if method_start < 0:
    raise SystemExit("LoadProjectLevelAsync não encontrado.")
if method_end < 0:
    method_end = len(text)
method = text[method_start:method_end]
method = re.sub(r"^\s*await LoadObjectSpritesAsync\(project\);\s*\n", "", method, flags=re.M)
status_line = "        var status = new List<string>();"
if "status.AddRange(await LoadObjectSpritesAsync(project));" not in method:
    if method.count(status_line) != 1:
        raise SystemExit("Lista de status do carregamento da fase não encontrada de forma única.")
    method = method.replace(status_line, status_line + "\n        status.AddRange(await LoadObjectSpritesAsync(project));", 1)
text = text[:method_start] + method + text[method_end:]

old_sig = '    private async Task LoadObjectSpritesAsync(SonLvlProject project)\n    {\n        var loaded = new Dictionary<byte, List<Microsoft.Maui.Graphics.IImage>>();'
new_sig = '    private async Task<IReadOnlyList<string>> LoadObjectSpritesAsync(SonLvlProject project)\n    {\n        var diagnostics = new List<string>();\n        var loaded = new Dictionary<byte, List<Microsoft.Maui.Graphics.IImage>>();'
if new_sig not in text:
    if text.count(old_sig) != 1:
        raise SystemExit("Assinatura de LoadObjectSpritesAsync não encontrada.")
    text = text.replace(old_sig, new_sig, 1)

text = text.replace(
    'System.Diagnostics.Debug.WriteLine($"Sprite do objeto {definition.Id} não carregado: {ex.Message}");',
    'diagnostics.Add($"Sprite bitmap {definition.Id}: {ex.Message}");\n                System.Diagnostics.Debug.WriteLine($"Sprite do objeto {definition.Id} não carregado: {ex.Message}");',
    1)
text = text.replace(
    '                foreach (var issue in binarySprites.Issues)\n                    System.Diagnostics.Debug.WriteLine($"Sprite binário {issue.ObjectId}: {issue.Message}");',
    '                foreach (var issue in binarySprites.Issues)\n                {\n                    diagnostics.Add($"Sprite {issue.ObjectId} ({issue.ObjectName}): {issue.Message}");\n                    System.Diagnostics.Debug.WriteLine($"Sprite binário {issue.ObjectId}: {issue.Message}");\n                }',
    1)
text = text.replace(
    '            System.Diagnostics.Debug.WriteLine("Carregamento de sprites Mapping/DPLC: " + ex.Message);',
    '            diagnostics.Add("Carregamento de sprites Mapping/DPLC: " + ex.Message);\n            System.Diagnostics.Debug.WriteLine("Carregamento de sprites Mapping/DPLC: " + ex.Message);',
    1)
old_end = '''        _workspace.SetObjectSpriteFrames(loaded);
        _canvas.Invalidate();
    }

    private static async Task<string> ExtractProjectArchiveAsync'''
new_end = '''        _workspace.SetObjectSpriteFrames(loaded);
        diagnostics.Insert(0, $"Sprites de objetos carregados: {loaded.Sum(x => x.Value.Count)} quadros em {loaded.Count} IDs; definições no projeto: {project.ObjectDefinitions.Count}.");
        if (project.Levels.Count == 0)
            diagnostics.Add("Não há fase no projeto para obter a paleta dos sprites binários.");
        _canvas.Invalidate();
        return diagnostics;
    }

    private static async Task<string> ExtractProjectArchiveAsync'''
if new_end not in text:
    if text.count(old_end) != 1:
        raise SystemExit("Final de LoadObjectSpritesAsync não encontrado.")
    text = text.replace(old_end, new_end, 1)
main.write_text(text, encoding="utf-8")
print("Diagnóstico de sprites conectado ao relatório visível da fase.")
