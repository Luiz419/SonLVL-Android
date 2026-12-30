# Editor de pixels dos tiles, miniaturas de objetos e tela cheia. Rodar por último.
from pathlib import Path
main = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')
def rep(a, b):
    global s
    if s.count(a) != 1: raise SystemExit('trecho: ' + a)
    s = s.replace(a, b)
rep('_workspace.SetObjectSpriteFrames(loaded);', '_workspace.SetObjectSpriteFrames(loaded);\n        _objectPanel?.SetItems(_workspace.ObjectDefinitions, id => _workspace.GetObjectSprite(id));')
rep('        Content = edRoot;', '        Content = edRoot;\n        NoInsets(edRoot);')
grid = 'modes.Add(MakeButton("Grade", ToggleLayoutGrid));'
if s.count(grid) == 1:
    rep(grid, grid + '\\n        modes.Add(MakeButton("Pixels (paleta)", EditPixels));')
elif s.count('modes.Add(MakeButton("Balde", ToggleLayoutFill));') == 1 and 'MakeButton("Pixels (paleta)", EditPixels)' not in s:
    # Toolbar em abas: insere a ação de edição de pixels junto às ferramentas do layout.
    rep('modes.Add(MakeButton("Balde", ToggleLayoutFill));',
        'modes.Add(MakeButton("Balde", ToggleLayoutFill));\\n        modes.Add(MakeButton("Pixels (paleta)", EditPixels));')
elif 'MakeButton("Pixels (paleta)", EditPixels)' in s:
    print("Editor Pixels já está inserido.")
else:
    print("AVISO: toolbar atual não expõe Grade/Balde como modes.Add; editor Pixels mantém métodos, botão não foi inserido.")
