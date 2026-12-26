#!/usr/bin/env python3
# Menu em abas, Desfazer/Refazer, saves do projeto e editor de paleta. Rodar por último.
from pathlib import Path
main = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')

def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit('trecho nao encontrado: ' + old)
    s = s.replace(old, new)

rep('MakeButton("Desfazer", UndoObjects)', 'MakeButton("Desfazer", () => History(false))')
rep('MakeButton("Refazer", RedoObjects)', 'MakeButton("Refazer", () => History(true))')
rep('MakeButton("Editor de paleta", OpenPaletteEditor)', 'MakeButton("Editor de paleta", PickPalette)')
rep('_markerLevel = level; _held = null;', '_markerLevel = level; _markerProject = project; _held = null;')
# as abas são montadas depois que todos os botões existem
rep('        edRoot.Add(header, 0, 0);', '        SetupTabs(modes);\n        edRoot.Add(header, 0, 0);')

rep('    private void PaintLayoutAt(', r'''    private SonLvlProject? _markerProject;

    private void SetupTabs(HorizontalStackLayout bar)
    {
        bar.Add(MakeButton("Criar save", CreateSave));
        bar.Add(MakeButton("Carregar save", LoadSave));
        bar.Add(MakeButton("Enviar ZIP", ShareProject));
        var items = bar.Children.OfType<View>().ToList();
        string Category(View v)
        {
            string t = (v as Button)?.Text ?? "";
            bool Has(params string[] k) => k.Any(x => t.Contains(x, StringComparison.OrdinalIgnoreCase));
            if (t.Length == 0 || Has("Compilar", "Carregar arte", "save", "ZIP")) return "Fase";
            if (Has("colis", "Perfil", "Caminho", "Ângulo")) return "Colisão";
            if (Has("paleta", "cor")) return "Paleta";
            if (Has("layout", "Pincel", "Borracha", "Balde", "Grade", "célula", "bloco", "Fase", "Frente", "Fundo", "Anéis") && !Has("Snap")) return "Layout";
            return "Objetos";
        }
        var map = items.Select(v => (View: v, Tab: Category(v))).ToList();
        var tabs = new List<Button>();
        void Show(string name)
        {
            foreach (var (view, tab) in map) view.IsVisible = tab == name;
            foreach (var b in tabs) b.BackgroundColor = Color.FromArgb(b.Text == name ? "#E2A43B" : "#242E3F");
            // Entrar na aba Objetos também ativa o modo de interação do canvas.
            if (name == "Objetos")
            {
                _workspace.SetMode(EditorMode.Objects);
                _modeLabel.Text = "Modo: Objetos (selecione, coloque, mova ou remova)";
                _canvas.Invalidate();
            }
        }
        int at = 0;
        foreach (string name in new[] { "Fase", "Layout", "Objetos", "Colisão", "Paleta" })
        {
            var button = MakeButton(name, () => { Show(name); return Task.CompletedTask; });
            tabs.Add(button);
            bar.Insert(at++, button);
        }
        Show("Fase");
    }

    private async Task History(bool redo)
    {
        if (_workspace.Mode is (EditorMode.Foreground or EditorMode.Background))
        {
            if (redo ? _workspace.RedoLayout() : _workspace.UndoLayout()) await RefreshLayoutPreviewAsync();
        }
        else if (redo) _workspace.RedoObjects();
        else _workspace.UndoObjects();
        _canvas.Invalidate();
    }

    private bool Unsaved => _workspace.LayoutDataDirty || _workspace.ObjectDataDirty
        || _workspace.CollisionDataDirty || _workspace.BlockChunkDataDirty;

    private string? ProjectRoot => _markerProject is null ? null
        : Directory.GetParent(Path.GetDirectoryName(_markerProject.ConfigPath)!)!.FullName;

    private string SaveFolder => Directory.CreateDirectory(Path.Combine(FileSystem.AppDataDirectory, "saves",
        Path.GetFileName(ProjectRoot!))).FullName;

    private async Task CreateSave()
    {
        if (ProjectRoot is not string root) return;
        if (Unsaved) { await DisplayAlert("Saves", "Toque em Salvar antes de criar o save.", "OK"); return; }
        string zip = Path.Combine(SaveFolder, DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss") + ".zip");
        await Task.Run(() => System.IO.Compression.ZipFile.CreateFromDirectory(root, zip));
        await DisplayAlert("Saves", "Save criado: " + Path.GetFileNameWithoutExtension(zip), "OK");
    }

    private async Task LoadSave()
    {
        if (ProjectRoot is not string root) return;
        var names = Directory.GetFiles(SaveFolder, "*.zip").Select(Path.GetFileName).OrderDescending().ToArray();
        string? pick = await DisplayActionSheet("Restaurar (substitui os arquivos atuais)", "Cancelar", null, names!);
        if (pick is null || pick == "Cancelar") return;
        await Task.Run(() => System.IO.Compression.ZipFile.ExtractToDirectory(Path.Combine(SaveFolder, pick), root, true));
        await LoadProjectLevelAsync(_markerProject!, _markerLevel!);
    }

    private async Task ShareProject()
    {
        if (ProjectRoot is not string root) return;
        if (Unsaved) { await DisplayAlert("ZIP", "Toque em Salvar antes de enviar.", "OK"); return; }
        string zip = Path.Combine(FileSystem.CacheDirectory, "projeto.zip");
        File.Delete(zip);
        await Task.Run(() => System.IO.Compression.ZipFile.CreateFromDirectory(root, zip));
        await Share.Default.RequestAsync(new ShareFileRequest("Projeto", new ShareFile(zip)));
    }

    // Posição (arquivo, byte) de cada uma das 64 cores da fase
    private Dictionary<int, (string Path, int Offset)> PaletteMap()
    {
        var map = new Dictionary<int, (string, int)>();
        foreach (var a in _markerProject!.GlobalAssets.Concat(_markerLevel!.Assets)
                     .Where(a => a.Key.Equals("palette", StringComparison.OrdinalIgnoreCase) && a.Exists))
        {
            var p = a.ConfigValue.Split(':');
            if (p.Length < 4) continue;
            int Num(string v) => v.Trim().StartsWith("0x") ? Convert.ToInt32(v.Trim()[2..], 16) : int.Parse(v.Trim());
            int src = Num(p[^3]), dst = Num(p[^2]), len = Num(p[^1]);
            long size = new FileInfo(a.Path).Length;
            for (int i = 0; i < len && dst + i < 64; i++)
                if ((src + i) * 2 + 1 < size) map[dst + i] = (a.Path, (src + i) * 2);
        }
        return map;
    }

    private async Task PickPalette()
    {
        if (_markerProject is null || _markerLevel is null) return;
        if (Unsaved) { await DisplayAlert("Paleta", "Toque em Salvar antes de editar a paleta.", "OK"); return; }
        var map = PaletteMap();
        var files = map.Values.Select(v => v.Path).Distinct().ToDictionary(f => f, File.ReadAllBytes);
        var changed = new HashSet<string>();
        int line = 0, index = 0;
        bool filling = false;
        int Word(int i) => map.TryGetValue(i, out var m) ? files[m.Path][m.Offset] << 8 | files[m.Path][m.Offset + 1] : 0;
        Color ToColor(int w) => Color.FromRgb(((w >> 1) & 7) / 7f, ((w >> 5) & 7) / 7f, ((w >> 9) & 7) / 7f);

        var lines = new Picker { Title = "Linha da paleta", ItemsSource = new[] { "Linha 0", "Linha 1", "Linha 2", "Linha 3" } };
        var grid = new FlexLayout { Wrap = Microsoft.Maui.Layouts.FlexWrap.Wrap };
        var preview = new BoxView { HeightRequest = 36 };
        var info = new Label();
        var sliders = new[] { new Slider(0, 7, 0), new Slider(0, 7, 0), new Slider(0, 7, 0) };
        var swatches = new Button[16];

        void Select(int i)
        {
            index = i; filling = true;
            int w = Word(line * 16 + i);
            for (int c = 0; c < 3; c++) sliders[c].Value = (w >> (1 + 4 * c)) & 7;
            filling = false;
            preview.Color = ToColor(w);
            info.Text = $"Cor {i:X1} • {w:X4}";
            for (int k = 0; k < 16; k++)
            {
                swatches[k].BackgroundColor = ToColor(Word(line * 16 + k));
                swatches[k].BorderWidth = k == i ? 3 : 0;
            }
        }
        for (int i = 0; i < 16; i++)
        {
            int k = i;
            swatches[i] = new Button { WidthRequest = 44, HeightRequest = 44, Margin = 3, BorderColor = Colors.White };
            swatches[i].Clicked += (_, _) => Select(k);
            grid.Add(swatches[i]);
        }
        foreach (var slider in sliders)
            slider.ValueChanged += (_, _) =>
            {
                if (filling || !map.TryGetValue(line * 16 + index, out var m)) return;
                int w = 0;
                for (int c = 0; c < 3; c++) w |= (int)Math.Round(sliders[c].Value) << (1 + 4 * c);
                files[m.Path][m.Offset] = (byte)(w >> 8);
                files[m.Path][m.Offset + 1] = (byte)w;
                changed.Add(m.Path);
                Select(index);
            };
        lines.SelectedIndexChanged += (_, _) => { line = Math.Max(0, lines.SelectedIndex); Select(0); };
        lines.SelectedIndex = 0;
        Select(0);

        var save = new Button { Text = "Salvar paleta" };
        var close = new Button { Text = "Fechar sem salvar" };
        close.Clicked += async (_, _) => await Navigation.PopModalAsync();
        save.Clicked += async (_, _) =>
        {
            try
            {
                foreach (string f in changed) await WriteWithBackup(f, files[f]);
                await Navigation.PopModalAsync();
                await LoadProjectLevelAsync(_markerProject!, _markerLevel!);
            }
            catch (Exception ex) { info.Text = "Falha: " + ex.Message; }
        };
        await Navigation.PushModalAsync(new ContentPage
        {
            BackgroundColor = Color.FromArgb("#141A23"),
            Content = new ScrollView
            {
                Content = new VerticalStackLayout
                {
                    Padding = 16, Spacing = 8,
                    Children = { lines, grid, preview, info,
                        new Label { Text = "Vermelho" }, sliders[0], new Label { Text = "Verde" }, sliders[1],
                        new Label { Text = "Azul" }, sliders[2], save, close }
                }
            }
        });
    }

    private void PaintLayoutAt(''')
main.write_text(s, encoding='utf-8')
print('ok')
