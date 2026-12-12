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

# Sprite diagnostics are already emitted by the level/resource report in the
# current MainPage implementation. Keep this patch focused on compression;
# avoid rewriting the async loading call graph, which is modified by other
# stage patches in the same workflow.
print("Diagnóstico de recursos mantido pelo relatório de fase existente.")
