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