rep('    private byte[] ChunkBytes()', r'''    private static void NoInsets(IView view)
    {
        if (view is Layout l) { l.SafeAreaEdges = SafeAreaEdges.None; foreach (var c in l) NoInsets(c); }
        else if (view is ScrollView sv) { sv.SafeAreaEdges = SafeAreaEdges.None; if (sv.Content is not null) NoInsets(sv.Content); }
    }

    private static byte[] PackTiles(string path, byte[] raw)
    {
        string ext = Path.GetExtension(path).ToLowerInvariant();
        if (ext == ".unc") return raw;
        if (ext == ".kos") return KosinskiCompressor.Compress(raw);
        if (ext != ".kosm" || raw.Length > 0xFFFF) throw new NotSupportedException("Ainda não salvo " + Path.GetFileName(path));
        int size = raw.Length == 0x8000 ? 0xA000 : raw.Length;
        var o = new List<byte> { (byte)(size >> 8), (byte)size };
        for (int at = 0; at < raw.Length; at += 0x1000)
        {
            o.AddRange(KosinskiCompressor.Compress(raw.AsSpan(at, Math.Min(0x1000, raw.Length - at)).ToArray()));
            if (at + 0x1000 < raw.Length) while ((o.Count - 2) % 16 != 0) o.Add(0);
        }
        return o.ToArray();
    }

    private async Task EditPixels()
    {
        if (_markerProject is null || _markerLevel is null) return;
        if (Unsaved) { await DisplayAlert("Pixels", "Toque em Salvar antes.", "OK"); return; }
        var files = _markerProject.GlobalAssets.Concat(_markerLevel.Assets)
            .Where(a => a.Key.Equals("tiles", StringComparison.OrdinalIgnoreCase) && a.Exists).Select(a => a.Path).Distinct().ToArray();
        if (files.Length == 0) return;
        string? name = await DisplayActionSheet("Arquivo de tiles", "Cancelar", null, files.Select(Path.GetFileName).ToArray()!);
        string? file = files.FirstOrDefault(f => Path.GetFileName(f) == name);
        if (file is null) return;
        byte[] data;
        try
        {
            string ext = Path.GetExtension(file).ToLowerInvariant();
            string cmp = ext == ".kosm" ? "KosinskiM" : ext == ".kos" ? "Kosinski" : ext == ".unc" ? "Uncompressed"
                : throw new NotSupportedException("Formato ainda não editável: " + ext);
            data = LevelGraphicsLoader.DecodeResource(File.ReadAllBytes(file), cmp, "S3K", file);
        }
        catch (Exception ex) { await DisplayAlert("Pixels", ex.Message, "OK"); return; }
        int count = data.Length / 32, tile = 0, color = 1, line = 0;
        if (count == 0) return;
        var pal = _workspace.ArtPalette;
        Color Rgb(int i) { uint c = pal.Length == 0 ? 0 : pal[(line * 16 + i) % pal.Length]; return Color.FromRgb((int)(c >> 16 & 255), (int)(c >> 8 & 255), (int)(c & 255)); }
        var cells = new Button[64];
        var swatches = new Button[16];
        var info = new Label { TextColor = Colors.White };
        void Draw()
        {
            for (int i = 0; i < 64; i++) { int b = data[tile * 32 + i / 2]; cells[i].BackgroundColor = Rgb(i % 2 == 0 ? b >> 4 : b & 15); }
            for (int i = 0; i < 16; i++) { swatches[i].BackgroundColor = Rgb(i); swatches[i].BorderWidth = i == color ? 3 : 0; }
            info.Text = $"Tile {tile:X3}/{count - 1:X3} • linha {line}";
        }
        var grid = new Grid { WidthRequest = 288, HeightRequest = 288, ColumnSpacing = 1, RowSpacing = 1 };
        for (int i = 0; i < 8; i++) { grid.ColumnDefinitions.Add(new ColumnDefinition(GridLength.Star)); grid.RowDefinitions.Add(new RowDefinition(GridLength.Star)); }
        for (int i = 0; i < 64; i++)
        {
            int k = i;
            cells[i] = new Button { CornerRadius = 0, Padding = 0, MinimumHeightRequest = 0, MinimumWidthRequest = 0 };
            cells[i].Clicked += (_, _) =>
            {
                int p = tile * 32 + k / 2;
                data[p] = (byte)(k % 2 == 0 ? (data[p] & 0x0F) | (color << 4) : (data[p] & 0xF0) | color);
                Draw();
            };
            grid.Add(cells[i], k % 8, k / 8);
        }
        var colors = new FlexLayout { Wrap = Microsoft.Maui.Layouts.FlexWrap.Wrap, WidthRequest = 288 };
        for (int i = 0; i < 16; i++)
        {
            int k = i;
            swatches[i] = new Button { WidthRequest = 34, HeightRequest = 34, Margin = 1, Padding = 0, BorderColor = Colors.White };
            swatches[i].Clicked += (_, _) => { color = k; Draw(); };
            colors.Add(swatches[i]);
        }
        Button B(string text, Action action) { var b = new Button { Text = text }; b.Clicked += (_, _) => action(); return b; }
        var save = B("Salvar", () => { });
        save.Clicked += async (_, _) =>
        {
            try
            {
                await WriteWithBackup(file, PackTiles(file, data));
                await Navigation.PopModalAsync();
                await LoadProjectLevelAsync(_markerProject!, _markerLevel!);
            }
            catch (Exception ex) { info.Text = ex.Message; }
        };
        var tools = new VerticalStackLayout
        {
            Spacing = 6,
            Children = { info, colors,
                new HorizontalStackLayout { Spacing = 6, Children = {
                    B("◀", () => { tile = (tile + count - 1) % count; Draw(); }), B("▶", () => { tile = (tile + 1) % count; Draw(); }),
                    B("+16", () => { tile = (tile + 16) % count; Draw(); }), B("Linha", () => { line = (line + 1) % 4; Draw(); }) } },
                new HorizontalStackLayout { Spacing = 6, Children = { save, B("Fechar", async () => await Navigation.PopModalAsync()) } } }
        };
        Draw();
        await Navigation.PushModalAsync(new ContentPage { BackgroundColor = Color.FromArgb("#141A23"),
            Content = new ScrollView { Content = new HorizontalStackLayout { Padding = 12, Spacing = 16, Children = { grid, tools } } } });
    }

    private byte[] ChunkBytes()''')
main.write_text(s, encoding='utf-8')
