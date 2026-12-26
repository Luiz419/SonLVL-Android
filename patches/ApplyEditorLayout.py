"""Editor layout v2: object palette (left), property panel (right), HUD on the map,
and tap-to-place objects. Runs after ApplyPerformance.py."""
from pathlib import Path
import shutil

# Discover the extracted project by its structure, not by the ZIP's folder name.
source = Path("source")
candidates = []
for core_dir in source.rglob("SonLVL.Core"):
    root_candidate = core_dir.parent
    required = (
        root_candidate / "SonLVL.Mobile" / "MainPage.cs",
        root_candidate / "SonLVL.Mobile" / "Editor",
        root_candidate / "SonLVL.Core.Tests" / "Program.cs",
        core_dir / "Formats",
    )
    if all(path.exists() for path in required):
        candidates.append(root_candidate)

if len(candidates) != 1:
    print("Raizes candidatas encontradas:")
    for candidate in candidates:
        print(" -", candidate)
    print("Projetos C# encontrados em source/:")
    for path in sorted(source.rglob("*.csproj")):
        print(" -", path)
    raise SystemExit(
        f"Esperava exatamente uma raiz SonLVL Android compativel; encontrei {len(candidates)}."
    )

root = candidates[0]
print("Projeto SonLVL localizado para layout:", root)
editor = root / "SonLVL.Mobile/Editor"
main_page = root / "SonLVL.Mobile/MainPage.cs"


def replace_once(text, old, new, label):
    if old not in text:
        raise SystemExit(f"Trecho nao encontrado ({label})")
    return text.replace(old, new, 1)


shutil.copy("patches/ObjectPanels.cs", editor / "ObjectPanels.cs")

# --- Workspace: list of object definitions for the palette
path = editor / "EditorWorkspace.cs"
text = path.read_text(encoding="utf-8")
text = replace_once(
    text,
    "    public string GetObjectName(byte id)",
    "    public IReadOnlyList<KeyValuePair<byte, string>> ObjectDefinitions =>\n"
    "        _objectNames.OrderBy(pair => pair.Key).ToList();\n"
    "    public string GetObjectName(byte id)",
    "ObjectDefinitions")
path.write_text(text, encoding="utf-8")

# --- Drawable: HUD + AfterDraw hook
path = editor / "PixelCanvasDrawable.cs"
text = path.read_text(encoding="utf-8")
text = replace_once(
    text,
    "    public void Draw(ICanvas canvas, RectF dirtyRect)\n    {\n",
    "    public Action? AfterDraw { get; set; }\n\n"
    "    public void Draw(ICanvas canvas, RectF dirtyRect)\n    {\n"
    "        DrawCore(canvas, dirtyRect);\n"
    "        AfterDraw?.Invoke();\n"
    "    }\n\n"
    "    private void DrawCore(ICanvas canvas, RectF dirtyRect)\n    {\n",
    "Draw wrapper")
text = replace_once(
    text,
    '        canvas.FontColor = Color.FromArgb("#9AA8BA");',
    '        DrawHud(canvas, left, top);\n        canvas.FontColor = Color.FromArgb("#9AA8BA");',
    "HUD call")
text = replace_once(
    text,
    "    private void DrawArt(ICanvas canvas,",
    '''    private void DrawHud(ICanvas canvas, float left, float top)
    {
        if (workspace.Layout is not { } hudLayout) return;
        if (workspace.Mode is not (EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background)) return;
        int screenX = Math.Max(0, (int)(left / ObjectScale));
        int screenY = Math.Max(0, (int)(top / ObjectScale));
        int levelWidth = hudLayout.Foreground.GetLength(0) * 128;
        int levelHeight = hudLayout.Foreground.GetLength(1) * 128;
        string[] lines =
        {
            $"SCREEN POS: {screenX:X4} {screenY:X4}",
            $"LEVEL SIZE: {levelWidth:X4} {levelHeight:X4}",
            $"OBJECTS: {workspace.Objects.Count}",
            $"RINGS: {workspace.Rings.Count}"
        };
        canvas.FontSize = 11;
        for (int i = 0; i < lines.Length; i++)
        {
            float y = 8 + i * 15;
            canvas.FontColor = Colors.Black;
            canvas.DrawString(lines[i], 11, y + 1, 260, 14, HorizontalAlignment.Left, VerticalAlignment.Center);
            canvas.FontColor = Color.FromArgb("#FFE45C");
            canvas.DrawString(lines[i], 10, y, 260, 14, HorizontalAlignment.Left, VerticalAlignment.Center);
        }
    }

    private void DrawArt(ICanvas canvas,''',
    "HUD method")
path.write_text(text, encoding="utf-8")

# --- MainPage: new layout, palette refresh, tap-to-place
text = main_page.read_text(encoding="utf-8")

text = replace_once(
    text,
    "    private readonly GraphicsView _canvas;\n",
    "    private readonly GraphicsView _canvas;\n"
    "    private ObjectPalettePanel? _objectPanel;\n"
    "    private ObjectPropertiesPanel? _propsPanel;\n"
    "    private byte? _armedObjectId;\n"
    "    private LevelObject? _lastShownObject;\n"
    "    private int _lastShownIndex = -2;\n",
    "fields")

