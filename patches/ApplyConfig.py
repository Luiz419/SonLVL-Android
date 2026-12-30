# Temas, idiomas e guia organizado. Rodar por último.
from pathlib import Path
import re
main = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent / 'MainPage.cs'
s = main.read_text(encoding='utf-8-sig')
def rep(a, b):
    global s
    # Preserve the ShowGuide method already present in the extracted source.
    if a == '    private byte[] ChunkBytes()' and 'private async Task ShowGuide()' in b:
        b = re.sub(r'    private async Task ShowGuide\(\).*?(?=    private byte\[\] ChunkBytes\(\))', '', b, flags=re.S)
    if s.count(a) != 1:
        # A versão mobile atual usa tabs em vez do antigo botão Grade.
        if a == 'modes.Add(MakeButton("Grade", ToggleLayoutGrid));' and ('SetupTabs(modes);' in s or 'SetupTabs(' in s or '_tabBar' in s or 'ModeTabs' in s or 'tabs' in s.lower()):
            print('Toolbar atualizada para abas; botão Configurações antigo foi ignorado para evitar falha do patch.')
            return
        raise SystemExit('trecho: ' + a)
    s = s.replace(a, b)
rep('        NoInsets(edRoot);', '        NoInsets(edRoot);\n        ApplyLook(edRoot);')
rep('b.Text == name ?', 'Original(b) == name ?')
rep('"Compilar", "Carregar arte",', '"Compilar", "Carregar arte", "Config",')
rep('modes.Add(MakeButton("Grade", ToggleLayoutGrid));', 'modes.Add(MakeButton("Grade", ToggleLayoutGrid));\n        modes.Add(MakeButton("Configurações", Settings));')
s, n = re.subn(r'MakeButton\("Guia \?", [^;\n]+\);', 'MakeButton("Guia ?", ShowGuide);', s)
if n != 1: raise SystemExit('botao Guia')
rep('    private byte[] ChunkBytes()', r'''    private readonly System.Runtime.CompilerServices.ConditionalWeakTable<object, string> _originals = new();
    private readonly System.Runtime.CompilerServices.ConditionalWeakTable<VisualElement, Color> _backs = new();
    private static readonly string[] LanguageNames = { "Português (BR)", "Português (PT)", "English", "Español" };
    private static int Language => Preferences.Get("language", 0);
    private static int Theme => Preferences.Get("theme", 0);

    // BR | PT | EN | ES
    private static readonly string[] Words = {
        "Abrir projeto|Abrir projeto|Open project|Abrir proyecto", "Salvar|Guardar|Save|Guardar",
        "Editar objeto|Editar objeto|Edit object|Editar objeto", "Desfazer|Anular|Undo|Deshacer",
        "Refazer|Refazer|Redo|Rehacer", "Guia ?|Guia ?|Guide ?|Guía ?", "Exportar|Exportar|Export|Exportar",
        "Fase|Nível|Level|Fase", "Layout|Disposição|Layout|Diseño", "Objetos|Objetos|Objects|Objetos",
        "Colisão|Colisão|Collision|Colisión", "Paleta|Paleta|Palette|Paleta",
        "Compilar no PC|Compilar no PC|Build on PC|Compilar en PC", "Carregar arte|Carregar arte|Load art|Cargar arte",
        "Criar save|Criar cópia|Create save|Crear copia", "Carregar save|Carregar cópia|Load save|Cargar copia",
        "Enviar ZIP|Enviar ZIP|Share ZIP|Enviar ZIP", "Configurações|Definições|Settings|Ajustes",
        "Pincel|Pincel|Brush|Pincel", "Borracha|Borracha|Eraser|Borrador", "Balde|Balde|Fill|Relleno",
        "Grade|Grelha|Grid|Cuadrícula", "Água|Água|Water|Agua", "Adicionar objeto|Adicionar objeto|Add object|Añadir objeto" };

    private string Original(object o) => _originals.TryGetValue(o, out var t) ? t : (o as Button)?.Text ?? "";

    private void ApplyLook(IView view)
    {
        if (view is Button b)
        {
            if (!_originals.TryGetValue(b, out var key)) _originals.Add(b, key = b.Text ?? "");
            var row = Words.Select(w => w.Split('|')).FirstOrDefault(w => w[0] == key);
            if (row is not null) b.Text = row[Language];
        }
        if (view is VisualElement v && v.BackgroundColor is Color now && v is not GraphicsView)
        {
            if (!_backs.TryGetValue(v, out var dark)) _backs.Add(v, dark = now);
            v.BackgroundColor = Theme == 0 || dark.Alpha == 0 ? dark
                : Theme == 1 ? Color.FromHsla(dark.GetHue(), dark.GetSaturation() * 0.5f, 0.93f - dark.GetLuminosity() * 0.5f, dark.Alpha)
                : Color.FromHsla(0.62f, 0.65f, dark.GetLuminosity(), dark.Alpha);
        }
        var ink = Theme == 1 ? Color.FromArgb("#141A23") : Colors.White;
        if (view is Button tb) tb.TextColor = ink;
        if (view is Label lb) lb.TextColor = ink;
        if (view is Layout l) foreach (var c in l) ApplyLook(c);
        else if (view is ScrollView { Content: not null } sv) ApplyLook(sv.Content);
        else if (view is ContentView { Content: not null } cv) ApplyLook(cv.Content);
    }

    private async Task Settings()
    {
        string[] themes = { "Escuro / Dark / Oscuro", "Claro / Light", "Azul / Blue" };
        string? pick = await DisplayActionSheet("⚙", "X", null, LanguageNames.Concat(themes).ToArray());
        int lang = Array.IndexOf(LanguageNames, pick), theme = Array.IndexOf(themes, pick);
        if (lang >= 0) Preferences.Set("language", lang);
        if (theme >= 0) Preferences.Set("theme", theme);
        if (Content is IView root) ApplyLook(root);
    }

    private async Task ShowGuide()
    {
        string[][] topics = {
            new[] {
                "1. Começar|Toque em Abrir projeto, escolha o INI e a pasta. Depois escolha a fase.",
                "2. Layout|Escolha um chunk e pinte. Há borracha, balde e grade.",
                "3. Objetos|Toque para selecionar e arraste para mover.",
                "4. Colisão e paleta|Use as abas. Pixels (paleta) edita tiles .unc, .kos e .kosm.",
                "5. Salvar|Salvar grava com .bak. Compilar no PC envia o ZIP." },
            new[] {
                "1. Começar|Toque em Abrir projeto, escolha o INI e a pasta. Depois escolha o nível.",
                "2. Disposição|Escolha um chunk e pinte. Há borracha, balde e grelha.",
                "3. Objetos|Toque para selecionar e arraste para mover.",
                "4. Colisão e paleta|Use os separadores. Pixels (paleta) edita tiles .unc, .kos e .kosm.",
                "5. Guardar|Guardar grava com .bak. Compilar no PC envia o ZIP." },
            new[] {
                "1. Start|Tap Open project, pick the INI and its folder. Then pick a level.",
                "2. Layout|Pick a chunk and paint. Eraser, fill and grid are available.",
                "3. Objects|Tap to select, drag to move.",
                "4. Collision and palette|Use the tabs. Pixels (paleta) edits .unc, .kos and .kosm tiles.",
                "5. Saving|Save writes a .bak first. Build on PC shares the ZIP." },
            new[] {
                "1. Empezar|Toca Abrir proyecto, elige el INI y su carpeta. Luego elige la fase.",
                "2. Diseño|Elige un chunk y pinta. Hay borrador, relleno y cuadrícula.",
                "3. Objetos|Toca para seleccionar y arrastra para mover.",
                "4. Colisión y paleta|Usa las pestañas. Pixels (paleta) edita tiles .unc, .kos y .kosm.",
                "5. Guardar|Guardar crea un .bak. Compilar en PC comparte el ZIP." } };
        while (true)
        {
            var list = topics[Language].Select(t => t.Split('|')).ToArray();
            string? pick = await DisplayActionSheet("Guia / Guide", "X", null, list.Select(t => t[0]).ToArray());
            var topic = list.FirstOrDefault(t => t[0] == pick);
            if (topic is null) return;
            await DisplayAlert(topic[0], topic[1], "OK");
        }
    }

    private byte[] ChunkBytes()''')
main.write_text(s, encoding='utf-8')
