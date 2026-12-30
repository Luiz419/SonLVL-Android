#!/usr/bin/env python3
# Sprites C# (pedra do S3K), linha d'água, salvar blocos/chunks divididos e botão de compilar.
# Rodar por último.
from pathlib import Path
import re
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent
core = root.parent / 'SonLVL.Core'

def edit(path, old, new):
    s = path.read_text(encoding='utf-8-sig')
    if s.count(old) != 1:
        raise SystemExit(f'{path.name}: trecho encontrado {s.count(old)} vezes: {old[:80]!r}')
    path.write_text(s.replace(old, new), encoding='utf-8')

code = core / 'Sprites/SpriteCodeDefinitionReader.cs'
main = root / 'MainPage.cs'
work = root / 'Editor/EditorWorkspace.cs'
draw = root / 'Editor/PixelCanvasDrawable.cs'

# 1. Sprites: não misturar a arte de outra classe do mesmo arquivo .cs.
edit(code, 'if (!TryDescribe(body, root, codeFile, false, out string artPath, out string compression, out int artOffset, out string mapPath, out int frame, out int palette)\n                    && !TryDescribe(',
     'bool fromBody = TryDescribe(body, root, codeFile, false, out string artPath, out string compression, out int artOffset, out string mapPath, out int frame, out int palette);\n                if (!fromBody\n                    && !TryDescribe(')
edit(code, 'if (stacked.Count == 0) stacked = CollectArt(code, root, codeFile);',
     'if (stacked.Count == 0 && !fromBody) stacked = CollectArt(code, root, codeFile);')
# BuildSpritesProperties("arte.nem", "mapa.asm", quadroInicial, paleta, ...)
edit(code, '        if (TryFindArt(body, root, codePath, out artPath, out compression, preferLast)\n',
'''        Match artFirst = Regex.Match(body,
            @"BuildSpritesProperties\\(\\s*@?""([^""]+\\.(?:nem|unc|kosm|kos|bin))""\\s*,\\s*@?""([^""]+\\.asm)""\\s*,\\s*(-?\\d+)\\s*,\\s*(\\d+)",
            RegexOptions.IgnoreCase);
        if (artFirst.Success && Resolve(root, codePath, artFirst.Groups[1].Value, out artPath)
            && Resolve(root, codePath, artFirst.Groups[2].Value, out mapPath))
        {
            compression = CompressionOf(artPath);
            if (compression.Length == 0) compression = "Nemesis";
            palette = int.Parse(artFirst.Groups[4].Value, System.Globalization.CultureInfo.InvariantCulture);
            Match first = Regex.Match(body[artFirst.Index..], @"\\{\\s*""[^""]*""\\s*,\\s*(\\d+)\\s*\\}");
            frame = Math.Max(0, int.Parse(artFirst.Groups[3].Value, System.Globalization.CultureInfo.InvariantCulture)
                + (first.Success ? int.Parse(first.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture) : 0));
            return true;
        }
        if (TryFindArt(body, root, codePath, out artPath, out compression, preferLast)
''')

# 2. Linha d'água (waterheight do INI é hexadecimal).
edit(work, '    public int ChunkPixels { get; set; } = 128;\n',
     '    public int ChunkPixels { get; set; } = 128;\n    public int? WaterY { get; set; }\n    public bool ShowWater { get; set; } = true;\n')
edit(main, '    private async Task LoadProjectLevelAsync(SonLvlProject project, SonLvlLevel level)\n    {\n',
     '''    private async Task LoadProjectLevelAsync(SonLvlProject project, SonLvlLevel level)
    {
        _workspace.WaterY = level.Settings.TryGetValue("waterheight", out string? water)
            && int.TryParse(water.Trim(), System.Globalization.NumberStyles.HexNumber, null, out int waterY) ? waterY : null;
''')
edit(draw, '            DrawObjects(canvas, left, top, right, bottom);\n',
'''            DrawObjects(canvas, left, top, right, bottom);
            if (workspace.ShowWater && workspace.WaterY is int water && workspace.Layout is { } waterLayout)
            {
                float waterTop = water * ObjectScale;
                float waterWidth = waterLayout.Foreground.GetLength(0) * LayoutCell;
                float levelBottom = waterLayout.Foreground.GetLength(1) * LayoutCell;
                if (waterTop < levelBottom)
                {
                    canvas.FillColor = Color.FromRgba(40, 110, 255, 60);
                    canvas.FillRectangle(0, waterTop, waterWidth, levelBottom - waterTop);
                    canvas.StrokeColor = Color.FromArgb("#62B7FF");
                    canvas.StrokeSize = 1;
                    canvas.DrawLine(0, waterTop, waterWidth, waterTop);
                }
            }
''')
# A toolbar da versão 2.7.0 foi reorganizada em abas; o botão Grade antigo
# pode não existir. Só aplicar o toggle de água no layout legado reconhecido.
grade = 'modes.Add(MakeButton("Grade", ToggleLayoutGrid));'
current = main.read_text(encoding='utf-8-sig')
if current.count(grade) == 1:
    edit(main, grade,
         grade + '\\n        modes.Add(MakeButton("Água", () =>\\n        {\\n            _workspace.ShowWater = !_workspace.ShowWater;\\n            _canvas.Invalidate();\\n            return Task.CompletedTask;\\n        }));')
elif 'SetupTabs(modes);' in current and '_tabBar.Add(button);' in current:
    print('Grade/toolbar reorganizada em abas; toggle Água legado não aplicado.')
else:
    raise SystemExit('toolbar sem Grade nem estrutura de abas reconhecida')