start = text.index("        Content = new Grid\n        {\n            RowDefinitions =")
end_marker = "        Grid.SetRow(footer, 4);\n"
end = text.index(end_marker, start) + len(end_marker)
new_layout = '''        var edObjectPanel = new ObjectPalettePanel { WidthRequest = 96 };
        var edPropsPanel = new ObjectPropertiesPanel { WidthRequest = 210 };
        _objectPanel = edObjectPanel;
        _propsPanel = edPropsPanel;
        edObjectPanel.ObjectChosen += id =>
        {
            _armedObjectId = id;
            if (id is not null)
                _workspace.SetMode(EditorMode.Objects);
            else
                _workspace.ClearObjectSelection();
            _canvas.Invalidate();
        };
        edPropsPanel.ApplyRequested += (id, subtype, xFlip, yFlip) =>
        {
            LevelObject? selected = _workspace.GetSelectedObject();
            if (selected is null) return;
            _workspace.UpdateSelectedObject(id, subtype, xFlip, yFlip, selected.LoadAtAnyY);
            _workspace.EndObjectEdit();
            _canvas.Invalidate();
        };
        if (_canvas.Drawable is PixelCanvasDrawable edDrawable)
        {
            edDrawable.AfterDraw = () =>
            {
                int index = _workspace.SelectedObjectIndex;
                LevelObject? current = _workspace.GetSelectedObject();
                if (index == _lastShownIndex && Equals(current, _lastShownObject)) return;
                _lastShownIndex = index;
                _lastShownObject = current;
                string shownName = current is null ? "" : _workspace.GetObjectName(current.Id);
                Dispatcher.Dispatch(() => edPropsPanel.Show(current, shownName));
            };
        }

        var edCenter = new Grid
        {
            ColumnDefinitions =
            {
                new ColumnDefinition(GridLength.Auto),
                new ColumnDefinition(GridLength.Star),
                new ColumnDefinition(GridLength.Auto)
            },
            RowDefinitions = { new RowDefinition(GridLength.Star) }
        };
        edCenter.Add(edObjectPanel, 0, 0);
        edCenter.Add(_canvas, 1, 0);
        edCenter.Add(edPropsPanel, 2, 0);

        var edRoot = new Grid
        {
            RowDefinitions =
            {
                new RowDefinition(GridLength.Auto),
                new RowDefinition(GridLength.Auto),
                new RowDefinition(GridLength.Auto),
                new RowDefinition(GridLength.Star),
                new RowDefinition(GridLength.Auto)
            }
        };
        edRoot.Add(header, 0, 0);
        edRoot.Add(new ScrollView { Orientation = ScrollOrientation.Horizontal, Content = modes }, 0, 1);
        edRoot.Add(new ScrollView { Orientation = ScrollOrientation.Horizontal, HeightRequest = 54, Content = _layoutPalette }, 0, 2);
        edRoot.Add(edCenter, 0, 3);
        edRoot.Add(footer, 0, 4);
        Content = edRoot;

        // Side panels only fit when the phone is held sideways (or on tablets).
        SizeChanged += (_, _) =>
        {
            bool wide = Width >= 640;
            edObjectPanel.IsVisible = wide;
            edPropsPanel.IsVisible = wide;
        };
'''
text = text[:start] + new_layout + text[end:]

text = text.replace(
    "_workspace.SetObjectDefinitions(project.ObjectDefinitions);",
    "_workspace.SetObjectDefinitions(project.ObjectDefinitions);\n        RefreshObjectPalette();")

text = replace_once(
    text,
    "    private async Task ShowGuide()\n",
    '''    private void RefreshObjectPalette()
    {
        _armedObjectId = null;
        _objectPanel?.SetItems(_workspace.ObjectDefinitions);
    }

    private async Task ShowGuide()
''',
    "RefreshObjectPalette")

text = replace_once(
    text,
    "            if (_workspace.Mode != EditorMode.Objects || _workspace.Objects.Count == 0) return;",
    '''            if (_armedObjectId is byte armedId && _workspace.Mode == EditorMode.Objects)
            {
                double placeFactor = 128d / 24d;
                int placeX = (int)Math.Round((point.Value.X - _workspace.PanX) / _workspace.Zoom * placeFactor);
                int placeY = (int)Math.Round((point.Value.Y - _workspace.PanY) / _workspace.Zoom * placeFactor);
                _workspace.AddObject(new LevelObject(Math.Clamp(placeX, 0, 0xFFFF), Math.Clamp(placeY, 0, 0x0FFF), armedId, 0, false, false, false));
                _canvas.Invalidate();
                return;
            }
            if (_workspace.Mode != EditorMode.Objects || _workspace.Objects.Count == 0) return;''',
    "tap place")

main_page.write_text(text, encoding="utf-8")
print("Layout do editor aplicado.")
