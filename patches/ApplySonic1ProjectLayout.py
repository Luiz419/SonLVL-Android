from pathlib import Path
r=Path("source/SonLVL-Android-Port")
if not r.exists(): raise SystemExit("Pasta extraida do SonLVL nao encontrada")
w=r/"SonLVL.Mobile/Editor/EditorWorkspace.cs"; s=w.read_text(encoding="utf-8")
if "BackgroundLayoutSavePath" not in s:
 s=s.replace("    public string? LayoutSavePath { get; private set; }\n","    public string? LayoutSavePath { get; private set; }\n    public string? BackgroundLayoutSavePath { get; private set; }\n",1)
 s=s.replace("        LayoutSavePath = null;\n","        LayoutSavePath = null;\n        BackgroundLayoutSavePath = null;\n",1)
 s=s.replace("    public void SetLayoutSaveTarget(string? path, ByteOrder byteOrder, string compression)\n    { LayoutSavePath = path; LayoutByteOrder = byteOrder; LayoutCompression = compression; }",
 """    public void SetLayoutSaveTarget(string? path, ByteOrder byteOrder, string compression, string? backgroundPath = null)
    { LayoutSavePath = path; BackgroundLayoutSavePath = backgroundPath; LayoutByteOrder = byteOrder; LayoutCompression = compression; }""",1)
 s=s.replace("ObjectLayoutSavePath = null; LayoutSavePath = null; Layout = null;","ObjectLayoutSavePath = null; LayoutSavePath = null; BackgroundLayoutSavePath = null; Layout = null;",1)
w.write_text(s,encoding="utf-8")
p=r/"SonLVL.Mobile/MainPage.cs"; s=p.read_text(encoding="utf-8")
a='''        ProjectAssetReference? layoutAsset = level.Assets.FirstOrDefault(a =>
            a.Key.Equals("layout", StringComparison.OrdinalIgnoreCase));
'''
b='''        bool s1Layout = project.GameVersion.Equals("S1", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("S1", StringComparison.OrdinalIgnoreCase);
        ProjectAssetReference? fgAsset = level.Assets.FirstOrDefault(a => a.Key.Equals("fglayout", StringComparison.OrdinalIgnoreCase));
        ProjectAssetReference? bgAsset = level.Assets.FirstOrDefault(a => a.Key.Equals("bglayout", StringComparison.OrdinalIgnoreCase));
        bool s1Loaded = false;
        if (s1Layout && fgAsset is { Exists: true } && bgAsset is { Exists: true })
        {
            try
            {
                string fc = level.Settings.GetValueOrDefault("fglayoutcmp") ?? project.Settings.GetValueOrDefault("fglayoutcmp") ?? "Uncompressed";
                string bc = level.Settings.GetValueOrDefault("bglayoutcmp") ?? project.Settings.GetValueOrDefault("bglayoutcmp") ?? "Uncompressed";
                byte[] fr = await File.ReadAllBytesAsync(fgAsset.Path), br = await File.ReadAllBytesAsync(bgAsset.Path);
                byte[] fb = await Task.Run(() => LevelGraphicsLoader.DecodeResource(fr, fc, project.GameVersion, fgAsset.Path));
                byte[] bb = await Task.Run(() => LevelGraphicsLoader.DecodeResource(br, bc, project.GameVersion, bgAsset.Path));
                LayoutDocument doc = await Task.Run(() => LayoutCodec.Read(fb, LayoutGameFormat.Sonic1Separate, bb));
                _workspace.SetLayout(doc, LayoutGameFormat.Sonic1Separate);
                _workspace.SetLayoutSaveTarget(fgAsset.Path, byteOrder, fc, bgAsset.Path);
                status.Add($"Layout Sonic 1 carregado: frente {doc.Foreground.GetLength(0)}×{doc.Foreground.GetLength(1)}, fundo {doc.Background.GetLength(0)}×{doc.Background.GetLength(1)}.");
                s1Loaded = true;
            }
            catch (Exception ex) { status.Add("Falha no layout Sonic 1: " + ex.Message); }
        }
        else if (s1Layout) status.Add("Layout Sonic 1 requer fglayout e bglayout existentes no INI.");
''' + a
if "bool s1Layout = project.GameVersion" not in s:
 if a not in s: raise SystemExit("MainPage layout anchor missing")
 s=s.replace(a,b,1)
s=s.replace("if (layoutAsset is { Exists: true } && s3kLayout)","if (!s1Loaded && !s1Layout && layoutAsset is { Exists: true } && s3kLayout)",1)
s=s.replace("else if (layoutAsset is { Exists: false })","else if (!s1Loaded && !s1Layout && layoutAsset is { Exists: false })",1)
s=s.replace("else if (layoutAsset is not null)","else if (!s1Loaded && !s1Layout && layoutAsset is not null)",1)
needle="                await WriteWithBackup(_workspace.LayoutSavePath!, encoded.Foreground);\n"
if "WriteWithBackup(_workspace.BackgroundLayoutSavePath!" not in s:
 if needle not in s: raise SystemExit("Save layout anchor missing")
 s=s.replace(needle,needle+'''                if (_workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate)
                    await WriteWithBackup(_workspace.BackgroundLayoutSavePath!, encoded.Background!);
''',1)
needle2='''            if (hasLayout && (!string.IsNullOrWhiteSpace(_workspace.LayoutSavePath)) && File.Exists(_workspace.LayoutSavePath))
'''
check='''            if (hasLayout && _workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate &&
                (string.IsNullOrWhiteSpace(_workspace.BackgroundLayoutSavePath) || !File.Exists(_workspace.BackgroundLayoutSavePath)))
                throw new InvalidOperationException("Arquivo BG do Sonic 1 não identificado. Use Exportar.");
'''
if "Arquivo BG do Sonic 1 não identificado" not in s:
 if needle2 not in s: raise SystemExit("Save validation anchor missing")
 s=s.replace(needle2,check+needle2,1)
p.write_text(s,encoding="utf-8")
print("Sonic 1 FG/BG automatic project loading and separate backup save installed.")