category = '"Frente", "Fundo", "Anéis")'
current = main.read_text(encoding='utf-8')
if current.count(category) == 1:
    edit(main, category, '"Frente", "Fundo", "Anéis", "Água")')
elif 'SetupTabs(modes);' in current and '_tabBar.Add(button);' in current:
    print('Categorias já organizadas pela estrutura de abas; sem ajuste legado de Água.')
else:
    raise SystemExit('categoria Layout não reconhecida')

# 3. Blocos/chunks divididos (Primary + Secondary).
edit(main, 'blockAssets.Length == 1 && blockAssets[0].Exists ? blockAssets[0].Path : null,',
     'blockAssets.Length > 0 && blockAssets.All(a => a.Exists && (blockAssets.Length == 1 || !a.ConfigValue.Contains(\':\'))) ? blockAssets[0].Path : null,')
edit(main, 'chunkAssets.Length == 1 && chunkAssets[0].Exists ? chunkAssets[0].Path : null,',
     'chunkAssets.Length > 0 && chunkAssets.All(a => a.Exists && (chunkAssets.Length == 1 || !a.ConfigValue.Contains(\':\'))) ? chunkAssets[0].Path : null,')
edit(main, '                _workspace.SetBlockChunkSaveTargets(\n',
     '                _blockFiles = blockAssets.Select(a => a.Path).ToArray();\n                _chunkFiles = chunkAssets.Select(a => a.Path).ToArray();\n                _workspace.SetBlockChunkSaveTargets(\n')
s = main.read_text(encoding='utf-8')
for kind, var in (('Blocks', '_blockFiles'), ('Chunks', '_chunkFiles')):
    pattern = rf'if \(_workspace\.{kind}\.Count > 0\) await WriteWithBackup\(_workspace\.{kind}SavePath!.*\n'
    data = 'ChunkBlockCodec.WriteBlocks(_workspace.Blocks, ByteOrder.BigEndian)' if kind == 'Blocks' else 'ChunkBytes()'
    unit = 'ChunkBlockCodec.BlockEntrySize' if kind == 'Blocks' else 'ChunkBlockCodec.ChunkEntrySize'
    s, n = re.subn(pattern, lambda m: f'if (_workspace.{kind}.Count > 0) await SaveSplit({var}, _workspace.{kind}Compression, {data}, {unit});\n', s)
    if n != 1:
        raise SystemExit(f'salvamento de {kind} nao encontrado')
main.write_text(s, encoding='utf-8')

# Confere a compressão antes de gravar, para não estragar o arquivo.
edit(main, 'return KosinskiCompressor.Compress(raw);',
     'byte[] packed = KosinskiCompressor.Compress(raw);\n        if (!KosinskiDecoder.Decompress(packed).SequenceEqual(raw))\n            throw new InvalidDataException("A compressão falhou na conferência: " + Path.GetFileName(path));\n        return packed;')

edit(main, '    private byte[] ChunkBytes()\n',
'''    private string[] _blockFiles = Array.Empty<string>();
    private string[] _chunkFiles = Array.Empty<string>();

    // Devolve cada pedaço ao seu arquivo; o que for adicionado vai para o último.
    private async Task SaveSplit(string[] files, string compression, byte[] data, int unit)
    {
        // O carregador usa o arquivo como está quando ele não descomprime; grava do mesmo jeito.
        (int Length, bool Raw) Inspect(string file)
        {
            byte[] raw = File.ReadAllBytes(file);
            byte[] decoded;
            try { decoded = LevelGraphicsLoader.DecodeResource(raw, compression, "S3K", file); }
            catch (InvalidDataException) when (raw.Length % unit == 0) { decoded = raw; }
            if (decoded.Length % unit != 0 && raw.Length % unit == 0) decoded = raw;
            return (decoded.Length, ReferenceEquals(decoded, raw));
        }
        var parts = files.Select(Inspect).ToArray();
        var lengths = parts.Take(files.Length - 1).Select(p => p.Length).ToArray();
        if (data.Length < lengths.Sum())
            throw new InvalidDataException("Os dados ficaram menores que os arquivos originais; nada foi gravado.");
        var outputs = new byte[files.Length][];
        int at = 0;
        for (int i = 0; i < files.Length; i++)
        {
            int size = i < lengths.Length ? lengths[i] : data.Length - at;
            byte[] slice = data.AsSpan(at, size).ToArray();
            outputs[i] = parts[i].Raw ? slice : Pack(files[i], compression, slice);
            at += size;
        }
        for (int i = 0; i < files.Length; i++) await WriteWithBackup(files[i], outputs[i]);
    }

    private byte[] ChunkBytes()
''')

# 4. O Android não monta a ROM: salva e envia o projeto para compilar no PC.
s = main.read_text(encoding='utf-8')
a = s.index('    private async Task BuildRom()')
b = s.index('    private static async Task WriteWithBackup(')
s = s[:a] + '''    private async Task BuildRom()
    {
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar no PC", "Abra a decompilação primeiro.", "OK");
            return;
        }
        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;
            await DisplayAlert("Compilar no PC", "O Android não gera a ROM. Envie o ZIP ao PC e rode o build da decompilação.", "OK");
            await ShareProject();
        }
        catch (Exception ex) { await DisplayAlert("Compilar no PC", ex.Message, "OK"); }
    }

''' + s[b:]
if s.count('MakeButton("Compilar ROM", BuildRom)') != 1:
    raise SystemExit('botao de compilar nao encontrado')
main.write_text(s.replace('MakeButton("Compilar ROM", BuildRom)', 'MakeButton("Compilar no PC", BuildRom)'), encoding='utf-8')
print('ok')
